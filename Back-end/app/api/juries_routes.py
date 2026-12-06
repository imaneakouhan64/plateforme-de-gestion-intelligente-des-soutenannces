"""
Routes de gestion des jurys : membres par soutenance, ajout/suppression,
enseignants disponibles, liste complète.
"""
# routes/jurys.py - CORRECTION
from flask import Blueprint, jsonify
from ..models import Jury, Soutenance, User
from flask_jwt_extended import jwt_required
from ..utils.security import staff_only

jurys_bp = Blueprint('jurys_bp', __name__, url_prefix='/api/jurys')


# Récupérer les enseignants disponibles pour un jury
@jurys_bp.route('/teachers/available', methods=['GET'])
@jwt_required()
@staff_only
def get_available_teachers():
    """Liste les enseignants/jurys disponibles pour constituer un jury."""
    # Récupérer tous les enseignants (role = 'teacher' ou 'jury')
    teachers = User.query.filter(User.role.in_(['teacher', 'jury'])).all()

    result = []
    for teacher in teachers:
        result.append({
            'id': teacher.id,
            'name': f"{teacher.prenom} {teacher.name}",
            'email': teacher.email,
            'role': teacher.role
        })

    return jsonify(result)


# Récupérer les soutenances avec leurs jurys
@jurys_bp.route('/soutenances/with-jurys', methods=['GET'])
@jwt_required()
@staff_only
def get_soutenances_with_jurys():
    """Retourne toutes les soutenances avec leurs jurys et étudiants."""
    soutenances = Soutenance.query.all()

    result = []
    for soutenance in soutenances:
        # Récupérer les jurys de cette soutenance
        jurys = Jury.query.filter_by(soutenance_id=soutenance.id).all()

        jury_list = []
        for jury in jurys:
            teacher = User.query.get(jury.teacher_id)
            if teacher:
                jury_list.append({
                    'id': jury.id,
                    'teacher_id': teacher.id,
                    'teacher_name': f"{teacher.prenom} {teacher.name}",
                    'teacher_email': teacher.email,  # CORRECTION : Ajouter l'email
                    'role': jury.role,
                    'role_label': get_role_label(jury.role)
                })

        # Récupérer l'étudiant
        student_user = User.query.get(soutenance.student_id) if soutenance.student_id else None
        student_info = None
        if student_user:
            student_info = {
                'id': student_user.id,
                'name': f"{student_user.prenom} {student_user.name}",
                'email': student_user.email
            }

        result.append({
            'id': soutenance.id,
            'date_soutenance': soutenance.date_soutenance.isoformat() if soutenance.date_soutenance else None,
            'heure_debut': str(soutenance.heure_debut) if soutenance.heure_debut else None,
            'duree_minutes': soutenance.duree_minutes,
            'statut': soutenance.statut,
            'salle': soutenance.salle.name if soutenance.salle else None,
            'student': student_info,
            'jurys': jury_list,
            'president': next((j for j in jury_list if j['role'] == 'president'), None),
            'membres': [j for j in jury_list if j['role'] == 'member'],
            'superviseur': next((j for j in jury_list if j['role'] == 'supervisor'), None)
        })

    return jsonify(result)


# NOUVELLE ROUTE : Récupérer tous les jurys
@jurys_bp.route('/all', methods=['GET'])
@jwt_required()
@staff_only
def get_all_jurys():
    """Retourne la liste de tous les membres jury avec leurs statistiques."""
    jurys = Jury.query.all()

    result = []
    for jury in jurys:
        teacher = User.query.get(jury.teacher_id)
        soutenance = Soutenance.query.get(jury.soutenance_id)
        student_user = User.query.get(soutenance.student_id) if soutenance and soutenance.student_id else None

        if teacher and soutenance:
            result.append({
                'id': jury.id,
                'soutenance_id': jury.soutenance_id,
                'teacher_id': teacher.id,
                'teacher_name': f"{teacher.prenom} {teacher.name}",
                'teacher_email': teacher.email,
                'role': jury.role,
                'role_label': get_role_label(jury.role),
                'soutenance_date': soutenance.date_soutenance.isoformat() if soutenance.date_soutenance else None,
                'student_name': f"{student_user.prenom} {student_user.name}" if student_user else "Non spécifié",
                'salle_name': soutenance.salle.name if soutenance.salle else "Non spécifiée"
            })

    return jsonify(result)


# Fonction helper pour les labels des rôles
def get_role_label(role):
    """Retourne le libellé français du rôle jury (président, rapporteur, examinateur)."""
    labels = {
        'president': 'Encadrant pédagogique',
        'member': 'Membre du Jury',
        'supervisor': 'Encadrant'
    }
    return labels.get(role, role)