"""
File de tâches asynchrones pour le Backend Flask.

Stratégie :
- ThreadPoolExecutor intégré : fonctionne immédiatement sans Redis (idéal pour la démo).
- Un worker Celery externe peut réutiliser submit_task() si un broker Redis est configuré.
- Persistance : chaque tâche est enregistrée dans la table `async_tasks`,
  ce qui permet de retrouver le résultat même après un redémarrage du serveur.

Cycle de vie : pending -> processing -> completed | error
"""
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Callable, Dict, Optional

_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="async-task")


def _db_save(app, task_id: str, status: str, result: Any = None, error: str = None):
    """Persiste l'état de la tâche en BDD (best-effort, ne lève jamais d'erreur)."""
    import time
    try:
        from ..extensions import db
        from ..models import AsyncTask
    except Exception:
        return

    # SQLite autorise un seul écrivain : les analyses IA longues maintiennent
    # une transaction ouverte. On réessaie sur "database is locked" au lieu
    # d'échouer silencieusement (sinon la tâche devient introuvable -> 404).
    for attempt in range(8):
        try:
            with app.app_context():
                row = AsyncTask.query.get(task_id)
                if row is None:
                    row = AsyncTask(task_id=task_id)
                    db.session.add(row)
                row.status = status
                if result is not None:
                    row.result_json = json.dumps(result, default=str)
                row.error = error
                if status in ("completed", "error"):
                    row.finished_at = datetime.utcnow()
                db.session.commit()
            return
        except Exception as e:
            msg = str(e).lower()
            if "locked" in msg or "busy" in msg:
                try:
                    with app.app_context():
                        from ..extensions import db as _db
                        _db.session.rollback()
                except Exception:
                    pass
                time.sleep(0.4 * (attempt + 1))
                continue
            return


def _db_load(app, task_id: str) -> Optional[Dict[str, Any]]:
    """Charge une tâche depuis la BDD (après redémarrage, mémoire vide)."""
    import time
    try:
        from ..models import AsyncTask
    except Exception:
        return None

    for attempt in range(4):
        try:
            with app.app_context():
                row = AsyncTask.query.get(task_id)
                if row is None:
                    return None
                result = json.loads(row.result_json) if row.result_json else None
                return {
                    "status": row.status,
                    "result": result,
                    "error": row.error,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                    "finished_at": row.finished_at.isoformat() if row.finished_at else None,
                }
        except Exception as e:
            msg = str(e).lower()
            if "locked" in msg or "busy" in msg:
                time.sleep(0.3 * (attempt + 1))
                continue
            return None
    return None


def submit_task(fn: Callable, *args, **kwargs) -> str:
    """
    Soumet une fonction en tâche de fond et retourne son task_id.
    La fonction ne doit pas dépendre du contexte de requête Flask :
    elle doit créer son propre app_context si elle touche à la BDD.
    """
    task_id = uuid.uuid4().hex[:16]
    from flask import current_app
    app = current_app._get_current_object()
    _db_save(app, task_id, "pending")

    def _run():
        """Exécute la tâche en arrière-plan et persiste son résultat en BDD."""
        _db_save(app, task_id, "processing")
        try:
            result = fn(*args, **kwargs)
            # Ne pas écraser un éventuel « cancelled » demandé pendant l'exécution
            current = _db_load(app, task_id)
            if current and current.get("status") == "cancelled":
                return
            _db_save(app, task_id, "completed", result=result)
        except Exception as e:
            current = _db_load(app, task_id)
            if current and current.get("status") == "cancelled":
                return
            _db_save(app, task_id, "error", error=str(e))

    _executor.submit(_run)
    return task_id


def get_task_status(task_id: str) -> Optional[Dict[str, Any]]:
    """Retourne l'état d'une tâche (pending/processing/completed/error/cancelled)."""
    from flask import current_app
    app = current_app._get_current_object()
    # Source de vérité : la BDD (survit aux redémarrages)
    return _db_load(app, task_id)


def mark_stale_tasks(app=None) -> int:
    """
    Au démarrage du serveur : marque comme 'error' les tâches restées
    'pending'/'processing' (le processus précédent a été tué en plein travail).
    Évite que le frontend poll indéfiniment sur des tâches mortes.
    Retourne le nombre de tâches marquées.
    """
    try:
        from ..extensions import db
        from ..models import AsyncTask

        ctx = app.app_context() if app is not None else None
        if ctx:
            ctx.push()
        try:
            stale = AsyncTask.query.filter(AsyncTask.status.in_(["pending", "processing"])).all()
            for row in stale:
                row.status = "error"
                row.error = "Traitement interrompu par un redémarrage du serveur. Relancez l'opération."
                row.finished_at = datetime.utcnow()
            if stale:
                db.session.commit()
            return len(stale)
        finally:
            if ctx:
                ctx.pop()
    except Exception:
        return 0


def cancel_task(task_id: str) -> bool:
    """Annule une tâche pending/processing. Retourne True si annulée."""
    from flask import current_app
    app = current_app._get_current_object()
    try:
        from ..extensions import db
        from ..models import AsyncTask

        with app.app_context():
            row = AsyncTask.query.get(task_id)
            if row is None or row.status not in ("pending", "processing"):
                return False
            row.status = "cancelled"
            row.finished_at = datetime.utcnow()
            db.session.commit()
            return True
    except Exception:
        return False
