from flask import Flask
from flask.json.provider import DefaultJSONProvider
import os
import logging
from logging.handlers import RotatingFileHandler
from flask_cors import CORS
from flask_mail import Mail

from .config import Config
from .extensions import db, init_extensions
from .api.salles_routes import salles_bp
from .api.soutenances_routes import soutenances_bp
from .api.availability_routes import availability_bp
from .api.announcements_routes import announcements_bp
from .api.users_routes import users_bp
from .api.juries_routes import jurys_bp
from .api.jury_dashboard_routes import jury_dashboard_bp
from .api.auth_routes import auth_bp
from .api.rapport_routes import rapport_bp
from .api.student_routes import student_bp
from .api.dashboard import dashboard_bp
from .api.ai_routes import ai_assistant_bp
from .api.plagiat.plagiat_analysis import plagiat_analysis_bp
from .api.defense_routes import defense_bp
from .api.admin_students_routes import admin_students_bp
from .services.reminder_service import init_scheduler

def _repair_accents(value):
    """Répare le mojibake latin1/utf-8 (ex. 1Ã¨re annÃ©e -> 1ère année)."""
    if isinstance(value, str):
        if "Ã" in value or "Â" in value:
            try:
                return value.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                return value
        return value
    if isinstance(value, list):
        return [_repair_accents(item) for item in value]
    if isinstance(value, dict):
        return {key: _repair_accents(item) for key, item in value.items()}
    return value


class AccentJSONProvider(DefaultJSONProvider):
    ensure_ascii = False

    def dumps(self, obj, **kwargs):
        """Sérialise un objet en JSON indenté (utilitaire Flask)."""
        kwargs.setdefault("ensure_ascii", False)
        return super().dumps(_repair_accents(obj), **kwargs)


def create_app():
    """Crée et configure l'application Flask : base de données, JWT, CORS, rate-limit, mail, blueprints et scheduler."""
    app = Flask(__name__)
    app.json = AccentJSONProvider(app)
    app.config.from_object(Config)

    # Logging robuste
    if not os.path.exists('logs'):
        os.makedirs('logs', exist_ok=True)
    file_handler = RotatingFileHandler('logs/backend.log', maxBytes=1048576, backupCount=5)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('Démarrage du Backend Flask - Gestion Intelligente des Soutenances')

    # Initialisation de la BDD et des extensions
    db.init_app(app)
    init_extensions(app)

    # Marque comme échouées les tâches async interrompues par un redémarrage précédent
    try:
        from .tasks import mark_stale_tasks
        with app.app_context():
            n = mark_stale_tasks(app)
            if n:
                app.logger.info(f"{n} tâche(s) asynchrone(s) interrompue(s) marquée(s) en erreur")
    except Exception as e:
        app.logger.warning(f"Nettoyage des tâches async impossible : {e}")

    # Initialisation de Flask-Mail pour les notifications email
    mail = Mail()
    mail.init_app(app)
    app.mail = mail  # Exposer pour utilisation dans les services

    # Initialisation du scheduler pour les rappels automatiques
    init_scheduler(app)

    # Configuration CORS
    CORS(app, resources={
        r"/api/*": {
            "origins": [
                "http://localhost:3000", 
                "http://localhost:3039",
                "http://localhost:3048",
                "http://localhost:5173", 
                "http://127.0.0.1:3000",
                "http://127.0.0.1:3039", 
                "http://127.0.0.1:3048",
                "http://127.0.0.1:5173"
            ],
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
            "expose_headers": ["Content-Disposition", "Content-Type", "Content-Length"],
            "supports_credentials": True,
            "max_age": 3600
        }
    })

    # Enregistrement des Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(salles_bp)
    app.register_blueprint(soutenances_bp)
    app.register_blueprint(availability_bp)
    app.register_blueprint(announcements_bp)
    app.register_blueprint(jurys_bp)
    app.register_blueprint(jury_dashboard_bp)
    app.register_blueprint(rapport_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(dashboard_bp)
    
    # Modules IA & Plagiat
    app.register_blueprint(ai_assistant_bp)
    app.register_blueprint(plagiat_analysis_bp)

    # Smart Defense File System
    app.register_blueprint(defense_bp)

    # Admin Students Management
    app.register_blueprint(admin_students_bp)

    return app
