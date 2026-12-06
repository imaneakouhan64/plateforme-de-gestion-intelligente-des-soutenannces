"""
Routes espace étudiant : dashboard, rapports, soutenances, profil.
Toutes les routes sont protégées par @student_only (JWT requis).
"""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..utils.security import student_only

from ..dao.rapport_dao import RapportDAO
from ..dao.soutenance_dao import SoutenanceDAO
from ..dao.student_dao import StudentDAO

student_bp = Blueprint(
    "student",
    __name__,
    url_prefix="/api/v1/student"
)

# ===============================
# DASHBOARD
# ===============================
@student_bp.route("/dashboard", methods=["GET"])
@jwt_required()
@student_only
def dashboard():
    """Vue d'ensemble étudiant : dernier rapport + soutenance en cours."""
    student_id = int(get_jwt_identity())

    rapport = RapportDAO.get_latest_by_student(student_id)
    soutenance = SoutenanceDAO.get_by_student(student_id)

    return jsonify({
        "rapport": rapport.to_dict() if rapport else None,
        "soutenance": soutenance.to_dict() if soutenance else None
    })


# ===============================
# MES RAPPORTS
# ===============================
@student_bp.route("/rapports", methods=["GET"])
@jwt_required()
@student_only
def mes_rapports():
    """Retourne les rapports déposés par l'étudiant connecté."""
    student_id = int(get_jwt_identity())

    rapports = RapportDAO.get_all_by_student(student_id)
    return jsonify([r.to_dict() for r in rapports])


# ===============================
# SOUTENANCES ÉTUDIANT
# ===============================
def _soutenance_payload(soutenance):
    """Sérialise une soutenance pour le frontend étudiant."""
    return {
        "id": soutenance.id,
        # date + heure combinées pour le frontend
        "date_debut": f"{soutenance.date_soutenance} {soutenance.heure_debut}",

        "duree_minutes": soutenance.duree_minutes,
        "statut": soutenance.statut,
        "student_present": soutenance.student_present,

        # salle
        "salle": soutenance.salle.name if soutenance.salle else None,

        # jury
        "jury": [
            {
                "id": j.teacher.id,
                "nom": f"{j.teacher.prenom} {j.teacher.name}",
                "role": j.role
            }
            for j in soutenance.juries
        ]
    }


@student_bp.route("/soutenances", methods=["GET"])
@jwt_required()
@student_only
def student_soutenances():
    """Liste toutes les soutenances de l'étudiant connecté (hors annulées)."""
    student_id = int(get_jwt_identity())
    soutenances = SoutenanceDAO.get_all_by_student(student_id)
    return jsonify([_soutenance_payload(s) for s in soutenances]), 200


# ===============================
# PROFIL ÉTUDIANT
# ===============================
def _profile_payload(user, student):
    """Sérialise le profil complet (user + student) pour le frontend."""
    return {
        "id": user.id,
        "name": user.name,
        "prenom": user.prenom,
        "email": user.email,
        "role": user.role,
        "cin": student.cin if student else None,
        "cne": student.cne if student else None,
        "tel": student.tel if student else None,
        "filiere": student.filiere if student else None,
        "niveau": student.niveau if student else None,
    }


@student_bp.route("/profile", methods=["GET"])
@jwt_required()
@student_only
def get_profile():
    """Retourne le profil de l'étudiant connecté."""
    user_id = int(get_jwt_identity())
    user, student = StudentDAO.get_full_profile(user_id)
    return jsonify(_profile_payload(user, student)), 200


@student_bp.route("/profile", methods=["PUT"])
@jwt_required()
@student_only
def update_profile():
    """Met à jour le profil de l'étudiant connecté."""
    user_id = int(get_jwt_identity())
    user, student = StudentDAO.get_full_profile(user_id)
    user, student = StudentDAO.update_profile(user, student, request.get_json() or {})
    return jsonify(_profile_payload(user, student)), 200
