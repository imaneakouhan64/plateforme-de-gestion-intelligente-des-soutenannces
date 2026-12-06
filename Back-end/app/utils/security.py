from flask_jwt_extended import get_jwt
from functools import wraps
from flask import jsonify

def roles_required(*allowed_roles):
    """
    Décorateur générique pour restreindre l'accès à un ou plusieurs rôles.
    Exemple: @roles_required('admin', 'chef')
    """
    def decorator(fn):
        """Décorateur de protection par rôle (vérifie le JWT et le rôle utilisateur)."""
        @wraps(fn)
        def wrapper(*args, **kwargs):
            """Fonction interne du décorateur de sécurité par rôle."""
            claims = get_jwt()
            user_role = claims.get("role")
            if user_role not in allowed_roles:
                return jsonify({
                    "error": "Accès refusé", 
                    "message": f"Ce point d'accès requiert l'un des rôles suivants: {list(allowed_roles)}"
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def student_only(fn):
    """Accès réservé aux étudiants"""
    return roles_required("student")(fn)

def admin_only(fn):
    """Accès réservé aux administrateurs"""
    return roles_required("admin")(fn)

def teacher_only(fn):
    """Accès réservé aux professeurs / jurys / chefs de filière"""
    return roles_required("teacher", "chef de filiere", "jury")(fn)

def admin_or_teacher_only(fn):
    """Accès pour admin, chef de filière ou professeur/jury"""
    return roles_required("admin", "chef", "teacher", "chef de filiere", "jury")(fn)

def staff_only(fn):
    """Lecture réservée au personnel (admin, chef, teacher, chef de filiere, jury)."""
    return roles_required("admin", "chef", "teacher", "chef de filiere", "jury")(fn)

def admin_staff_only(fn):
    """Gestion administrative : admin, chef, teacher ou chef de filière. Le rôle jury est exclu
    pour garantir la séparation entre l'espace administration et l'espace jury."""
    return roles_required("admin", "chef", "teacher", "chef de filiere")(fn)
