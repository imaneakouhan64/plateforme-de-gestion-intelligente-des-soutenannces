from flask import Blueprint, jsonify, request, send_file, current_app, make_response
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.utils.security import teacher_only
from app.services import jury_dashboard_service
from app.models import db, Rapport

jury_dashboard_bp = Blueprint('jury_dashboard_bp', __name__, url_prefix='/api/jury')

from app.services.audit_service_impl import analyze_pdf
import os


def _resolve_rapport_path(rapport):
    """Résout le chemin physique du PDF du rapport (absolu ou relatif)."""
    if not rapport.storage_path:
        return None
    file_path = rapport.storage_path
    if not os.path.isabs(file_path):
        file_path = os.path.join(os.getcwd(), file_path)
    if not os.path.exists(file_path):
        file_path = os.path.join(current_app.config.get("UPLOAD_FOLDER", ""), rapport.storage_path)
    return file_path if os.path.exists(file_path) else None


@jury_dashboard_bp.route('/evaluation/<int:rapport_id>/audit-async', methods=['POST'])
@jwt_required()
@teacher_only
def audit_report_async(rapport_id):
    """
    Lance l'audit IA en tâche de fond : l'interface reste libre.
    Le résultat est persisté en BDD (table async_tasks) et retrouvable
    via GET /api/ai/tasks/<task_id> même après navigation ou redémarrage.
    """
    rapport = Rapport.query.get_or_404(rapport_id)
    file_path = _resolve_rapport_path(rapport)
    if not file_path:
        return jsonify({"message": "Fichier du rapport introuvable sur le serveur"}), 404

    from app.tasks import submit_task

    def _job():
        """Tâche de fond : exécute l'audit IA du PDF."""
        return analyze_pdf(file_path)

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "poll_url": f"/api/ai/tasks/{task_id}",
    }), 202


# ==========================================================
# PROFIL DU JURY
# ==========================================================
def _jury_user_id():
    """Extrait l'ID du membre jury connecté."""
    identity = get_jwt_identity()
    return int(identity.get('id')) if isinstance(identity, dict) else int(identity)


@jury_dashboard_bp.route('/profile', methods=['GET'])
@jwt_required()
@teacher_only
def jury_get_profile():
    """Retourne le profil du membre jury connecté."""
    from app.models import User
    uid = _jury_user_id()
    user = User.query.get_or_404(uid)
    return jsonify({
        'id': user.id,
        'prenom': user.prenom,
        'name': user.name,
        'email': user.email,
        'role': user.role,
        'specialite': user.specialite,
        'bio': user.bio,
    }), 200


@jury_dashboard_bp.route('/profile', methods=['PUT'])
@jwt_required()
@teacher_only
def jury_update_profile():
    """Met à jour le profil du membre jury connecté."""
    from app.models import User
    uid = _jury_user_id()
    user = User.query.get_or_404(uid)
    data = request.get_json() or {}
    if 'prenom' in data:
        user.prenom = (data.get('prenom') or '').strip() or user.prenom
    if 'name' in data:
        user.name = (data.get('name') or '').strip() or user.name
    if 'specialite' in data:
        user.specialite = (data.get('specialite') or '').strip() or None
    if 'bio' in data:
        user.bio = (data.get('bio') or '').strip() or None
    db.session.commit()
    return jsonify({'success': True, 'message': 'Profil mis à jour'}), 200


@jury_dashboard_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@teacher_only
def get_dashboard_data():
    """Retourne les statistiques du tableau de bord jury (rapports, évaluations, moyennes)."""
    try:
        identity = get_jwt_identity()
        current_user_id = int(identity.get('id')) if isinstance(identity, dict) else int(identity)
        kpis = jury_dashboard_service.get_dashboard_stats(current_user_id)
        upcoming = jury_dashboard_service.get_upcoming_soutenances(current_user_id)
        
        return jsonify({
            "kpis": kpis,
            "upcoming_soutenances": upcoming
        }), 200
    except Exception as e:
        current_app.logger.error(f"Erreur dashboard jury: {e}")
        return jsonify({"message": "Server error"}), 500

@jury_dashboard_bp.route('/reports', methods=['GET'])
@jwt_required()
@teacher_only
def get_reports():
    """Retourne les rapports assignés au jury avec leur statut d'évaluation."""
    try:
        identity = get_jwt_identity()
        current_user_id = int(identity.get('id')) if isinstance(identity, dict) else int(identity)
        reports = jury_dashboard_service.get_assigned_reports(current_user_id)
        return jsonify(reports), 200
    except Exception as e:
        current_app.logger.error(f"Erreur rapports jury: {e}")
        return jsonify({"message": "Server error"}), 500

@jury_dashboard_bp.route('/evaluation/<int:rapport_id>', methods=['GET'])
@jwt_required()
@teacher_only
def get_evaluation(rapport_id):
    """Retourne l'évaluation existante d'un rapport pour le jury connecté."""
    try:
        identity = get_jwt_identity()
        current_user_id = int(identity.get('id')) if isinstance(identity, dict) else int(identity)
        data, error = jury_dashboard_service.get_evaluation_details(current_user_id, rapport_id)
        
        if error:
            return jsonify({"message": error}), 403 # or 404
            
        return jsonify(data), 200
    except Exception as e:
        current_app.logger.error(f"Erreur évaluation jury: {e}")
        return jsonify({"message": "Server error"}), 500

@jury_dashboard_bp.route('/evaluation', methods=['POST'])
@jwt_required()
@teacher_only
def save_evaluation():
    """Enregistre ou soumet l'évaluation notée d'un rapport (déclenche le passage de la soutenance à 'done')."""
    try:
        identity = get_jwt_identity()
        current_user_id = int(identity.get('id')) if isinstance(identity, dict) else int(identity)
        data = request.get_json()
        
        evaluation, error = jury_dashboard_service.save_evaluation(current_user_id, data)
        
        if error:
            return jsonify({"message": error}), 400
            
        return jsonify({"message": "Evaluation saved", "id": evaluation.id}), 200
    except Exception as e:
        current_app.logger.error(f"Erreur sauvegarde évaluation: {e}")
        return jsonify({"message": "Server error"}), 500

@jury_dashboard_bp.route('/rapports/<int:rapport_id>/view', methods=['GET'])
@jwt_required()
@teacher_only
def view_rapport(rapport_id):
    """Sert le fichier PDF du rapport pour consultation."""
    identity = get_jwt_identity()
    current_user_id = int(identity.get('id')) if isinstance(identity, dict) else int(identity)
    
    # 1. Verify user is a jury (or teacher)
    # Ideally should check if assigned, but for now just check role/existence
    # Using service to check assignment + existence
    # Re-using get_evaluation_details logic partially or just direct query
    
    rapport = Rapport.query.get(rapport_id)
    if not rapport:
        return jsonify({"message": "Rapport non trouvé"}), 404
        
    if not rapport.storage_path:
        return jsonify({"message": "Fichier PDF introuvable sur le serveur"}), 404
    
    # Convert relative path to absolute path
    file_path = os.path.join(os.getcwd(), rapport.storage_path)
    
    if not os.path.exists(file_path):
        return jsonify({"message": f"Fichier PDF introuvable: {file_path}"}), 404
        
    try:
        # Create response with send_file
        response = make_response(
            send_file(
                file_path,
                mimetype='application/pdf',
                as_attachment=False,
                download_name=rapport.filename
            )
        )
        
        # Add CORS headers explicitly
        response.headers['Access-Control-Allow-Origin'] = request.headers.get('Origin', '*')
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Access-Control-Expose-Headers'] = 'Content-Disposition, Content-Type, Content-Length'
        
        return response
    except Exception as e:
        current_app.logger.error(f"Erreur service PDF jury: {e}")
        return jsonify({"message": "Erreur lors de la lecture du fichier"}), 500


