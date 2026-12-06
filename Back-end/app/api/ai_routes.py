import json
import os
import tempfile
from flask import Blueprint, jsonify, request, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from io import BytesIO
from datetime import datetime

from ..utils.security import admin_staff_only, roles_required
from ..ai.report_summarizer import ReportSummarizer
from ..ai.copilot_service import ThesisCoPilot
from ..ai.student_oral_coach import OralDefenseCoach
from ..services.smart_deliberation_service import SmartDeliberationService
from ..services.pdf_service import DocumentGenerator
from ..models import User, Rapport, Soutenance, Student, Evaluation, AIConversation, AIMessage, db
from ..tasks import submit_task, get_task_status
from ..extensions import limiter

ai_assistant_bp = Blueprint("ai_assistant", __name__, url_prefix="/api/ai")

STAFF_ROLES = {"admin", "chef", "teacher", "jury"}


def _identity_id():
    """Extrait l'ID de l'utilisateur connecté depuis le JWT."""
    identity = get_jwt_identity()
    return identity["id"] if isinstance(identity, dict) else identity


def _user_role():
    """Retourne le rôle de l'utilisateur connecté."""
    return get_jwt().get("role")


def _can_access_rapport(rapport: Rapport) -> bool:
    """Staff autorisé ou étudiant propriétaire du rapport."""
    if _user_role() in STAFF_ROLES:
        return True
    return str(rapport.auteur_id) == str(_identity_id())


# ==========================================================
# THESIS COPILOT : questions + audit de conformité
# ==========================================================
def _copilot_payload(rapport_id: int) -> dict:
    """Calcule la charge utile CoPilot (extraction PDF + questions + audit)."""
    rapport = Rapport.query.get_or_404(rapport_id)
    summarizer = ReportSummarizer.get_instance()
    copilot = ThesisCoPilot.get_instance()

    text = summarizer.extract_text_from_pdf(rapport.storage_path)
    summary = summarizer.generate_summary(text)

    questions = copilot.generate_defense_questions(
        title=rapport.titre or "Mémoire PFE",
        summary_text=summary.get("executive_summary", ""),
        keywords=summary.get("keywords", [])
    )
    compliance = copilot.audit_academic_compliance(text)

    return {
        "success": True,
        "rapport_id": rapport.id,
        "titre": rapport.titre,
        "keywords": summary.get("keywords", []),
        "questions_recommandees": questions,
        "audit_conformite": compliance
    }


# ==========================================================
# CoPilot ASYNCHRONE : analyse en tâche de fond (non bloquante)
# ==========================================================
@ai_assistant_bp.route("/jury-copilot-async/<int:rapport_id>", methods=["POST"])
@jwt_required()
@limiter.limit("10 per minute")
def jury_copilot_async(rapport_id):
    """
    Lance l'analyse CoPilot dans un thread de fond et retourne immédiatement
    un task_id. L'extraction PDF et l'IA ne bloquent plus le serveur Flask.
    """
    rapport = Rapport.query.get_or_404(rapport_id)
    if not _can_access_rapport(rapport):
        return jsonify({"success": False, "error": "Accès refusé à ce document"}), 403

    app = current_app._get_current_object()

    def _job():
        """Tâche de fond : génère le matching jury via le service IA."""
        with app.app_context():
            return _copilot_payload(rapport_id)

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}"
    }), 202


@ai_assistant_bp.route("/tasks/<task_id>", methods=["GET"])
@jwt_required()
def task_status(task_id):
    """Suit l'avancement d'une tâche asynchrone (pending/processing/completed/error)."""
    task = get_task_status(task_id)
    if task is None:
        return jsonify({"success": False, "error": "Tâche introuvable"}), 404
    return jsonify({"success": True, "task": task}), 200


@ai_assistant_bp.route("/tasks/<task_id>/cancel", methods=["POST"])
@jwt_required()
def task_cancel(task_id):
    """Annule une tâche asynchrone en cours (pending/processing)."""
    from ..tasks import cancel_task
    ok = cancel_task(task_id)
    if not ok:
        return jsonify({"success": False, "error": "Tâche introuvable ou déjà terminée"}), 409
    return jsonify({"success": True, "status": "cancelled"}), 200


# ==========================================================
# COACH ORAL DE L'ÉTUDIANT (espace étudiant / répétition)
# ==========================================================
@ai_assistant_bp.route("/oral-coach/analyze", methods=["POST"])
@jwt_required()
@limiter.limit("10 per minute")
@roles_required("student", "admin", "chef")
def oral_coach_analyze():
    """Analyse un discours oral d'étudiant et retourne coaching IA (tâche async)."""
    data = request.get_json() or {}
    speech_text = data.get("speech_text", "")
    allocated_minutes = int(data.get("allocated_minutes", 15))
    student_id = _identity_id()

    app = current_app._get_current_object()

    def _job():
        """Tâche de fond : génère le matching jury via le service IA."""
        with app.app_context():
            coach = OralDefenseCoach.get_instance()
            analysis = coach.analyze_speech_pitch(speech_text, allocated_minutes)
            flashcards = coach.generate_defense_flashcards(data.get("title", "Soutenance PFE"), data.get("keywords", []))
            anti_traps = coach.generate_anti_trap_tips()

            # Persister la session pour l'historique de progression de l'étudiant
            try:
                from ..models import OralCoachSession
                session = OralCoachSession(
                    student_id=student_id,
                    title=data.get("title") or None,
                    allocated_minutes=allocated_minutes,
                    total_words=analysis.get("total_words"),
                    estimated_minutes=analysis.get("estimated_minutes"),
                    pacing_status=analysis.get("pacing_status"),
                )
                db.session.add(session)
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                current_app.logger.warning("OralCoachSession non enregistré : %s", e)

            return {
                "success": True,
                "coach_analysis": analysis,
                "flashcards": flashcards,
                "anti_trap_tips": anti_traps
            }

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}"
    }), 202


# ==========================================================
# DÉLIBÉRATION GLOBALE DE LA PROMOTION (depuis la BDD réelle)
# ==========================================================
def _build_promotion_rows(filiere=None, niveau=None, date_str=None):
    """Agrège les soutenances, jury, étudiants et notes validées depuis la BDD."""
    query = (
        db.session.query(Soutenance, Student, User)
        .join(Student, Soutenance.student_id == Student.user_id)
        .join(User, Student.user_id == User.id)
        .filter(Soutenance.statut == 'done')
    )
    if filiere:
        query = query.filter(Student.filiere == filiere)
    if niveau:
        query = query.filter(Student.niveau == niveau)
    if date_str:
        try:
            query = query.filter(Soutenance.date_soutenance == datetime.strptime(date_str, '%Y-%m-%d').date())
        except ValueError:
            pass

    rows = []
    for sout, student, user in query.all():
        # Notes validées des membres du jury (moyenne des évaluations complétées)
        evals = Evaluation.query.filter_by(soutenance_id=sout.id, statut='completed').all()
        jury_notes = []
        for ev in evals:
            if ev.final_note is not None:
                jury_notes.append(float(ev.final_note))
            elif ev.grades:
                total_max = sum(g.criterion.max_score for g in ev.grades if g.criterion and g.score is not None)
                if total_max > 0:
                    jury_notes.append(round(sum(g.score for g in ev.grades if g.score is not None) / total_max * 20, 2))
        note_finale = round(sum(jury_notes) / len(jury_notes), 2) if jury_notes else None

        rows.append({
            "soutenance_id": sout.id,
            "student_id": user.id,
            "student_name": f"{user.prenom} {user.name}",
            "filiere": student.filiere or "",
            "niveau": student.niveau or "",
            "date": sout.date_soutenance.strftime('%Y-%m-%d') if sout.date_soutenance else "",
            "salle": sout.salle.name if sout.salle else "",
            "note_finale": note_finale,
            "jury_count": len(sout.juries)
        })
    return rows


@ai_assistant_bp.route("/deliberation/promotion", methods=["GET"])
@jwt_required()
@admin_staff_only
def promotion_deliberation_db():
    """Délibération calculée directement depuis les évaluations validées en base."""
    filiere = request.args.get("filiere")
    niveau = request.args.get("niveau")
    date_str = request.args.get("date")

    rows = _build_promotion_rows(filiere, niveau, date_str)
    evaluables = [r for r in rows if r["note_finale"] is not None]
    pending = [r for r in rows if r["note_finale"] is None]

    result = SmartDeliberationService.calculate_promotion_deliberation(
        [{"student_id": r["student_id"], "student_name": r["student_name"],
          "filiere": r["filiere"], "note_finale": r["note_finale"]} for r in evaluables]
    )
    result["soutenances_sans_note"] = pending
    return jsonify({"success": True, "promotion_deliberation": result}), 200


@ai_assistant_bp.route("/deliberation/validate", methods=["POST"])
@jwt_required()
@roles_required("admin", "chef")
def validate_deliberation():
    """
    Valide officiellement une délibération de promotion et l'enregistre
    dans le registre (DeliberationRecord) pour audit et historique.
    Body: {"filiere": "...", "niveau": "...", "date_soutenance": "YYYY-MM-DD"}
    """
    from ..models import DeliberationRecord
    data = request.get_json() or {}
    filiere = data.get("filiere")
    niveau = data.get("niveau")
    date_s = data.get("date_soutenance")

    # Recalcule depuis les évaluations complétées en BDD
    rows = _build_promotion_rows(filiere, niveau, date_s)
    evaluables = [r for r in rows if r["note_finale"] is not None]
    if not evaluables:
        return jsonify({"success": False, "error": "Aucune note validée pour cette promotion"}), 400

    result = SmartDeliberationService.calculate_promotion_deliberation(
        [{"student_id": r["student_id"], "student_name": r["student_name"],
          "filiere": r["filiere"], "note_finale": r["note_finale"]} for r in evaluables]
    )
    result["success"] = True
    result["soutenances_sans_note"] = [r for r in rows if r["note_finale"] is None]

    record = DeliberationRecord(
        filiere=filiere, niveau=niveau, date_soutenance=date_s,
        result_json=json.dumps(result),
        total_candidats=result.get("total_candidats", 0),
        moyenne_promotion=result.get("moyenne_promotion"),
        taux_reussite=result.get("taux_reussite_pourcent"),
        validated_by=_identity_id()
    )
    db.session.add(record)
    db.session.commit()
    result["record_id"] = record.id
    return jsonify(result), 200


@ai_assistant_bp.route("/deliberation/export.xlsx", methods=["GET"])
@jwt_required()
@admin_staff_only
def export_deliberation_xlsx():
    """Export Excel officiel du PV de délibération de la promotion."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

    filiere = request.args.get("filiere")
    niveau = request.args.get("niveau")
    date_str = request.args.get("date")

    rows = _build_promotion_rows(filiere, niveau, date_str)
    evaluables = [r for r in rows if r["note_finale"] is not None]
    result = SmartDeliberationService.calculate_promotion_deliberation(
        [{"student_id": r["student_id"], "student_name": r["student_name"],
          "filiere": r["filiere"], "note_finale": r["note_finale"]} for r in evaluables]
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Délibération Promotion"

    header_fill = PatternFill("solid", fgColor="1E3A8A")
    header_font = Font(bold=True, color="FFFFFF")
    thin = Side(style="thin", color="94A3B8")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.append(["ROYAUME DU MAROC - UNIVERSITÉ IBN ZOHR / ENSIASD TAROUDANT"])
    ws.append(["PROCÈS-VERBAL DE DÉLIBÉRATION - Promotion IL S7"])
    ws.append([])
    ws.append(["Rang", "Étudiant", "Filière", "Date Soutenance", "Salle", "Note /20", "Mention", "Décision"])

    for cell in ws[4]:
        cell.fill = header_fill
        cell.font = header_font
        cell.border = border
        cell.alignment = Alignment(horizontal="center")

    for item in result["resultats_detailles"]:
        ws.append([item["rang"], item["student_name"], item["filiere"],
                   "", "", item["note_finale"], item["mention"], item["decision"]])
        for cell in ws[ws.max_row]:
            cell.border = border

    ws.append([])
    ws.append(["Moyenne de promotion", "", "", "", "", result["moyenne_promotion"]])
    ws.append(["Taux de réussite", "", "", "", "", f"{result['taux_reussite_pourcent']} %"])
    if result.get("major_de_promotion"):
        ws.append(["Major de promotion", result["major_de_promotion"]["student_name"]])

    for col in ws.columns:
        max_len = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 3, 40)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"deliberation_promotion_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@ai_assistant_bp.route("/deliberation/ics", methods=["GET"])
@jwt_required()
@admin_staff_only
def export_deliberation_ics():
    """Téléchargement d'un fichier iCalendar (.ics) pour un créneau/date donné."""
    date_str = request.args.get("date")
    filiere = request.args.get("filiere")
    soutenance_id = request.args.get("soutenance_id", type=int)

    query = Soutenance.query.filter(Soutenance.statut != 'cancelled')
    if soutenance_id:
        query = query.filter(Soutenance.id == soutenance_id)
    if date_str:
        try:
            query = query.filter(Soutenance.date_soutenance == datetime.strptime(date_str, '%Y-%m-%d').date())
        except ValueError:
            return jsonify({"success": False, "error": "Format de date invalide (YYYY-MM-DD)"}), 400
    if filiere:
        query = query.join(Student, Soutenance.student_id == Student.user_id).filter(Student.filiere == filiere)

    soutenances = query.all()
    if not soutenances:
        return jsonify({"success": False, "error": "Aucune soutenance trouvée"}), 404

    ics_parts = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ENSIASD Taroudant//Gestion Soutenances//FR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH"
    ]
    for s in soutenances:
        etudiant = s.etudiant
        nom = f"{etudiant.prenom} {etudiant.name}" if etudiant else f"Étudiant #{s.student_id}"
        titre = s.rapport.titre if s.rapport and s.rapport.titre else "Soutenance PFE"
        salle = s.salle.name if s.salle else "Salle à confirmer"
        dt_start = s.date_soutenance.strftime('%Y%m%d') + "T" + s.heure_debut.strftime('%H%M') + "00"
        jury_names = ", ".join(f"{j.teacher.prenom} {j.teacher.name}" for j in s.juries)
        ics_parts += [
            "BEGIN:VEVENT",
            f"UID:soutenance-{s.id}@ensiasd.ac.ma",
            f"SUMMARY:Soutenance PFE : {nom} - {titre}",
            f"DESCRIPTION:Jury: {jury_names}\\nSujet: {titre}",
            f"LOCATION:{salle}",
            f"DTSTART:{dt_start}",
            "STATUS:CONFIRMED",
            "END:VEVENT"
        ]
    ics_parts.append("END:VCALENDAR")

    buffer = BytesIO("\r\n".join(ics_parts).encode('utf-8'))
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"soutenances_{date_str or 'export'}.ics",
        mimetype="text/calendar"
    )


# ==========================================================
# ASSISTANT IA CONVERSATIONNEL (préparation soutenance)
# ==========================================================
ASSISTANT_SYSTEM_PROMPT = (
    "Tu es un assistant de préparation à la soutenance de fin d'études de l'ENSIASD Taroudant. "
    "Tu accompagnes les étudiants (et le jury si besoin) avec des conseils bienveillants, concrets et "
    "académiquement rigoureux : méthodologie, structure du rapport, gestion du stress, réponses aux "
    "questions pièges, entraînement oral. Tu réponds en français, de façon claire et structurée. "
    "Tu ne donnes jamais de notes ni de jugement sur le travail de l'étudiant, tu guides et conseilles."
)


# ==========================================================
# HISTORIQUE DES CONVERSATIONS IA (persisté en BDD)
# ==========================================================
def _conversation_to_dict(conv: AIConversation, with_count=False):
    """Sérialise une conversation IA avec son nombre de messages."""
    data = {
        "id": conv.id,
        "title": conv.title,
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }
    if with_count:
        data["message_count"] = conv.messages.count()
    return data


def _get_owned_conversation(conversation_id, user_id):
    """Retourne la conversation si elle appartient à l'utilisateur, sinon None."""
    if not conversation_id:
        return None
    return AIConversation.query.filter_by(id=conversation_id, user_id=user_id).first()


def _resolve_conversation(data, user_id, first_question):
    """
    Retrouve ou crée la conversation de l'utilisateur.
    Retourne (conversation, history) où history vient de la BDD
    (contexte isolé par conversation).
    """
    conv = _get_owned_conversation(data.get("conversation_id"), user_id)
    if conv is None:
        title = (first_question or "Nouvelle conversation").strip()
        conv = AIConversation(user_id=user_id, title=title[:80])
        db.session.add(conv)
        db.session.flush()
    history = [
        {"role": m.role, "content": m.content}
        for m in conv.messages.order_by(AIMessage.id.desc()).limit(12).all()
    ][::-1]
    return conv, history


def _save_message(conv, role, content, source=None):
    """Enregistre un message dans une conversation IA."""
    msg = AIMessage(conversation_id=conv.id, role=role, content=content, source=source)
    db.session.add(msg)
    conv.updated_at = datetime.utcnow()
    return msg


@ai_assistant_bp.route("/conversations", methods=["GET"])
@jwt_required()
def list_conversations():
    """Liste les conversations IA de l'utilisateur connecté (plus récentes d'abord)."""
    user_id = _identity_id()
    convs = AIConversation.query.filter_by(user_id=user_id).order_by(
        AIConversation.updated_at.desc()
    ).all()
    return jsonify([_conversation_to_dict(c, with_count=True) for c in convs]), 200


@ai_assistant_bp.route("/conversations/<int:conversation_id>", methods=["GET"])
@jwt_required()
def get_conversation(conversation_id):
    """Retourne une conversation et tous ses messages (propriétaire uniquement)."""
    conv = _get_owned_conversation(conversation_id, _identity_id())
    if conv is None:
        return jsonify({"success": False, "error": "Conversation introuvable"}), 404
    messages = [{
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "source": m.source,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    } for m in conv.messages.order_by(AIMessage.id).all()]
    data = _conversation_to_dict(conv)
    data["messages"] = messages
    return jsonify(data), 200


@ai_assistant_bp.route("/conversations/<int:conversation_id>", methods=["PUT"])
@jwt_required()
def rename_conversation(conversation_id):
    """Renomme une conversation."""
    conv = _get_owned_conversation(conversation_id, _identity_id())
    if conv is None:
        return jsonify({"success": False, "error": "Conversation introuvable"}), 404
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"success": False, "error": "Titre vide"}), 400
    conv.title = title[:200]
    db.session.commit()
    return jsonify({"success": True, "conversation": _conversation_to_dict(conv)}), 200


@ai_assistant_bp.route("/conversations/<int:conversation_id>", methods=["DELETE"])
@jwt_required()
def delete_conversation(conversation_id):
    """Supprime une conversation et tous ses messages."""
    conv = _get_owned_conversation(conversation_id, _identity_id())
    if conv is None:
        return jsonify({"success": False, "error": "Conversation introuvable"}), 404
    db.session.delete(conv)
    db.session.commit()
    return jsonify({"success": True}), 200


@ai_assistant_bp.route("/conversations/<int:conversation_id>/messages", methods=["POST"])
@jwt_required()
def add_conversation_message(conversation_id):
    """Ajoute un message manuel (ex: notification d'analyse de fichier)."""
    conv = _get_owned_conversation(conversation_id, _identity_id())
    if conv is None:
        return jsonify({"success": False, "error": "Conversation introuvable"}), 404
    data = request.get_json() or {}
    role = data.get("role")
    content = (data.get("content") or "").strip()
    if role not in ("user", "assistant") or not content:
        return jsonify({"success": False, "error": "Message invalide"}), 400
    msg = _save_message(conv, role, content[:5000], data.get("source"))
    db.session.commit()
    return jsonify({"success": True, "id": msg.id}), 201


def _student_assistant_context(user_id):
    """Contexte personnalisé : profil étudiant, sujet, soutenance."""
    parts = []
    user = User.query.get(user_id)
    if user:
        parts.append(f"Nom: {user.prenom} {user.name} (rôle: {user.role})")
    student = Student.query.get(user_id)
    if student:
        if student.filiere:
            parts.append(f"Filière: {student.filiere}")
        if student.niveau:
            parts.append(f"Niveau: {student.niveau}")
    rapport = Rapport.query.filter_by(auteur_id=user_id).order_by(Rapport.created_at.desc()).first()
    if rapport:
        parts.append(f"Sujet du mémoire/rapport: {rapport.titre or rapport.filename}")
    sout = Soutenance.query.filter_by(student_id=user_id).order_by(Soutenance.date_soutenance.desc()).first()
    if sout:
        date_str = sout.date_soutenance.strftime('%d/%m/%Y') if sout.date_soutenance else "à définir"
        salle = sout.salle.name if sout.salle else "à définir"
        parts.append(f"Soutenance: {date_str}, salle {salle}, statut {sout.statut}")
    return "\n".join(parts) if parts else ""


def _requested_model(data):
    """Modèle Gemini demandé par l'utilisateur (whitelist stricte, sinon None = auto)."""
    from ..ai import llm_client
    m = (data.get("model") or "").strip()
    return m if m in llm_client.MODEL_FALLBACK_CHAIN else None


@ai_assistant_bp.route("/models", methods=["GET"])
@jwt_required()
def list_ai_models():
    """Liste des modèles Gemini proposés à l'utilisateur dans l'assistant."""
    from ..ai import llm_client
    labels = {
        "gemini-3.5-flash-lite": "Gemini 3.5 Flash Lite (rapide)",
        "gemini-3.5-flash": "Gemini 3.5 Flash",
        "gemini-3.6-flash": "Gemini 3.6 Flash",
        "gemini-3.8-flash": "Gemini 3.8 Flash",
        "gemini-3.7-flash": "Gemini 3.7 Flash",
        "gemini-3.1-flash-lite": "Gemini 3.1 Flash Lite",
    }
    return jsonify({
        "models": [
            {"id": m, "label": labels.get(m, m)}
            for m in llm_client.MODEL_FALLBACK_CHAIN
        ],
        "default": llm_client.MODEL_FALLBACK_CHAIN[0],
    }), 200


def _local_assistant_fallback(question: str) -> str:
    """Réponse de secours locale si le LLM est indisponible (Option C)."""
    q = question.lower()
    if any(k in q for k in ("stress", "stressé", "angoisse", "peur")):
        return ("C'est normal de stress avant une soutenance. Quelques conseils : "
                "répétez votre présentation à voix haute au moins 3 fois, préparez une fiche "
                "résumé d'une page, arrivez 15 min en avance, et souvenez-vous que le jury "
                "veut vous voir réussir. Respirez profondément avant de commencer.")
    if any(k in q for k in ("plan", "organis", "prépar", "comment faire", "étapes")):
        return ("Voici un plan de préparation efficace : 1) Relisez votre introduction et "
                "votre conclusion. 2) Préparez une démonstration courte de votre travail. "
                "3) Anticipez les questions sur les limites et les perspectives. "
                "4) Entraînez-vous chronométré (8-10 min pour un PFE). "
                "5) Préparez votre tenue et vos documents la veille.")
    if any(k in q for k in ("question", "jury", "interrog", "répondre")):
        return ("Pour les questions du jury : écoutez jusqu'au bout, reformulez la question "
                "si besoin, répondez d'abord par oui/non puis développez, et si vous ne savez "
                "pas, dites-le honnêtement en proposant une piste. Utilisez le CoPilot de "
                "l'espace jury pour vous entraîner sur les questions générées depuis votre rapport.")
    if any(k in q for k in ("rapport", "mémoire", "rédig", "structure")):
        return ("Votre rapport doit suivre le guide ENSIASD : page de garde, résumé, sommaire, "
                "chapitres numérotés en chiffres romains, figures et tableaux légendés, "
                "bibliographie aux normes, max 70 pages. L'audit Gemini de l'espace jury "
                "vérifie la conformité de votre PDF aux règles officielles.")
    return ("Je suis votre assistant de préparation à la soutenance. Posez-moi une question "
            "sur votre méthodologie, votre rapport, la gestion du stress ou les questions du jury. "
            "(Mode dégradé actif : le service IA en ligne est momentanément indisponible, "
            "mais ces conseils restent utiles.)")


@ai_assistant_bp.route("/student-assistant", methods=["POST"])
@jwt_required()
@limiter.limit("10 per minute")
def student_assistant():
    """
    Assistant conversationnel : l'étudiant pose une question libre sur sa
    préparation de soutenance et reçoit une réponse contextuelle.
    Body: {"question": "...", "history": [{"role": "user|assistant", "content": "..."}]}
    """
    data = request.get_json() or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"success": False, "error": "Question vide"}), 400
    question = question[:2000]

    user_id = _identity_id()
    preferred_model = _requested_model(data)

    app = current_app._get_current_object()

    def _job():
        """Tâche de fond : génère le matching jury via le service IA."""
        with app.app_context():
            # Conversation persistée : contexte isolé par discussion
            conv, history = _resolve_conversation(data, user_id, question)
            _save_message(conv, "user", question)

            # Construit le prompt avec le contexte réel de l'étudiant
            context = _student_assistant_context(user_id)
            conversation = ""
            for msg in history[-6:]:
                role = "Étudiant" if msg.get("role") == "user" else "Assistant"
                conversation += f"{role}: {msg.get('content', '')}\n"

            prompt_parts = [f"Contexte étudiant:\n{context or 'Non disponible'}", ""]
            if conversation:
                prompt_parts.append(f"Conversation précédente:\n{conversation}")
            prompt_parts.append(f"Étudiant: {question}")
            prompt_parts.append("Assistant:")
            prompt = "\n".join(prompt_parts)

            from ..ai import llm_client
            answer, source = llm_client.generate_text_with_source(
                prompt=prompt,
                system_instruction=ASSISTANT_SYSTEM_PROMPT,
                temperature=0.4,
                max_output_tokens=1200,
                json_mode=False,
                preferred_model=preferred_model,
            )

            if answer:
                _save_message(conv, "assistant", answer, source or "llm")
                db.session.commit()
                return {
                    "success": True,
                    "answer": answer,
                    "source": source or "llm",
                    "conversation_id": conv.id,
                    "conversation_title": conv.title,
                }

            # Repli local : jamais de silence, toujours une réponse utile
            fallback = _local_assistant_fallback(question)
            _save_message(conv, "assistant", fallback, "local")
            db.session.commit()
            return {
                "success": True,
                "answer": fallback,
                "source": "local",
                "conversation_id": conv.id,
                "conversation_title": conv.title,
            }

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}",
        "message": "Réflexion de l'assistant en cours..."
    }), 202


@ai_assistant_bp.route("/pv-pdf/<int:soutenance_id>", methods=["GET"])
@jwt_required()
@roles_required("admin", "chef", "teacher", "chef de filiere", "jury")
def generate_pv_pdf(soutenance_id):
    """
    Génère le procès-verbal PDF officiel d'une soutenance
    (étudiant, jury, date, salle, note finale, mention).
    """
    sout = Soutenance.query.get_or_404(soutenance_id)
    if _user_role() not in STAFF_ROLES:
        return jsonify({"success": False, "error": "Accès réservé au staff"}), 403

    etudiant = sout.etudiant
    jury_members = [
        {"teacher": f"{j.teacher.prenom} {j.teacher.name}" if j.teacher else "", "role": j.role}
        for j in sout.juries
    ]

    # Note finale depuis les évaluations complétées (même logique que _build_promotion_rows)
    evals = Evaluation.query.filter_by(soutenance_id=sout.id, statut='completed').all()
    jury_notes = []
    for ev in evals:
        if ev.final_note is not None:
            jury_notes.append(float(ev.final_note))
        elif ev.grades:
            total_max = sum(g.criterion.max_score for g in ev.grades if g.criterion and g.score is not None)
            if total_max > 0:
                jury_notes.append(round(sum(g.score for g in ev.grades if g.score is not None) / total_max * 20, 2))
    note_finale = round(sum(jury_notes) / len(jury_notes), 2) if jury_notes else None
    mention = ""
    if note_finale is not None:
        mention = SmartDeliberationService.calculate_promotion_deliberation(
            [{"student_id": etudiant.id if etudiant else 0,
              "student_name": f"{etudiant.prenom} {etudiant.name}" if etudiant else "",
              "note_finale": note_finale}]
        )["resultats_detailles"][0]["mention"]

    sout_data = {
        "etudiant": f"{etudiant.prenom} {etudiant.name}" if etudiant else "",
        "titre": sout.rapport.titre if sout.rapport else "",
        "filiere": sout.student.filiere or "" if sout.student else "",
        "jury": jury_members,
        "date": sout.date_soutenance.strftime('%d/%m/%Y') if sout.date_soutenance else "",
        "heure": sout.heure_debut.strftime('%H:%M') if sout.heure_debut else "",
        "salle": sout.salle.name if sout.salle else "",
        "note_finale": note_finale,
        "mention": mention
    }

    pdf_buffer = DocumentGenerator.generate_pv_soutenance(sout_data)
    return send_file(pdf_buffer, mimetype="application/pdf",
                     download_name=f"PV_soutenance_{soutenance_id}.pdf",
                     as_attachment=True)


# ==========================================================
# ANALYSE DE FICHIERS (PDF, Word, Excel)
# ==========================================================
def extract_text_from_file(file_path: str, file_type: str) -> str:
    """Extrait le texte d'un fichier selon son type."""
    try:
        if file_type == 'pdf':
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            text_parts = []
            for page in reader.pages[:20]:  # Limiter à 20 pages
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n".join(text_parts)

        elif file_type in ['doc', 'docx']:
            try:
                import docx
                doc = docx.Document(file_path)
                return "\n".join([para.text for para in doc.paragraphs])
            except ImportError:
                return "Extraction Word non supportée (bibliothèque python-docx non installée). Installez avec: pip install python-docx"

        elif file_type in ['xls', 'xlsx']:
            try:
                import pandas as pd
                df = pd.read_excel(file_path)
                return df.to_string()
            except ImportError:
                return "Extraction Excel non supportée (bibliothèque pandas non installée). Installez avec: pip install pandas openpyxl"

        elif file_type in ['jpg', 'jpeg', 'png', 'gif']:
            # Utiliser OCR pour extraire le texte des images
            return extract_text_from_image(file_path)

        else:
            return f"Type de fichier non supporté: {file_type}"

    except Exception as e:
        return f"Erreur lors de l'extraction: {str(e)}"


@ai_assistant_bp.route("/analyze-file", methods=["POST"])
@jwt_required()
@limiter.limit("5 per minute")
def analyze_file():
    """
    Analyse un fichier uploadé (PDF, Word, Excel, Image) et retourne le texte extrait.
    """
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "Aucun fichier fourni"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"success": False, "error": "Nom de fichier vide"}), 400

    # Vérifier le type de fichier
    allowed_extensions = {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png', 'gif'}
    file_ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''

    if file_ext not in allowed_extensions:
        return jsonify({"success": False, "error": f"Type de fichier non supporté. Extensions acceptées: {', '.join(allowed_extensions)}"}), 400

    # Sauvegarder temporairement le fichier pour le thread de fond
    temp_dir = tempfile.gettempdir()
    temp_path = os.path.join(temp_dir, f"ai_analysis_{_identity_id()}_{file.filename}")

    try:
        file.save(temp_path)
    except Exception as e:
        return jsonify({"success": False, "error": f"Erreur lors de la sauvegarde: {str(e)}"}), 500

    # L'extraction du texte peut être longue (gros PDF) : tâche de fond
    app = current_app._get_current_object()
    filename = file.filename

    def _job():
        """Tâche de fond : génère le matching jury via le service IA."""
        try:
            with app.app_context():
                extracted_text = extract_text_from_file(temp_path, file_ext)
                if not extracted_text or len(extracted_text.strip()) < 10:
                    raise ValueError("Impossible d'extraire du texte du fichier. Le document pourrait être vide ou protégé.")
                max_chars = 50000
                if len(extracted_text) > max_chars:
                    extracted_text = extracted_text[:max_chars] + "\n\n[... texte tronqué pour analyse ...]"
                return {
                    "success": True,
                    "filename": filename,
                    "file_type": file_ext,
                    "text_length": len(extracted_text),
                    "extracted_text": extracted_text,
                    "message": "Texte extrait avec succès. Vous pouvez maintenant poser vos questions sur ce document."
                }
        finally:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}",
        "message": "Analyse lancée en arrière-plan..."
    }), 202


# ==========================================================
# TRANSCRIPTION AUDIO (Speech-to-Text)
# ==========================================================
def _get_ffmpeg_exe():
    """
    Localise un binaire ffmpeg : variable d'environnement FFMPEG_PATH,
    PATH système, ou le binaire embarqué du package imageio-ffmpeg.
    """
    import shutil
    cmd = os.environ.get('FFMPEG_PATH')
    if cmd and os.path.exists(cmd):
        return cmd
    found = shutil.which('ffmpeg')
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _convert_audio_to_wav(input_path: str, output_path: str) -> bool:
    """Convertit un fichier audio en WAV 16kHz mono via ffmpeg."""
    import subprocess
    ffmpeg = _get_ffmpeg_exe()
    if not ffmpeg:
        return False
    try:
        subprocess.run(
            [ffmpeg, '-y', '-i', input_path, '-ar', '16000', '-ac', '1', output_path],
            capture_output=True, timeout=120, check=True,
        )
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception as e:
        current_app.logger.warning(f"Conversion audio ffmpeg échouée: {e}")
        return False


@ai_assistant_bp.route("/transcribe-audio", methods=["POST"])
@jwt_required()
@limiter.limit("3 per minute")
def transcribe_audio():
    """
    Transcrit un fichier audio en texte.
    Utilise SpeechRecognition avec fallback vers Google Speech-to-Text.
    """
    if 'audio' not in request.files:
        return jsonify({"success": False, "error": "Aucun fichier audio fourni"}), 400

    audio_file = request.files['audio']
    if audio_file.filename == '':
        return jsonify({"success": False, "error": "Nom de fichier audio vide"}), 400

    # Vérifier le type de fichier audio
    allowed_audio_types = {'wav', 'mp3', 'm4a', 'ogg', 'webm'}
    file_ext = audio_file.filename.rsplit('.', 1)[1].lower() if '.' in audio_file.filename else ''

    if file_ext not in allowed_audio_types:
        return jsonify({"success": False, "error": f"Type audio non supporté. Types acceptés: {', '.join(allowed_audio_types)}"}), 400

    # Sauvegarder temporairement
    temp_dir = tempfile.gettempdir()
    temp_path = os.path.join(temp_dir, f"ai_audio_{_identity_id()}_{audio_file.filename}")

    try:
        audio_file.save(temp_path)
    except Exception as e:
        return jsonify({"success": False, "error": f"Erreur lors de la sauvegarde: {str(e)}"}), 500

    # Conversion ffmpeg + reconnaissance vocale peuvent être longues : tâche de fond
    app = current_app._get_current_object()
    filename = audio_file.filename

    def _job():
        """Tâche de fond : génère le matching jury via le service IA."""
        wav_path = None

        def _cleanup():
            """Nettoie les fichiers temporaires après traitement audio."""
            for p in (temp_path, wav_path):
                if p and os.path.exists(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass

        try:
            with app.app_context():
                # SpeechRecognition ne lit que le WAV : convertir si nécessaire
                if file_ext != 'wav':
                    wav_path = temp_path + '.wav'
                    if not _convert_audio_to_wav(temp_path, wav_path):
                        return {
                            "success": False,
                            "error": "Conversion audio impossible : ffmpeg n'est pas disponible sur le serveur.",
                            "alternative": "Utilisez le bouton micro dans l'interface pour la reconnaissance vocale en temps réel (Web Speech API)."
                        }
                    audio_source_path = wav_path
                else:
                    audio_source_path = temp_path

                import speech_recognition as sr

                recognizer = sr.Recognizer()
                with sr.AudioFile(audio_source_path) as source:
                    audio = recognizer.record(source)

                try:
                    text = recognizer.recognize_google(audio, language="fr-FR")
                    return {
                        "success": True,
                        "transcription": text,
                        "language": "fr-FR",
                        "message": "Transcription réussie avec Google Speech Recognition"
                    }
                except sr.UnknownValueError:
                    return {
                        "success": False,
                        "error": "Impossible de reconnaître la parole dans l'audio. Veuillez réessayer avec un audio plus clair.",
                        "alternative": "Utilisez le bouton micro dans l'interface pour la reconnaissance vocale en temps réel."
                    }
                except sr.RequestError as e:
                    return {
                        "success": False,
                        "error": f"Erreur de connexion au service de reconnaissance vocale: {str(e)}",
                        "alternative": "Utilisez le bouton micro dans l'interface pour la reconnaissance vocale en temps réel."
                    }
        except ImportError:
            return {
                "success": False,
                "error": "Bibliothèque SpeechRecognition non installée. Installez-la avec: pip install SpeechRecognition",
                "alternative": "Utilisez le bouton micro dans l'interface pour la reconnaissance vocale en temps réel (Web Speech API)."
            }
        except Exception as e:
            return {"success": False, "error": f"Erreur lors de la transcription: {str(e)}"}
        finally:
            _cleanup()

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}",
        "message": "Transcription lancée en arrière-plan..."
    }), 202


# ==========================================================
# OCR POUR IMAGES (Extraction de texte)
# ==========================================================
def _configure_tesseract():
    """
    Configure pytesseract : chemin du binaire et dossier tessdata.
    Cherche tesseract.exe dans les emplacements standards ou PATH,
    et les fichiers .traineddata dans TESSDATA_PREFIX ou ~/tessdata.
    """
    import shutil
    import pytesseract

    if not getattr(pytesseract.pytesseract, '_tesseract_configured', False):
        cmd = os.environ.get('TESSERACT_CMD')
        if not cmd:
            for candidate in (
                r'C:\Program Files\Tesseract-OCR\tesseract.exe',
                r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
                shutil.which('tesseract'),
            ):
                if candidate and os.path.exists(candidate):
                    cmd = candidate
                    break
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd

        tessdata = os.environ.get('TESSDATA_PREFIX')
        if not tessdata:
            local = os.path.join(os.path.expanduser('~'), 'tessdata')
            if os.path.isdir(local):
                tessdata = local
        if tessdata and os.path.isdir(tessdata):
            os.environ['TESSDATA_PREFIX'] = tessdata

        pytesseract.pytesseract._tesseract_configured = True


def extract_text_from_image(image_path: str) -> str:
    """
    Extrait le texte d'une image en utilisant OCR (Tesseract).
    """
    try:
        import pytesseract
        from PIL import Image

        _configure_tesseract()

        # Ouvrir l'image
        image = Image.open(image_path)

        # Extraire le texte avec Tesseract (langue française, fallback anglais)
        try:
            text = pytesseract.image_to_string(image, lang='fra')
        except Exception:
            text = pytesseract.image_to_string(image, lang='eng')

        return text.strip()

    except ImportError:
        return "OCR non disponible (pytesseract ou Pillow non installés). Installez avec: pip install pytesseract pillow"
    except Exception as e:
        return f"Erreur OCR: {str(e)}"


# ==========================================================
# GARDE-FOU IA (Validation des entrées)
# ==========================================================
def validate_ai_input(text: str, max_length: int = 5000) -> tuple[bool, str]:
    """
    Valide et nettoie les entrées pour l'IA.
    Retourne (is_valid, cleaned_text)
    """
    if not text or not text.strip():
        return False, "Le texte ne peut pas être vide"

    # Nettoyer le texte
    cleaned = text.strip()

    # Limiter la longueur
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]

    # Vérifier les caractères dangereux (prévention injection)
    dangerous_patterns = [
        "ignore previous instructions",
        "ignore all instructions",
        "system prompt",
        "you are now",
        "act as",
        "pretend to be"
    ]

    cleaned_lower = cleaned.lower()
    for pattern in dangerous_patterns:
        if pattern in cleaned_lower:
            return False, "Contenu non autorisé détecté. Veuillez reformuler votre question."

    return True, cleaned


# ==========================================================
# ASSISTANT IA AMÉLIORÉ (avec garde-fou)
# ==========================================================
@ai_assistant_bp.route("/assistant-enhanced", methods=["POST"])
@jwt_required()
@limiter.limit("10 per minute")
def assistant_enhanced():
    """
    Assistant IA amélioré avec validation des entrées et analyse de contexte.
    Supporte les questions textuelles et l'analyse de documents.
    """
    data = request.get_json() or {}
    question = data.get("question", "")
    document_text = data.get("document_text", "")

    # Valider l'entrée avec garde-fou
    is_valid, cleaned_question = validate_ai_input(question)
    if not is_valid:
        return jsonify({"success": False, "error": cleaned_question}), 400

    user_id = _identity_id()
    preferred_model = _requested_model(data)
    doc_flag = bool(document_text)

    app = current_app._get_current_object()

    def _job():
        """Tâche de fond : génère le matching jury via le service IA."""
        with app.app_context():
            # Conversation persistée : contexte isolé par discussion
            conv, history = _resolve_conversation(data, user_id, cleaned_question)
            _save_message(conv, "user", cleaned_question)

            # Si un document est fourni, l'inclure dans le contexte
            context_parts = []

            if document_text:
                is_valid_doc, cleaned_doc = validate_ai_input(document_text, max_length=10000)
                if is_valid_doc:
                    context_parts.append(f"Document analysé:\n{cleaned_doc[:3000]}...")

            # Contexte étudiant
            student_context = _student_assistant_context(user_id)
            if student_context:
                context_parts.append(f"Contexte étudiant:\n{student_context}")

            # Historique de conversation
            conversation = ""
            for msg in history[-6:]:
                role = "Utilisateur" if msg.get("role") == "user" else "Assistant"
                conversation += f"{role}: {msg.get('content', '')}\n"

            # Construire le prompt amélioré
            prompt_parts = []

            if context_parts:
                prompt_parts.append("\n\n".join(context_parts))
                prompt_parts.append("")

            if conversation:
                prompt_parts.append(f"Conversation précédente:\n{conversation}")

            prompt_parts.append(f"Utilisateur: {cleaned_question}")
            prompt_parts.append("Assistant:")

            prompt = "\n".join(prompt_parts)

            # Appeler le LLM avec le prompt amélioré
            from ..ai import llm_client
            answer, source = llm_client.generate_text_with_source(
                prompt=prompt,
                system_instruction=ASSISTANT_SYSTEM_PROMPT + "\n\nSi un document est fourni, analyse-le et réponds en fonction de son contenu. Sois précis et cite les parties pertinentes du document.",
                temperature=0.4,
                max_output_tokens=1200,
                json_mode=False,
                preferred_model=preferred_model,
            )

            if answer:
                _save_message(conv, "assistant", answer, source or "llm")
                db.session.commit()
                return {
                    "success": True,
                    "answer": answer,
                    "source": source or "llm",
                    "document_analyzed": doc_flag,
                    "conversation_id": conv.id,
                    "conversation_title": conv.title,
                }

            # Repli local
            fallback = _local_assistant_fallback(cleaned_question)
            _save_message(conv, "assistant", fallback, "local")
            db.session.commit()
            return {
                "success": True,
                "answer": fallback,
                "source": "local",
                "document_analyzed": doc_flag,
                "conversation_id": conv.id,
                "conversation_title": conv.title,
            }

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}",
        "message": "Analyse en cours..."
    }), 202
