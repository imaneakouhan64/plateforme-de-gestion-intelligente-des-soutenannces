from flask import Blueprint, request, jsonify, current_app, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
import os
import re
import uuid
from datetime import datetime
from ..extensions import db
from ..models import (
    DefenseCampaign, RequiredDocument, StudentDefenseFile,
    DocumentSubmission, DocumentVerification, DefenseNotification, User, Student, Soutenance
)
from ..utils.security import roles_required
from ..utils.secure_vault import SecureStorageVault
from ..extensions import limiter

defense_bp = Blueprint("defense", __name__, url_prefix="/api/v1/defense")


# ===============================
# UTILITAIRES
# ===============================

def validate_pdf_naming(filename, student):
    """
    Valide que le nom du fichier PDF respecte le format: Nom_Prénom_Filière_Semestre.pdf
    Retourne (is_valid, error_message)
    """
    # Extraire le nom du fichier sans extension
    name = os.path.splitext(filename)[0]

    # Pattern attendu: Nom_Prénom_Filière_Semestre (plus permissif)
    pattern = r'^([A-Za-zÀ-ÿ\s-]+)_([A-Za-zÀ-ÿ\s-]+)_([A-Za-z0-9]+)_([A-Za-z0-9]+)$'

    match = re.match(pattern, name, re.IGNORECASE)

    if not match:
        return False, "Le nom du fichier doit respecter le format: Nom_Prénom_Filière_Semestre.pdf"

    file_nom, file_prenom, file_filiere, file_semestre = match.groups()

    # Récupérer les infos de l'étudiant
    student_info = Student.query.filter_by(user_id=student.id).first()

    if not student_info:
        return False, "Informations étudiant non trouvées"

    # Normaliser pour comparaison (supprimer accents, espaces, tirets, mettre en minuscule)
    def normalize(s):
        """Normalise un nom de fichier pour la vérification de nommage."""
        import unicodedata
        s = unicodedata.normalize('NFKD', s).encode('ASCII', 'ignore').decode('ASCII')
        return s.lower().replace('-', '').replace(' ', '')

    if (normalize(file_nom) != normalize(student.name) or
        normalize(file_prenom) != normalize(student.prenom)):
        return False, f"Le nom/prénom du fichier ({file_nom} {file_prenom}) ne correspond pas à l'étudiant ({student.name} {student.prenom})"

    # Vérifier la filière si disponible (permissif)
    if student_info.filiere and normalize(file_filiere) != normalize(student_info.filiere):
        return False, f"La filière du fichier ({file_filiere}) ne correspond pas à celle de l'étudiant ({student_info.filiere})"

    # Vérifier le semestre si disponible (permissif, accepte M1, M2, S3, S5, S7, etc.)
    if student_info.niveau:
        file_sem = normalize(file_semestre)
        stu_sem = normalize(student_info.niveau)
        # Équivalence S<n> <-> <n>eme annee (ex: S3 = 3eme annee)
        import re as _re
        fs = _re.search(r's(\d+)', file_sem)
        ss = _re.search(r'(\d+)', stu_sem)
        equivalent = bool(fs and ss and fs.group(1) == ss.group(1))
        if file_sem != stu_sem and not equivalent:
            return False, f"Le semestre du fichier ({file_semestre}) ne correspond pas à celui de l'étudiant ({student_info.niveau})"

    return True, None


def get_defense_file_status(defense_file):
    """
    Calcule le statut global d'un dossier de soutenance.
    - pending: aucun document déposé
    - incomplete: certains documents déposés mais d'autres manquants
    - rejected: au moins un document rejeté
    - validated: tous les documents approuvés
    """
    if not defense_file:
        return 'pending'

    # Récupérer les documents requis pour la campagne
    required_docs = RequiredDocument.query.filter_by(campaign_id=defense_file.campaign_id).all()

    if not required_docs:
        return 'pending'

    # Vérifier chaque document requis
    has_any_submission = False
    has_missing = False
    has_rejected = False
    all_approved = True

    for req_doc in required_docs:
        # Chercher la soumission
        submission = DocumentSubmission.query.filter_by(
            defense_file_id=defense_file.id,
            required_document_id=req_doc.id
        ).first()

        if not submission:
            # Document sans soumission numérique : vérifier s'il a été traité physiquement
            physical_verification = DocumentVerification.query.filter_by(
                defense_file_id=defense_file.id,
                required_document_id=req_doc.id,
                submission_id=None
            ).first()
            if physical_verification:
                has_any_submission = True
                if physical_verification.status == 'rejected':
                    has_rejected = True
                    all_approved = False
                elif physical_verification.status != 'approved':
                    all_approved = False
                continue
            has_missing = True
            all_approved = False
            continue

        has_any_submission = True

        # Vérifier la validation
        verification = DocumentVerification.query.filter_by(submission_id=submission.id).first()

        if not verification:
            all_approved = False
        elif verification.status == 'rejected':
            has_rejected = True
            all_approved = False
        elif verification.status != 'approved':
            all_approved = False

    # Logique des statuts
    if has_rejected:
        return 'rejected'
    if not has_any_submission:
        return 'pending'  # Aucun document déposé
    if has_missing:
        return 'incomplete'  # Certains documents manquants
    if all_approved:
        return 'validated'  # Tous les documents approuvés
    return 'complete'  # Tous les documents déposé(s)/traité(s) mais pas encore tous validés


def _norm(value):
    """Normalise une chaîne pour comparaison : minuscules, sans accents, sans espaces superflus."""
    if not value:
        return ''
    import unicodedata
    s = unicodedata.normalize('NFKD', str(value)).encode('ASCII', 'ignore').decode('ASCII')
    return ' '.join(s.lower().split())


def _significant_words(text):
    """Mots significatifs (>=4 lettres, hors mots vides) pour le matching nom de fichier -> document requis."""
    import re as _re
    stop = {'de', 'la', 'le', 'les', 'des', 'du', 'et', 'en', 'd', 'l', 'au', 'aux', 'the', 'of', 'and', 'pour'}
    words = _re.findall(r'[a-zà-ÿ0-9]+', _norm(text))
    return {w for w in words if len(w) >= 4 and w not in stop}


def _filename_matches_required_doc(filename, req_doc, student):
    """
    Vrai si le nom du fichier correspond au document requis :
    - partage au moins un mot significatif avec le nom du document
      (ex: attestation_de_stage.pdf -> Attestation de stage)
    - pour le rapport principal : accepte aussi le format
      Nom_Prénom_Filière_Semestre.pdf
    """
    fname_words = _significant_words(os.path.splitext(filename)[0])
    doc_words = _significant_words(req_doc.name or '')
    # Le nom du fichier doit contenir TOUS les mots significatifs du document
    # (ex: "attestation_de_stage.pdf" contient {attestation, stage} = "Attestation de stage")
    if fname_words and doc_words and doc_words <= fname_words:
        return True
    # Rapport principal : le format Nom_Prénom_Filière_Semestre est aussi valide
    if req_doc and 'rapport' in _norm(req_doc.name):
        if student is not None:
            valid, _ = validate_pdf_naming(filename, student)
            if valid:
                return True
        # ou le nom contient 'rapport'/'stage' même si pas de mot commun exact
        fname_norm = _norm(os.path.splitext(filename)[0])
        if 'rapport' in fname_norm or 'stage' in fname_norm:
            return True
    return False


def _matches_target(values, target):
    """Vrai si target (ou l'un de ses alias normalisés) figure dans values."""
    if not values:
        return True  # liste vide = cible tout le monde
    norm_values = {_norm(v) for v in values}
    return _norm(target) in norm_values


def _student_matches_campaign(student_info, campaign):
    """Vrai si l'étudiant (filière/niveau) est ciblé par la campagne."""
    if campaign.filieres and not _matches_target(campaign.filieres, student_info.filiere):
        return False
    if campaign.semestres and not _matches_target(campaign.semestres, student_info.niveau):
        return False
    return True


def create_notification(defense_file_id, student_id, title, message, notification_type='info'):
    """
    Crée une notification pour un étudiant (sans commit - à gérer par l'appelant)
    """
    notification = DefenseNotification(
        defense_file_id=defense_file_id,
        student_id=student_id,
        title=title,
        message=message,
        notification_type=notification_type
    )
    db.session.add(notification)


# ===============================
# ROUTES ADMINISTRATION
# ===============================

@defense_bp.post("/campaigns", endpoint="create_campaign")
@jwt_required()
@roles_required("admin")
def create_campaign():
    """
    Créer une nouvelle campagne de dépôt des dossiers de soutenance
    """
    data = request.json

    try:
        campaign = DefenseCampaign(
            title=data.get('title'),
            description=data.get('description'),
            start_date=datetime.strptime(data.get('start_date'), '%Y-%m-%d').date(),
            end_date=datetime.strptime(data.get('end_date'), '%Y-%m-%d').date(),
            filieres=data.get('filieres', []),
            semestres=data.get('semestres', []),
            created_by=get_jwt_identity()
        )

        db.session.add(campaign)
        db.session.flush()  # Pour avoir l'ID avant d'ajouter les documents

        # Ajouter les documents requis
        required_docs = data.get('required_documents', [])
        for doc_data in required_docs:
            req_doc = RequiredDocument(
                campaign_id=campaign.id,
                name=doc_data.get('name'),
                description=doc_data.get('description'),
                document_type=doc_data.get('document_type', 'both'),
                is_required=doc_data.get('is_required', True),
                order=doc_data.get('order', 0)
            )
            db.session.add(req_doc)

        db.session.commit()

        return jsonify({
            "message": "Campagne créée avec succès",
            "campaign_id": campaign.id
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@defense_bp.get("/campaigns", endpoint="list_campaigns")
@jwt_required()
@roles_required("admin")
def list_campaigns():
    """
    Lister toutes les campagnes de dépôt
    """
    campaigns = DefenseCampaign.query.order_by(DefenseCampaign.created_at.desc()).all()

    return jsonify([{
        "id": c.id,
        "title": c.title,
        "description": c.description,
        "start_date": c.start_date.isoformat(),
        "end_date": c.end_date.isoformat(),
        "filieres": c.filieres,
        "semestres": c.semestres,
        "is_active": c.is_active,
        "created_at": c.created_at.isoformat(),
        "required_documents_count": len(c.required_documents)
    } for c in campaigns]), 200


@defense_bp.put("/campaigns/<int:campaign_id>", endpoint="update_campaign")
@jwt_required()
@roles_required("admin")
def update_campaign(campaign_id):
    """
    Mettre à jour une campagne
    """
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    data = request.json

    try:
        if 'title' in data:
            campaign.title = data['title']
        if 'description' in data:
            campaign.description = data['description']
        if 'start_date' in data:
            campaign.start_date = datetime.strptime(data['start_date'], '%Y-%m-%d').date()
        if 'end_date' in data:
            campaign.end_date = datetime.strptime(data['end_date'], '%Y-%m-%d').date()
        if 'filieres' in data:
            campaign.filieres = data['filieres']
        if 'semestres' in data:
            campaign.semestres = data['semestres']
        if 'is_active' in data:
            campaign.is_active = data['is_active']

        db.session.commit()

        return jsonify({"message": "Campagne mise à jour"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@defense_bp.delete("/campaigns/<int:campaign_id>", endpoint="delete_campaign")
@jwt_required()
@roles_required("admin")
def delete_campaign(campaign_id):
    """
    Supprimer une campagne
    """
    campaign = DefenseCampaign.query.get_or_404(campaign_id)

    try:
        db.session.delete(campaign)
        db.session.commit()

        return jsonify({"message": "Campagne supprimée"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@defense_bp.get("/campaigns/<int:campaign_id>/students", endpoint="list_student_files")
@jwt_required()
@roles_required("admin")
def list_student_files(campaign_id):
    """
    Lister tous les dossiers étudiants pour une campagne.
    Inclut les étudiants ciblés qui n'ont pas encore de dossier
    (statut "pending", has_dossier=False) pour que l'admin voie
    qui n'a rien déposé.
    """
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    defense_files = {
        df.student_id: df
        for df in StudentDefenseFile.query.filter_by(campaign_id=campaign_id).all()
    }

    # Seuls les étudiants avec profil Student peuvent être ciblés (filière/niveau)
    student_rows = (
        db.session.query(User, Student)
        .join(Student, Student.user_id == User.id)
        .filter(User.role == 'student')
        .all()
    )

    required_count = RequiredDocument.query.filter_by(campaign_id=campaign_id).count()

    # Récupérer les dates de soutenance pour tous les étudiants
    student_ids = [user.id for user, _ in student_rows]
    soutenances_map = {}
    if student_ids:
        soutenances = Soutenance.query.filter(Soutenance.student_id.in_(student_ids)).all()
        for s in soutenances:
            soutenances_map[s.student_id] = s.date_soutenance.isoformat() if s.date_soutenance else None

    result = []
    changed = False
    for user, student_info in student_rows:
        # N'afficher que les étudiants ciblés par la campagne
        if not _student_matches_campaign(student_info, campaign):
            continue

        defense_date = soutenances_map.get(user.id)

        df = defense_files.get(user.id)
        if df is None:
            # Étudiant ciblé sans dossier : visible comme "Non déposé"
            result.append({
                "id": None,
                "campaign_id": campaign_id,
                "student_id": user.id,
                "student_name": f"{user.prenom} {user.name}",
                "status": "pending",
                "submitted_at": None,
                "document_count": 0,
                "verified_count": 0,
                "required_count": required_count,
                "has_dossier": False,
                "defense_date": defense_date,
            })
            continue

        computed = get_defense_file_status(df)
        if df.status != computed:
            df.status = computed
            changed = True
        d = df.to_dict()
        d["status"] = computed
        # Un dossier sans aucun document déposé/vérifié n'existe pas vraiment
        d["has_dossier"] = d["document_count"] > 0 or d["verified_count"] > 0
        d["defense_date"] = defense_date
        result.append(d)

    if changed:
        db.session.commit()

    return jsonify(result), 200


@defense_bp.get("/campaigns/<int:campaign_id>/students/<int:student_id>", endpoint="get_student_file")
@jwt_required()
@roles_required("admin")
def get_student_file(campaign_id, student_id):
    """
    Détails complets du dossier d'un étudiant.
    Si l'étudiant n'a pas encore de dossier, retourne un dossier virtuel
    avec tous les documents requis marqués "non déposés".
    """
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    student_user = User.query.get_or_404(student_id)

    # Récupérer la date de soutenance
    soutenance = Soutenance.query.filter_by(student_id=student_id).first()
    defense_date = soutenance.date_soutenance.isoformat() if soutenance and soutenance.date_soutenance else None

    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first()

    required_docs = RequiredDocument.query.filter_by(campaign_id=campaign_id).all()

    # Dossier virtuel : aucun document déposé
    if defense_file is None:
        documents_status = [{
            "required_document": {
                "id": req_doc.id,
                "name": req_doc.name,
                "description": req_doc.description,
                "document_type": req_doc.document_type,
                "is_required": req_doc.is_required
            },
            "submission": None,
            "verification": None
        } for req_doc in required_docs]

        return jsonify({
            "defense_file": {
                "id": None,
                "campaign_id": campaign_id,
                "student_id": student_id,
                "student_name": f"{student_user.prenom} {student_user.name}",
                "status": "pending",
                "submitted_at": None,
                "validated_at": None,
                "document_count": 0,
                "verified_count": 0,
                "required_count": len(required_docs),
                "has_dossier": False,
                "defense_date": defense_date,
            },
            "documents_status": documents_status,
            "overall_status": "pending"
        }), 200

    documents_status = []
    for req_doc in required_docs:
        submission = DocumentSubmission.query.filter_by(
            defense_file_id=defense_file.id,
            required_document_id=req_doc.id
        ).first()

        if submission:
            verification = DocumentVerification.query.filter_by(submission_id=submission.id).first()
        else:
            # Document physique : vérification liée au document requis (sans soumission)
            verification = DocumentVerification.query.filter_by(
                defense_file_id=defense_file.id,
                required_document_id=req_doc.id,
                submission_id=None
            ).first()

        # Vérification d'intégrité SHA-256 du fichier stocké
        integrity_ok = None
        if submission and submission.sha256_hash and submission.storage_path \
                and os.path.exists(submission.storage_path):
            try:
                with open(submission.storage_path, 'rb') as f:
                    integrity_ok = SecureStorageVault.compute_sha256(f) == submission.sha256_hash
            except OSError:
                integrity_ok = False

        documents_status.append({
            "required_document": {
                "id": req_doc.id,
                "name": req_doc.name,
                "description": req_doc.description,
                "document_type": req_doc.document_type,
                "is_required": req_doc.is_required
            },
            "submission": {
                "id": submission.id,
                "filename": submission.filename,
                "uploaded_at": submission.uploaded_at.isoformat(),
                "naming_valid": submission.naming_valid,
                "naming_error": submission.naming_error,
                "sha256_hash": submission.sha256_hash,
                "integrity_ok": integrity_ok
            } if submission else None,
            "verification": {
                "id": verification.id,
                "status": verification.status,
                "comment": verification.comment,
                "verified_at": verification.verified_at.isoformat() if verification.verified_at else None
            } if verification else None
        })

    # Ajouter les soumissions orphelines (document requis supprimé) pour qu'elles restent visibles
    known_req_ids = {d["required_document"]["id"] for d in documents_status}
    orphan_submissions = [
        s for s in defense_file.document_submissions
        if s.required_document_id not in known_req_ids
    ]
    for submission in orphan_submissions:
        verification = submission.verification
        integrity_ok = None
        if submission.sha256_hash and submission.storage_path \
                and os.path.exists(submission.storage_path):
            try:
                with open(submission.storage_path, 'rb') as f:
                    integrity_ok = SecureStorageVault.compute_sha256(f) == submission.sha256_hash
            except OSError:
                integrity_ok = False

        documents_status.append({
            "required_document": {
                "id": submission.required_document_id,
                "name": submission.required_document.name if submission.required_document else f"Document {submission.required_document_id} (supprimé)",
                "description": "",
                "document_type": "digital",
                "is_required": False
            },
            "submission": {
                "id": submission.id,
                "filename": submission.filename,
                "uploaded_at": submission.uploaded_at.isoformat() if submission.uploaded_at else None,
                "naming_valid": submission.naming_valid,
                "naming_error": submission.naming_error,
                "sha256_hash": submission.sha256_hash,
                "integrity_ok": integrity_ok
            },
            "verification": {
                "id": verification.id,
                "status": verification.status,
                "comment": verification.comment,
                "verified_at": verification.verified_at.isoformat() if verification.verified_at else None
            } if verification else None
        })

    defense_file_dict = defense_file.to_dict()
    defense_file_dict["status"] = get_defense_file_status(defense_file)
    defense_file_dict["has_dossier"] = (
        defense_file_dict["document_count"] > 0 or defense_file_dict["verified_count"] > 0
    )
    defense_file_dict["defense_date"] = defense_date

    return jsonify({
        "defense_file": defense_file_dict,
        "documents_status": documents_status,
        "overall_status": get_defense_file_status(defense_file)
    }), 200


@defense_bp.post("/campaigns/<int:campaign_id>/students/<int:student_id>/verify", endpoint="verify_document")
@jwt_required()
@roles_required("admin")
def verify_document(campaign_id, student_id):
    """
    Valider ou rejeter un document (numérique ou physique)
    """
    data = request.json
    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first_or_404()

    submission_id = data.get('submission_id')
    document_type = data.get('document_type', 'digital')
    status = data.get('status')  # approved, rejected, needs_revision
    comment = data.get('comment')

    try:
        # Si c'est une vérification de fichier numérique
        if submission_id:
            submission = DocumentSubmission.query.filter_by(
                id=submission_id,
                defense_file_id=defense_file.id
            ).first_or_404()

            # Créer ou mettre à jour la vérification
            verification = DocumentVerification.query.filter_by(submission_id=submission_id).first()

            if not verification:
                verification = DocumentVerification(
                    defense_file_id=defense_file.id,
                    submission_id=submission_id,
                    required_document_id=submission.required_document_id,
                    document_type='digital'
                )
                db.session.add(verification)
            else:
                verification.required_document_id = submission.required_document_id

            verification.status = status
            verification.comment = comment
            verification.verified_by = get_jwt_identity()
            verification.verified_at = datetime.utcnow()

            # Notification si rejet
            if status == 'rejected':
                create_notification(
                    defense_file_id=defense_file.id,
                    student_id=student_id,
                    title="Document rejeté",
                    message=f"Votre document '{submission.filename}' a été rejeté. Raison: {comment or 'Non conforme'}",
                    notification_type='document_rejected'
                )
            elif status == 'needs_revision':
                create_notification(
                    defense_file_id=defense_file.id,
                    student_id=student_id,
                    title="Document à réviser",
                    message=f"Votre document '{submission.filename}' nécessite une révision. Raison: {comment or 'À corriger'}",
                    notification_type='document_rejected'
                )

        # Si c'est une vérification de document physique (sans soumission numérique)
        else:
            required_document_id = data.get('required_document_id')
            if not required_document_id:
                return jsonify({"error": "required_document_id requis pour les documents physiques"}), 400

            # Mettre à jour la vérification existante ou en créer une nouvelle
            verification = DocumentVerification.query.filter_by(
                defense_file_id=defense_file.id,
                required_document_id=required_document_id,
                submission_id=None
            ).first()

            if not verification:
                verification = DocumentVerification(
                    defense_file_id=defense_file.id,
                    required_document_id=required_document_id,
                    document_type='physical'
                )
                db.session.add(verification)

            verification.status = status
            verification.comment = comment
            verification.verified_by = get_jwt_identity()
            verification.verified_at = datetime.utcnow()

        # Mettre à jour le statut global du dossier
        defense_file.status = get_defense_file_status(defense_file)

        # Si le dossier est entièrement validé, notifier l'étudiant
        if defense_file.status == 'validated':
            create_notification(
                defense_file_id=defense_file.id,
                student_id=student_id,
                title="Dossier validé",
                message="Votre dossier de soutenance est complet et validé. Vous êtes éligible pour la soutenance.",
                notification_type='file_validated'
            )

        db.session.commit()

        return jsonify({"message": "Document vérifié", "status": defense_file.status}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@defense_bp.get("/campaigns/<int:campaign_id>/students/<int:student_id>/download-zip", endpoint="download_student_folder_zip")
@jwt_required()
@roles_required("admin")
def download_student_folder_zip(campaign_id, student_id):
    """
    Télécharge tous les documents numériques d'un étudiant en un fichier ZIP.
    """
    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first_or_404()

    # Récupérer toutes les soumissions numériques
    submissions = DocumentSubmission.query.filter_by(defense_file_id=defense_file.id).all()

    if not submissions:
        return jsonify({"error": "Aucun document numérique à télécharger"}), 404

    import zipfile
    from io import BytesIO

    buffer = BytesIO()
    files_added = 0
    used_names = set()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for sub in submissions:
            if not sub.storage_path or not os.path.exists(sub.storage_path):
                continue
            doc_name = sub.required_document.name if sub.required_document else f"document_{sub.required_document_id}"
            # Nom unique dans le ZIP (évite les collisions entre soumissions)
            base_name = f"{doc_name}_{sub.filename}"
            zip_name = base_name
            counter = 1
            while zip_name in used_names:
                name_part, ext = os.path.splitext(base_name)
                zip_name = f"{name_part}_{counter}{ext}"
                counter += 1
            used_names.add(zip_name)
            zipf.write(sub.storage_path, zip_name)
            files_added += 1

    if files_added == 0:
        return jsonify({"error": "Les fichiers sont introuvables sur le serveur"}), 404

    buffer.seek(0)

    # Nom du fichier ZIP
    student = User.query.get(student_id)
    student_name = f"{student.prenom}_{student.name}" if student else f"student_{student_id}"
    zip_filename = f"Dossier_{student_name}_{datetime.now().strftime('%Y%m%d')}.zip"

    return send_file(
        buffer,
        mimetype='application/zip',
        as_attachment=True,
        download_name=zip_filename
    )


# ===============================
# ROUTES ÉTUDIANT
# ===============================

@defense_bp.get("/student/campaigns", endpoint="student_campaigns")
@jwt_required()
@roles_required("student")
def student_campaigns():
    """
    Lister les campagnes actives pour l'étudiant connecté
    """
    student_id = get_jwt_identity()
    student = User.query.get_or_404(student_id)
    student_info = Student.query.filter_by(user_id=student_id).first()

    if not student_info:
        return jsonify({"error": "Profil étudiant non trouvé"}), 404

    # Filtrer les campagnes actives qui correspondent à la filière et au semestre de l'étudiant
    campaigns = DefenseCampaign.query.filter_by(is_active=True).all()

    matching_campaigns = []
    for campaign in campaigns:
        # L'étudiant doit être ciblé par la filière/niveau de la campagne
        if not _student_matches_campaign(student_info, campaign):
            continue

        # Campagnes actives affichées dès leur date de début.
        # Après la date limite, la campagne reste visible avec is_expired=True
        # pour informer l'étudiant que le dépôt est clos (au lieu de la masquer).
        today = datetime.utcnow().date()
        if campaign.start_date > today:
            continue

        # Récupérer le dossier de l'étudiant pour cette campagne
        defense_file = StudentDefenseFile.query.filter_by(
            campaign_id=campaign.id,
            student_id=student_id
        ).first()

        required_documents_status = []
        for doc in campaign.required_documents:
            doc_info = {
                "id": doc.id,
                "name": doc.name,
                "description": doc.description,
                "document_type": doc.document_type,
                "is_required": doc.is_required,
                "submission": None,
                "verification_status": None,
                "verification_comment": None
            }
            if defense_file:
                submission = DocumentSubmission.query.filter_by(
                    defense_file_id=defense_file.id,
                    required_document_id=doc.id
                ).first()
                if submission:
                    verification = DocumentVerification.query.filter_by(submission_id=submission.id).first()
                    doc_info["submission"] = {
                        "id": submission.id,
                        "filename": submission.filename,
                        "uploaded_at": submission.uploaded_at.isoformat() if submission.uploaded_at else None,
                        "naming_valid": submission.naming_valid,
                        "batch_id": submission.batch_id
                    }
                    doc_info["verification_status"] = verification.status if verification else "pending"
                    doc_info["verification_comment"] = verification.comment if verification else None
                else:
                    # Document physique : statut de la vérification administrative
                    physical_verification = DocumentVerification.query.filter_by(
                        defense_file_id=defense_file.id,
                        required_document_id=doc.id,
                        submission_id=None
                    ).first()
                    if physical_verification:
                        doc_info["verification_status"] = physical_verification.status
                        doc_info["verification_comment"] = physical_verification.comment
            required_documents_status.append(doc_info)

        matching_campaigns.append({
            "id": campaign.id,
            "title": campaign.title,
            "description": campaign.description,
            "start_date": campaign.start_date.isoformat(),
            "end_date": campaign.end_date.isoformat(),
            "required_documents": required_documents_status,
            "defense_file_status": defense_file.status if defense_file else None,
            "defense_file_id": defense_file.id if defense_file else None,
            "is_expired": today > campaign.end_date
        })

    return jsonify(matching_campaigns), 200


def _store_submission_file(defense_file, campaign_id, student_id, student, required_document_id, file_obj, original_filename, mime_type, check_naming=True, batch_id=None):
    """
    Enregistre un fichier comme soumission pour un document requis.
    Supprime les anciennes versions non validées, calcule le SHA-256 et valide le nommage PDF.
    Retourne (submission, naming_valid, naming_error) ou lève ValueError.
    """
    # Vérifier les soumissions existantes pour ce document requis
    existing_submissions = DocumentSubmission.query.filter_by(
        defense_file_id=defense_file.id,
        required_document_id=required_document_id
    ).all()

    for existing in existing_submissions:
        verification = existing.verification
        if verification and verification.status == 'approved':
            raise ValueError("Ce document a déjà été validé par l'administration. Contactez l'administration pour le modifier.")

    # Supprimer les anciennes versions (fichier + enregistrement)
    for existing in existing_submissions:
        try:
            if existing.storage_path and os.path.exists(existing.storage_path):
                os.remove(existing.storage_path)
        except OSError:
            pass
        db.session.delete(existing)
    db.session.flush()

    filename = secure_filename(original_filename)

    # Créer le dossier de stockage
    upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'defense_files', str(campaign_id), str(student_id))
    os.makedirs(upload_folder, exist_ok=True)

    # Sauvegarder le fichier
    file_path = os.path.join(upload_folder, filename)
    file_obj.save(file_path)

    # Empreinte SHA-256 du fichier stocké (intégrité)
    with open(file_path, 'rb') as f:
        file_hash = SecureStorageVault.compute_sha256(f)

    # Valider le nommage si c'est un PDF (uniquement pour le document "rapport" principal)
    naming_valid = None
    naming_error = None
    req_doc = RequiredDocument.query.get(required_document_id)
    is_rapport_doc = req_doc and 'rapport' in (req_doc.name or '').lower()
    if check_naming and filename.lower().endswith('.pdf') and is_rapport_doc:
        naming_valid, naming_error = validate_pdf_naming(filename, student)

    submission = DocumentSubmission(
        defense_file_id=defense_file.id,
        required_document_id=required_document_id,
        filename=filename,
        storage_path=file_path,
        file_size=os.path.getsize(file_path),
        mime_type=mime_type,
        sha256_hash=file_hash,
        naming_valid=naming_valid,
        naming_error=naming_error,
        batch_id=batch_id
    )
    db.session.add(submission)
    return submission, naming_valid, naming_error


@defense_bp.post("/student/campaigns/<int:campaign_id>/submit", endpoint="submit_document")
@jwt_required()
@roles_required("student")
@limiter.limit("10 per minute")
def submit_document(campaign_id):
    """
    Déposer un document numérique pour une campagne
    """
    student_id = get_jwt_identity()
    student = User.query.get_or_404(student_id)

    # Vérifier que la campagne existe et est active
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    if not campaign.is_active:
        return jsonify({"error": "Cette campagne n'est plus active"}), 400

    # Vérifier que l'étudiant est bien ciblé par la campagne
    student_info = Student.query.filter_by(user_id=student_id).first()
    if not student_info or not _student_matches_campaign(student_info, campaign):
        return jsonify({"error": "Cette campagne ne concerne pas votre filière/niveau"}), 403

    # Vérifier la date limite de dépôt
    from datetime import datetime
    if campaign.end_date and datetime.now().date() > campaign.end_date:
        return jsonify({"error": "La date limite de dépôt est dépassée. Modification impossible."}), 400

    # Vérifier si l'étudiant a déjà un dossier
    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first()

    if not defense_file:
        defense_file = StudentDefenseFile(
            campaign_id=campaign_id,
            student_id=student_id,
            status='pending'
        )
        db.session.add(defense_file)
        db.session.flush()

    # Récupérer le fichier
    if 'file' not in request.files:
        return jsonify({"error": "Aucun fichier fourni"}), 400

    file = request.files['file']
    required_document_id = request.form.get('required_document_id')

    if not required_document_id:
        return jsonify({"error": "required_document_id requis"}), 400

    if file.filename == '':
        return jsonify({"error": "Nom de fichier vide"}), 400

    # Vérifier le type de fichier (PDF uniquement)
    allowed_extensions = {'pdf'}
    if not ('.' in file.filename and file.filename.rsplit('.', 1)[1].lower() in allowed_extensions):
        return jsonify({"error": "Type de fichier non autorisé. Seuls les fichiers PDF sont acceptés."}), 400

    # Le nom du fichier doit correspondre au document requis
    req_doc_check = RequiredDocument.query.get(int(required_document_id))
    if req_doc_check and not _filename_matches_required_doc(file.filename, req_doc_check, student):
        return jsonify({
            "error": f"Le nom du fichier « {file.filename} » ne correspond pas au document « {req_doc_check.name} ». "
                     "Le nom doit contenir le nom du document (ex : attestation_de_stage.pdf)."
        }), 400

    try:
        submission, naming_valid, naming_error = _store_submission_file(
            defense_file, campaign_id, student_id, student,
            int(required_document_id), file, file.filename, file.mimetype,
            check_naming=False
        )

        # Mettre à jour le statut du dossier
        defense_file.submitted_at = datetime.utcnow()
        defense_file.status = get_defense_file_status(defense_file)

        db.session.commit()

        return jsonify({
            "message": "Document déposé avec succès",
            "naming_valid": naming_valid,
            "naming_error": naming_error
        }), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@defense_bp.post("/student/campaigns/<int:campaign_id>/submit-zip", endpoint="submit_zip")
@jwt_required()
@roles_required("student")
@limiter.limit("5 per minute")
def submit_zip(campaign_id):
    """
    Déposer un fichier ZIP contenant tous les documents du dossier de soutenance
    """
    student_id = get_jwt_identity()
    student = User.query.get_or_404(student_id)

    # Vérifier que la campagne existe et est active
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    if not campaign.is_active:
        return jsonify({"error": "Cette campagne n'est plus active"}), 400

    # Vérifier que l'étudiant est bien ciblé par la campagne
    student_info = Student.query.filter_by(user_id=student_id).first()
    if not student_info or not _student_matches_campaign(student_info, campaign):
        return jsonify({"error": "Cette campagne ne concerne pas votre filière/niveau"}), 403

    # Vérifier la date limite de dépôt
    from datetime import datetime
    if campaign.end_date and datetime.now().date() > campaign.end_date:
        return jsonify({"error": "La date limite de dépôt est dépassée. Modification impossible."}), 400

    # Vérifier si l'étudiant a déjà un dossier
    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first()

    if not defense_file:
        defense_file = StudentDefenseFile(
            campaign_id=campaign_id,
            student_id=student_id,
            status='pending'
        )
        db.session.add(defense_file)
        db.session.flush()

    # Récupérer le fichier ZIP
    if 'file' not in request.files:
        return jsonify({"error": "Aucun fichier ZIP fourni"}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({"error": "Nom de fichier vide"}), 400

    # Vérifier que c'est bien un ZIP
    if not file.filename.lower().endswith('.zip'):
        return jsonify({"error": "Le fichier doit être au format ZIP"}), 400

    # Le nom du ZIP lui-même doit respecter : Nom_Prénom_Filière_Semestre.zip
    zip_naming_valid, zip_naming_error = validate_pdf_naming(file.filename, student)
    if not zip_naming_valid:
        return jsonify({
            "error": f"Le fichier ZIP doit être nommé selon le format Nom_Prénom_Filière_Semestre.zip — {zip_naming_error}"
        }), 400

    try:
        import zipfile
        import tempfile
        import shutil
        from io import BytesIO
        from werkzeug.datastructures import FileStorage

        # Sauvegarder le ZIP temporairement
        with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        allowed_extensions = {'pdf'}
        required_docs = RequiredDocument.query.filter_by(campaign_id=campaign_id).all()

        doc_keywords = {doc.id: _significant_words(doc.name) for doc in required_docs}

        def _match_required_doc(filename):
            """Retourne le RequiredDocument correspondant au nom de fichier, ou None.
            Le nom du fichier doit contenir TOUS les mots significatifs du document."""
            fname_words = _significant_words(os.path.splitext(filename)[0])
            if not fname_words:
                return None
            best_doc, best_coverage = None, -1
            for doc in required_docs:
                doc_words = doc_keywords[doc.id]
                if not doc_words:
                    continue
                if doc_words <= fname_words:
                    coverage = len(doc_words)
                    if coverage > best_coverage:
                        best_doc, best_coverage = doc, coverage
            return best_doc

        # Identifiant du lot : tous les fichiers de ce ZIP partagent le même batch_id
        batch_id = f"zip-{uuid.uuid4().hex[:12]}"

        files_found = []
        files_unmatched = []
        submissions_created = []
        naming_warnings = []

        with zipfile.ZipFile(tmp_path, 'r') as zip_ref:
            for info in zip_ref.infolist():
                if info.is_dir():
                    continue
                inner_name = os.path.basename(info.filename)
                ext = inner_name.rsplit('.', 1)[-1].lower() if '.' in inner_name else ''
                if ext not in allowed_extensions:
                    files_unmatched.append(f"{inner_name} (type non autorisé)")
                    continue

                files_found.append(inner_name)
                req_doc = _match_required_doc(inner_name)

                # Fallback : c'est probablement le rapport principal si
                # - le nom contient "rapport", ou
                # - le nom/prénom de l'étudiant y figure (format Nom_Prénom_Filière_Semestre)
                # NB : un simple "_" dans le nom ne suffit PAS (évite de capter
                # convention_originale.pdf, fiche_stage.pdf, etc.)
                if req_doc is None:
                    fname_norm = _norm(os.path.splitext(inner_name)[0])
                    rapport_doc = next((d for d in required_docs if 'rapport' in _norm(d.name)), None)
                    if rapport_doc and (
                        'rapport' in fname_norm
                        or (_norm(student.name) and _norm(student.name) in fname_norm)
                        or (_norm(student.prenom) and _norm(student.prenom) in fname_norm)
                    ):
                        req_doc = rapport_doc

                if req_doc is None:
                    files_unmatched.append(inner_name)
                    continue

                # Extraire le fichier en mémoire
                file_bytes = zip_ref.read(info)
                mime = 'application/pdf' if ext == 'pdf' else 'application/octet-stream'
                file_obj = FileStorage(stream=BytesIO(file_bytes), filename=inner_name, content_type=mime)

                try:
                    submission, naming_valid, naming_error = _store_submission_file(
                        defense_file, campaign_id, student_id, student,
                        req_doc.id, file_obj, inner_name, mime, check_naming=False,
                        batch_id=batch_id
                    )
                    submissions_created.append({
                        "file": inner_name,
                        "document": req_doc.name,
                        "naming_valid": naming_valid,
                        "naming_error": naming_error
                    })
                    if naming_valid is False:
                        naming_warnings.append(f"{inner_name}: {naming_error}")
                except ValueError as ve:
                    files_unmatched.append(f"{inner_name} ({ve})")

        # Supprimer le fichier temporaire
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

        # Documents requis encore sans soumission
        submitted_req_ids = {
            s.required_document_id for s in
            DocumentSubmission.query.filter_by(defense_file_id=defense_file.id).all()
        }
        files_missing = [doc.name for doc in required_docs if doc.id not in submitted_req_ids]

        # Mettre à jour le statut du dossier
        defense_file.submitted_at = datetime.utcnow()
        defense_file.status = get_defense_file_status(defense_file)
        db.session.commit()

        return jsonify({
            "message": "ZIP déposé avec succès",
            "files_found": files_found,
            "files_unmatched": files_unmatched,
            "submissions": submissions_created,
            "files_missing": files_missing,
            "naming_warnings": naming_warnings,
            "total_files": len(files_found),
            "matched_count": len(submissions_created),
            "missing_count": len(files_missing)
        }), 201

    except zipfile.BadZipFile:
        return jsonify({"error": "Le fichier ZIP est corrompu ou invalide"}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@defense_bp.delete("/student/campaigns/<int:campaign_id>/documents/<int:submission_id>", endpoint="delete_submission")
@jwt_required()
@roles_required("student")
def delete_submission(campaign_id, submission_id):
    """
    Supprimer un document déposé par l'étudiant (tant qu'il n'est pas validé).
    """
    student_id = get_jwt_identity()

    # Vérifier la date limite de dépôt
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    from datetime import datetime
    if campaign.end_date and datetime.now().date() > campaign.end_date:
        return jsonify({"error": "La date limite de dépôt est dépassée. Suppression impossible."}), 400

    # Vérifier que l'étudiant est bien ciblé par la campagne
    student_info = Student.query.filter_by(user_id=student_id).first()
    if not student_info or not _student_matches_campaign(student_info, campaign):
        return jsonify({"error": "Cette campagne ne concerne pas votre filière/niveau"}), 403

    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first_or_404()

    submission = DocumentSubmission.query.filter_by(
        id=submission_id,
        defense_file_id=defense_file.id
    ).first_or_404()

    verification = submission.verification
    if verification and verification.status == 'approved':
        return jsonify({
            "error": "Ce document a déjà été validé par l'administration. Contactez l'administration pour le modifier."
        }), 400

    try:
        if submission.storage_path and os.path.exists(submission.storage_path):
            os.remove(submission.storage_path)
    except OSError:
        pass

    db.session.delete(submission)
    defense_file.status = get_defense_file_status(defense_file)
    db.session.commit()

    return jsonify({"message": "Document supprimé avec succès"}), 200


@defense_bp.delete("/student/campaigns/<int:campaign_id>/zip/<string:batch_id>", endpoint="delete_zip_batch")
@jwt_required()
@roles_required("student")
def delete_zip_batch(campaign_id, batch_id):
    """
    Supprimer tout un lot de fichiers déposés via un même ZIP
    (permet de remplacer le ZIP par un autre sans supprimer fichier par fichier).
    """
    student_id = get_jwt_identity()

    # Vérifier la date limite de dépôt
    campaign = DefenseCampaign.query.get_or_404(campaign_id)
    if campaign.end_date and datetime.now().date() > campaign.end_date:
        return jsonify({"error": "La date limite de dépôt est dépassée. Suppression impossible."}), 400

    # Vérifier que l'étudiant est bien ciblé par la campagne
    student_info = Student.query.filter_by(user_id=student_id).first()
    if not student_info or not _student_matches_campaign(student_info, campaign):
        return jsonify({"error": "Cette campagne ne concerne pas votre filière/niveau"}), 403

    defense_file = StudentDefenseFile.query.filter_by(
        campaign_id=campaign_id,
        student_id=student_id
    ).first_or_404()

    submissions = DocumentSubmission.query.filter_by(
        defense_file_id=defense_file.id,
        batch_id=batch_id
    ).all()

    if not submissions:
        return jsonify({"error": "Aucun fichier trouvé pour ce lot"}), 404

    # Refuser si au moins un fichier du lot est validé
    for sub in submissions:
        verification = sub.verification
        if verification and verification.status == 'approved':
            return jsonify({
                "error": "Un document de ce lot a déjà été validé par l'administration. Contactez l'administration pour le modifier."
            }), 400

    try:
        for sub in submissions:
            if sub.storage_path and os.path.exists(sub.storage_path):
                os.remove(sub.storage_path)
            db.session.delete(sub)

        defense_file.status = get_defense_file_status(defense_file)
        db.session.commit()
    except OSError:
        db.session.rollback()
        return jsonify({"error": "Erreur lors de la suppression des fichiers"}), 500

    return jsonify({
        "message": f"Lot ZIP supprimé ({len(submissions)} fichier(s)). Vous pouvez déposer un nouveau ZIP.",
        "deleted_count": len(submissions)
    }), 200


@defense_bp.get("/campaigns/<int:campaign_id>/documents/<int:submission_id>/download", endpoint="download_submission")
@jwt_required()
@roles_required("admin", "jury", "chef de filiere", "chef")
def download_submission(campaign_id, submission_id):
    """
    Télécharger un document déposé (admin/jury/teacher) pour vérification ou évaluation.
    Pour le jury, seuls les rapports de stage sont accessibles.
    """
    submission = DocumentSubmission.query.join(
        StudentDefenseFile, DocumentSubmission.defense_file_id == StudentDefenseFile.id
    ).filter(
        DocumentSubmission.id == submission_id,
        StudentDefenseFile.campaign_id == campaign_id
    ).first_or_404()

    # Vérifier le rôle de l'utilisateur
    from flask_jwt_extended import get_jwt_identity
    user_id = get_jwt_identity()
    user = User.query.get(user_id)

    # Si c'est un jury/chef de filière : accès UNIQUEMENT au rapport de stage.
    # Les 4 documents du dossier restent gérés par l'administration.
    if user.role in ['jury', 'chef de filiere', 'chef']:
        required_doc = submission.required_document
        doc_name = required_doc.name.lower() if required_doc else ''
        if 'rapport' not in doc_name:
            return jsonify({"error": "Accès refusé: Le jury ne peut accéder qu'au rapport de stage"}), 403

    file_path = submission.storage_path
    if not os.path.isabs(file_path):
        file_path = os.path.join(os.getcwd(), file_path)
    if not os.path.exists(file_path):
        file_path = os.path.join(current_app.config.get("UPLOAD_FOLDER", ""), submission.storage_path)
    if not os.path.exists(file_path):
        return jsonify({"error": "Fichier introuvable sur le serveur"}), 404

    return send_file(file_path, as_attachment=True, download_name=submission.filename)


@defense_bp.get("/campaigns/<int:campaign_id>/documents/<int:submission_id>/view", endpoint="view_submission")
@jwt_required()
@roles_required("admin", "jury", "chef de filiere", "chef")
def view_submission(campaign_id, submission_id):
    """
    Consulter un document en ligne (PDF affiché dans le navigateur).
    Mêmes restrictions que le téléchargement : le jury n'accède qu'au rapport de stage.
    """
    submission = DocumentSubmission.query.join(
        StudentDefenseFile, DocumentSubmission.defense_file_id == StudentDefenseFile.id
    ).filter(
        DocumentSubmission.id == submission_id,
        StudentDefenseFile.campaign_id == campaign_id
    ).first_or_404()

    from flask_jwt_extended import get_jwt_identity
    user_id = get_jwt_identity()
    user = User.query.get(user_id)

    if user.role in ['jury', 'chef de filiere', 'chef']:
        required_doc = submission.required_document
        doc_name = required_doc.name.lower() if required_doc else ''
        if 'rapport' not in doc_name:
            return jsonify({"error": "Accès refusé: Le jury ne peut accéder qu'au rapport de stage"}), 403

    file_path = submission.storage_path
    if not os.path.isabs(file_path):
        file_path = os.path.join(os.getcwd(), file_path)
    if not os.path.exists(file_path):
        file_path = os.path.join(current_app.config.get("UPLOAD_FOLDER", ""), submission.storage_path)
    if not os.path.exists(file_path):
        return jsonify({"error": "Fichier introuvable sur le serveur"}), 404

    return send_file(file_path, as_attachment=False, download_name=submission.filename, mimetype='application/pdf')


@defense_bp.get("/student/defense-files/<int:submission_id>/download", endpoint="student_download_submission")
@jwt_required()
@roles_required("student")
def student_download_submission(submission_id):
    """
    Télécharger un document déposé par l'étudiant lui-même
    """
    student_id = get_jwt_identity()

    submission = DocumentSubmission.query.join(
        StudentDefenseFile, DocumentSubmission.defense_file_id == StudentDefenseFile.id
    ).filter(
        DocumentSubmission.id == submission_id,
        StudentDefenseFile.student_id == student_id
    ).first_or_404()

    file_path = submission.storage_path
    if not os.path.isabs(file_path):
        file_path = os.path.join(os.getcwd(), file_path)
    if not os.path.exists(file_path):
        file_path = os.path.join(current_app.config.get("UPLOAD_FOLDER", ""), submission.storage_path)
    if not os.path.exists(file_path):
        return jsonify({"error": "Fichier introuvable sur le serveur"}), 404

    return send_file(file_path, as_attachment=False, download_name=submission.filename, mimetype='application/pdf')


@defense_bp.get("/student/defense-files", endpoint="student_defense_files")
@jwt_required()
@roles_required("student")
def student_defense_files():
    """
    Récupérer tous les fichiers de défense de l'étudiant avec informations de campagne
    """
    student_id = get_jwt_identity()

    defense_files = StudentDefenseFile.query.filter_by(
        student_id=student_id
    ).all()

    result = []
    for df in defense_files:
        campaign = DefenseCampaign.query.get(df.campaign_id)
        if not campaign:
            continue

        submissions = DocumentSubmission.query.filter_by(
            defense_file_id=df.id
        ).all()

        for sub in submissions:
            is_expired = False
            if campaign.end_date:
                from datetime import datetime
                is_expired = datetime.now().date() > campaign.end_date

            result.append({
                "id": sub.id,
                "required_document_id": sub.required_document_id,
                "document_type": sub.required_document.document_type if sub.required_document else "unknown",
                "file_name": sub.filename,
                "file_path": sub.storage_path,
                "file_size": sub.file_size,
                "sha256_hash": sub.sha256_hash,
                "batch_id": sub.batch_id,
                "status": sub.verification.status if sub.verification else "pending",
                "created_at": sub.uploaded_at.isoformat() if sub.uploaded_at else None,
                "campaign_id": campaign.id,
                "campaign_title": campaign.title,
                "deadline": campaign.end_date.isoformat() if campaign.end_date else None,
                "is_expired": is_expired
            })

    return jsonify({"files": result}), 200


@defense_bp.get("/student/notifications", endpoint="student_notifications")
@jwt_required()
@roles_required("student")
def student_notifications():
    """
    Récupérer les notifications de l'étudiant
    """
    student_id = get_jwt_identity()

    notifications = DefenseNotification.query.filter_by(
        student_id=student_id
    ).order_by(DefenseNotification.created_at.desc()).limit(50).all()

    return jsonify([{
        "id": n.id,
        "title": n.title,
        "message": n.message,
        "notification_type": n.notification_type,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat()
    } for n in notifications]), 200


@defense_bp.put("/student/notifications/<int:notification_id>/read", endpoint="mark_notification_read")
@jwt_required()
@roles_required("student")
def mark_notification_read(notification_id):
    """
    Marquer une notification comme lue
    """
    student_id = get_jwt_identity()

    notification = DefenseNotification.query.filter_by(
        id=notification_id,
        student_id=student_id
    ).first_or_404()

    notification.is_read = True
    notification.read_at = datetime.utcnow()

    db.session.commit()

    return jsonify({"message": "Notification marquée comme lue"}), 200


# ===============================
# ROUTES JURY
# ===============================

@defense_bp.get("/jury/campaigns", endpoint="jury_campaigns")
@jwt_required()
@roles_required("jury", "chef de filiere", "chef", "teacher")
def jury_campaigns():
    """
    Lister les campagnes actives qui ont au moins un dossier validé avec rapport.
    """
    from app.models import StudentDefenseFile, RequiredDocument, DocumentSubmission

    # Récupérer les IDs des campagnes qui ont au moins un dossier validé
    # avec un document "rapport" soumis
    campaign_ids_with_reports = set()
    for df in StudentDefenseFile.query.filter_by(status='validated').all():
        for sub in df.document_submissions:
            req_doc = sub.required_document
            if req_doc and 'rapport' in req_doc.name.lower():
                campaign_ids_with_reports.add(df.campaign_id)
                break

    if not campaign_ids_with_reports:
        return jsonify([]), 200

    campaigns = (
        DefenseCampaign.query
        .filter(
            DefenseCampaign.is_active == True,
            DefenseCampaign.id.in_(list(campaign_ids_with_reports))
        )
        .order_by(DefenseCampaign.start_date.desc())
        .all()
    )
    return jsonify([{
        "id": c.id,
        "title": c.title,
        "description": c.description,
        "start_date": c.start_date.isoformat(),
        "end_date": c.end_date.isoformat(),
        "is_active": c.is_active,
    } for c in campaigns]), 200


@defense_bp.get("/jury/campaigns/<int:campaign_id>/approved-reports", endpoint="jury_approved_reports")
@jwt_required()
@roles_required("jury")
def jury_approved_reports(campaign_id):
    """
    Accéder aux rapports validés pour une campagne (pour le jury)
    """
    # Récupérer les dossiers entièrement validés (statut recalculé pour éviter les données obsolètes)
    defense_files = [
        df for df in StudentDefenseFile.query.filter_by(campaign_id=campaign_id).all()
        if get_defense_file_status(df) == 'validated'
    ]

    reports = []
    for df in defense_files:
        # Le jury ne voit QUE le rapport de stage — les autres documents
        # (attestation, fiche, convocation) restent réservés à l'administration
        for submission in df.document_submissions:
            required_doc = submission.required_document
            if required_doc and 'rapport' in required_doc.name.lower():
                student = User.query.get(df.student_id)
                student_info = Student.query.filter_by(user_id=df.student_id).first()
                reports.append({
                    "student_id": df.student_id,
                    "student_name": f"{student.prenom} {student.name}" if student else None,
                    "filiere": student_info.filiere if student_info else None,
                    "filename": submission.filename,
                    "submission_id": submission.id,
                    "campaign_id": campaign_id,
                    "storage_path": submission.storage_path,
                    "uploaded_at": submission.uploaded_at.isoformat()
                })
                break

    return jsonify(reports), 200
