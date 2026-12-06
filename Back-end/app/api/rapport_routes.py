from flask import Blueprint, request, jsonify, send_file, abort, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
import os
from datetime import datetime

from ..dao.rapport_dao import RapportDAO
from ..utils.secure_vault import SecureStorageVault
from ..models import Rapport
from ..extensions import limiter

rapport_bp = Blueprint(
    "rapport",
    __name__,
    url_prefix="/api/v1/rapports"
)

STAFF_ROLES = {"admin", "chef", "teacher", "jury"}


def _identity_id():
    """Extrait l'ID de l'utilisateur connecté depuis le JWT."""
    identity = get_jwt_identity()
    return identity["id"] if isinstance(identity, dict) else identity


def _can_access_rapport(rapport: Rapport) -> bool:
    """Le propriétaire du rapport ou un membre du staff autorisé."""
    claims = get_jwt()
    role = claims.get("role")
    if role in STAFF_ROLES:
        return True
    return str(rapport.auteur_id) == str(_identity_id())


def _resolve_storage_path(storage_path: str) -> str:
    """Résout un storage_path (absolu ou relatif) vers un fichier existant."""
    if os.path.isabs(storage_path) and os.path.exists(storage_path):
        return storage_path
    candidates = [
        storage_path,
        os.path.join(os.getcwd(), storage_path),
        os.path.join(current_app.config.get("UPLOAD_FOLDER", ""), storage_path),
        os.path.join(current_app.root_path, storage_path),
    ]
    norm = storage_path.replace("\\", "/")
    if "uploads/" in norm:
        tail = norm.split("uploads/", 1)[1]
        candidates += [
            os.path.join(current_app.root_path, "uploads", tail),
            os.path.join(current_app.root_path, "app", "uploads", tail),
        ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return os.path.abspath(candidate)
    return os.path.abspath(storage_path)


# ====================================================
# DÉPÔT SÉCURISÉ DANS LE COFFRE-FORT NUMÉRIQUE (VAULT)
# ====================================================
@rapport_bp.route("/upload", methods=["POST"])
@jwt_required()
@limiter.limit("5 per minute")
def upload_rapport():
    """Reçoit le dépôt d'un rapport PDF étudiant, le stocke dans le vault sécurisé (SHA-256) et met à jour le statut."""
    student_id = _identity_id()

    file = request.files.get("file")
    titre = request.form.get("titre")

    if not file or not titre:
        return jsonify({"error": "Fichier PDF ou titre manquant"}), 400

    upload_folder = current_app.config.get("UPLOAD_FOLDER", os.path.join(os.getcwd(), "uploads"))

    try:
        # Stockage certifié dans le Vault avec empreinte SHA-256 et vérification binaire
        vault_metadata = SecureStorageVault.store_document(
            file_obj=file,
            student_id=student_id,
            upload_folder=upload_folder
        )

        # Enregistrement en base de données avec l'empreinte certifiée
        rapport = RapportDAO.create(
            auteur_id=student_id,
            titre=titre,
            filename=vault_metadata["filename"],
            storage_path=vault_metadata["storage_path"],
            sha256_hash=vault_metadata["sha256_hash"],
            certified_at=datetime.utcfromtimestamp(vault_metadata["timestamp"])
        )

        return jsonify({
            "message": "Mémoire déposé et certifié avec succès dans le coffre-fort numérique.",
            "rapport_id": rapport.id,
            "certificat_securite": {
                "sha256_hash": vault_metadata["sha256_hash"],
                "horodatage": vault_metadata["timestamp"],
                "statut": vault_metadata["verification_status"],
                "taille_octets": vault_metadata["file_size_bytes"]
            }
        }), 201

    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as e:
        current_app.logger.error(f"Erreur upload rapport: {e}")
        return jsonify({"error": f"Erreur interne de stockage sécurisé: {str(e)}"}), 500


# ====================================================
# TÉLÉCHARGEMENT CONFORME
# ====================================================
@rapport_bp.route("/download/<int:rapport_id>", methods=["GET"])
@jwt_required()
def download_rapport(rapport_id):
    """Télécharge le fichier PDF d'un rapport autorisé."""
    rapport = Rapport.query.get_or_404(rapport_id)

    if not _can_access_rapport(rapport):
        return jsonify({"error": "Accès refusé à ce document"}), 403

    resolved_path = _resolve_storage_path(rapport.storage_path)
    if not os.path.exists(resolved_path):
        abort(404, "Fichier physique introuvable.")

    return send_file(
        resolved_path,
        as_attachment=True,
        download_name=rapport.filename
    )
