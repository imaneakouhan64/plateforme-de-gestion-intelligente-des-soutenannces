"""
Routes d'authentification : inscription, connexion JWT.
Gère les rôles admin, jury, chef de filière et étudiant.
"""
from flask import Blueprint, request, jsonify
from ..schemas.user_schema import LoginSchema, StudentRegisterSchema
from ..services.auth_service import AuthService
from ..extensions import limiter

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


# ===============================
# REGISTER STUDENT (spécifique)
# ===============================
@auth_bp.post("/register/student")
@limiter.limit("3 per minute")
def register_student():
    """Inscription publique d'un compte étudiant (auto-inscription)."""
    data = request.get_json()


    errors = StudentRegisterSchema().validate(data)

    if errors:
        return jsonify({
            "message": "Validation error",
            "errors": errors,
        }), 400

    data["role"] = "student"

    user, error = AuthService.register(data)

    if error:
        return jsonify({"error": error}), 400

    return jsonify({"message": "Student created successfully"}), 201



# ===============================
# LOGIN (TOUS)
# ===============================
@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    """Connexion : retourne un token JWT + les infos de l'utilisateur."""
    data = request.json
    errors = LoginSchema().validate(data)

    if errors:
        return jsonify(errors), 400

    result, error = AuthService.login(data)
    if error:
        return jsonify({"error": error}), 401

    user = result["user"]
    token = result["token"]

    return jsonify({
        "token": token,
        "user": {
            "id": user.id,
            "name": user.name,
            "prenom": user.prenom,
            "email": user.email,
            "role": user.role
        }
    }), 200
