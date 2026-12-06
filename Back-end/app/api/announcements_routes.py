"""
Gestion des annonces officielles publiées par l'administration.
Les annonces peuvent cibler tous les utilisateurs ou des rôles spécifiques (student, jury, teacher).
Possibilité d'attacher un fichier PDF (ex: planning hebdomadaire des soutenances).
"""
from flask import Blueprint, jsonify, request, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt, decode_token
from werkzeug.utils import secure_filename
import os
import unicodedata
from datetime import datetime
from types import SimpleNamespace

from ..models import db, Announcement, User, Student, DefenseNotification, AnnouncementRead
from ..utils.security import roles_required
from ..services.email_service import send_announcement_email_to_users
from ..tasks import submit_task

announcements_bp = Blueprint('announcements_bp', __name__, url_prefix='/api/announcements')

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '..', 'uploads', 'announcements')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def _norm(value):
    """Normalise une chaîne pour comparaison : minuscules, sans accents."""
    if not value:
        return ''
    return unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode('ascii').lower().strip()


@announcements_bp.route('/', methods=['GET'])
def list_announcements():
    """Liste les annonces actives filtrées par rôle (ou toutes si admin)."""
    target = request.args.get('target', 'all')
    claims = request.args.get('include_inactive') == 'true'
    user_filiere = request.args.get('filiere')  # Nouveau : filtrer par filière de l'utilisateur
    user_niveau = request.args.get('niveau')    # Nouveau : filtrer par niveau de l'utilisateur

    query = Announcement.query
    if not claims and target != 'all':
        # Gérer les rôles équivalents (teacher et chef de filiere)
        if target in ['teacher', 'chef de filiere', 'jury']:
            query = query.filter(
                (Announcement.target_role.in_(['teacher', 'chef de filiere', 'jury'])) |
                (Announcement.target_role == 'all')
            )
        else:
            query = query.filter((Announcement.target_role == target) | (Announcement.target_role == 'all'))
    if not claims:
        query = query.filter_by(is_active=True)

    # Filtrer par filière/niveau si spécifié (pour les étudiants)
    # Comparaison normalisée (insensible aux accents et à la casse)
    items = query.order_by(Announcement.published_at.desc()).all()
    uf = _norm(user_filiere)
    un = _norm(user_niveau)
    if uf or un:
        items = [
            a for a in items
            if (not uf or not a.target_filiere or _norm(a.target_filiere) == uf)
            and (not un or not a.target_niveau or _norm(a.target_niveau) == un)
        ]
    # Récupérer l'ID utilisateur depuis le JWT si authentifié
    # (decode manuel : endpoint public, pas de @jwt_required)
    user_id = None
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        try:
            claims = decode_token(auth_header[7:])
            user_id = claims.get('sub')
        except Exception:
            user_id = None

    # Vérifier les lectures pour chaque annonce
    result = []
    for a in items:
        # Si target_student_id est défini, ne montrer qu'à cet étudiant
        if a.target_student_id and user_id and int(user_id) != a.target_student_id:
            continue
        # Si target_user_id est défini, ne montrer qu'à cet utilisateur
        if a.target_user_id and user_id and int(user_id) != a.target_user_id:
            continue
        is_read = False
        is_dismissed = False
        if user_id:
            read_record = AnnouncementRead.query.filter_by(
                announcement_id=a.id,
                user_id=int(user_id)
            ).first()
            is_read = read_record is not None
            is_dismissed = read_record.dismissed if read_record else False

        # Ne pas montrer les annonces masquées par l'utilisateur
        if is_dismissed:
            continue

        result.append({
            'id': a.id,
            'title': a.title,
            'content': a.content,
            'attachment': a.attachment_path,
            'target_role': a.target_role,
            'target_filiere': a.target_filiere,
            'target_niveau': a.target_niveau,
            'target_user_id': a.target_user_id,
            'target_student_id': a.target_student_id,
            'is_active': a.is_active,
            'published_at': a.published_at.isoformat() if a.published_at else None,
            'published_by': a.publisher.name if a.publisher else None,
            'is_read': is_read,
            'is_dismissed': is_dismissed,
            'source': a.source or 'admin',
            'system_type': a.system_type
        })

    return jsonify(result), 200


@announcements_bp.route('/', methods=['POST'])
@jwt_required()
@roles_required('admin')
def create_announcement():
    """Crée une nouvelle annonce (admin uniquement) avec notifications automatiques."""
    data = request.form
    file = request.files.get('attachment')

    title = data.get('title')
    content = data.get('content')
    target_role = data.get('target_role', 'all')
    target_filiere = data.get('target_filiere')  # Nouveau : filtrer par filière
    target_niveau = data.get('target_niveau')    # Nouveau : filtrer par niveau

    target_user_id = data.get('target_user_id')  # Cibler un utilisateur spécifique (jury, prof)
    
    if not title or not content:
        return jsonify({'error': 'title et content sont requis'}), 400
    if len(content.strip()) < 20:
        return jsonify({'error': 'Le contenu doit être clair et détaillé (minimum 20 caractères). Évitez les messages vagues.'}), 400

    attachment_path = None
    if file and file.filename:
        filename = secure_filename(f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        file.save(os.path.join(UPLOAD_FOLDER, filename))
        attachment_path = f"uploads/announcements/{filename}"

    ann = Announcement(
        title=title,
        content=content,
        attachment_path=attachment_path,
        target_role=target_role,
        target_filiere=target_filiere if target_filiere and target_filiere != 'all' else None,
        target_niveau=target_niveau if target_niveau and target_niveau != 'all' else None,
        target_user_id=int(target_user_id) if target_user_id and target_user_id != 'all' else None,
        published_by=get_jwt_identity()
    )
    db.session.add(ann)
    db.session.flush()

    # Créer des notifications automatiques pour les utilisateurs ciblés
    notification_target_roles = []
    if target_role == 'all':
        notification_target_roles = ['student', 'teacher', 'chef de filiere', 'jury']
    elif target_role in ['teacher', 'chef de filiere']:
        # Gérer les rôles équivalents
        notification_target_roles = ['teacher', 'chef de filiere']
    else:
        notification_target_roles = [target_role]

    all_target_users = []
    for role in notification_target_roles:
        # Si c'est des étudiants et qu'il y a un filtrage par filière/niveau
        if role == 'student' and (target_filiere or target_niveau):
            # Requête avec JOIN sur Student puis filtrage normalisé
            # (insensible aux accents : "1ère année" == "1ere annee")
            rows = (
                db.session.query(User, Student)
                .join(Student, User.id == Student.user_id)
                .filter(User.role == 'student')
                .all()
            )
            tf = _norm(target_filiere) if target_filiere and target_filiere != 'all' else None
            tn = _norm(target_niveau) if target_niveau and target_niveau != 'all' else None
            users = [
                u for u, s in rows
                if (tf is None or _norm(s.filiere) == tf)
                and (tn is None or _norm(s.niveau) == tn)
            ]
        else:
            users = User.query.filter_by(role=role).all()
        
        all_target_users.extend(users)
        for user in users:
            notification = DefenseNotification(
                student_id=user.id,
                title=f"Nouvelle annonce: {title}",
                message=content[:150] + "..." if len(content) > 150 else content,
                notification_type='info'
            )
            db.session.add(notification)

    # Envoyer des emails aux utilisateurs ciblés — en tâche de fond
    # (N envois SMTP peuvent prendre plusieurs secondes : ne pas bloquer la requête)
    if all_target_users:
        app = current_app._get_current_object()
        ann_id, ann_title, ann_content = ann.id, ann.title, ann.content
        user_ids = [u.id for u in all_target_users]

        def _email_job():
            """Envoie les emails de notification d'une annonce en tâche de fond."""
            with app.app_context():
                ann_ns = SimpleNamespace(id=ann_id, title=ann_title, content=ann_content)
                users = User.query.filter(User.id.in_(user_ids)).all()
                results = send_announcement_email_to_users(users, ann_ns)
                current_app.logger.info(
                    f"Emails annonce #{ann_id}: {results['sent']}/{results['total']} envoyés"
                )
                return results

        submit_task(_email_job)

    db.session.commit()

    return jsonify({
        'success': True, 
        'id': ann.id,
        'target_users_count': len(all_target_users)
    }), 201


@announcements_bp.route('/<int:ann_id>', methods=['PUT'])
@jwt_required()
@roles_required('admin')
def update_announcement(ann_id):
    """Modifie une annonce (admin uniquement, sauf annonces système)."""
    ann = Announcement.query.get_or_404(ann_id)
    if ann.source == 'system':
        return jsonify({'error': 'Les annonces système ne peuvent pas être modifiées'}), 403
    """Modifie une annonce (admin uniquement)."""
    ann = Announcement.query.get_or_404(ann_id)
    data = request.form
    file = request.files.get('attachment')

    if data.get('title'):
        ann.title = data['title']
    if data.get('content'):
        ann.content = data['content']
    if data.get('target_role'):
        ann.target_role = data['target_role']
    if 'target_user_id' in data:
        tuid = (data.get('target_user_id') or '').strip()
        ann.target_user_id = int(tuid) if tuid and tuid != 'all' else None
    if 'is_active' in data:
        ann.is_active = data['is_active'].lower() == 'true'

    # La filière et le niveau ne concernent que les étudiants.
    # Une valeur vide ou « all » retire le filtre déjà enregistré.
    role = ann.target_role
    if role != 'student':
        ann.target_filiere = None
        ann.target_niveau = None
    else:
        if 'target_filiere' in data:
            filiere = (data.get('target_filiere') or '').strip()
            ann.target_filiere = filiere if filiere and filiere != 'all' else None
        if 'target_niveau' in data:
            niveau = (data.get('target_niveau') or '').strip()
            ann.target_niveau = niveau if niveau and niveau != 'all' else None

    if file and file.filename:
        filename = secure_filename(f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        file.save(os.path.join(UPLOAD_FOLDER, filename))
        ann.attachment_path = f"uploads/announcements/{filename}"

    db.session.commit()
    return jsonify({'success': True}), 200


@announcements_bp.route('/<int:ann_id>', methods=['DELETE'])
@jwt_required()
@roles_required('admin')
def delete_announcement(ann_id):
    """Supprime une annonce (admin uniquement)."""
    ann = Announcement.query.get_or_404(ann_id)
    db.session.delete(ann)
    db.session.commit()
    return jsonify({'success': True}), 200


@announcements_bp.route('/attachment/<int:ann_id>', methods=['GET'])
def download_attachment(ann_id):
    """Télécharge le fichier PDF attaché à une annonce."""
    ann = Announcement.query.get_or_404(ann_id)
    if not ann.attachment_path:
        return jsonify({'error': 'Aucun fichier attaché'}), 404

    file_path = os.path.join(os.path.dirname(__file__), '..', ann.attachment_path)
    if not os.path.exists(file_path):
        return jsonify({'error': 'Fichier introuvable'}), 404

    return send_file(file_path, as_attachment=True)


@announcements_bp.route('/unread-count', methods=['GET'])
@jwt_required()
def get_unread_count():
    """Retourne le nombre d'annonces non lues pour l'utilisateur connecté."""
    user_id = get_jwt_identity()
    user = User.query.get_or_404(user_id)

    # Récupérer les annonces ciblant le rôle de l'utilisateur
    query = Announcement.query.filter_by(is_active=True)
    if user.role != 'admin':
        # Gérer les rôles équivalents (teacher et chef de filiere)
        if user.role in ['teacher', 'chef de filiere']:
            query = query.filter(
                (Announcement.target_role.in_(['teacher', 'chef de filiere'])) |
                (Announcement.target_role == 'all')
            )
        else:
            query = query.filter((Announcement.target_role == user.role) | (Announcement.target_role == 'all'))

    announcements = query.all()

    # Compter les annonces non lues (filtrer par target_student_id/target_user_id si défini)
    unread_count = 0
    for ann in announcements:
        # Si target_student_id est défini, ne compter que pour cet étudiant
        if ann.target_student_id and int(user_id) != ann.target_student_id:
            continue
        # Si target_user_id est défini, ne compter que pour cet utilisateur
        if ann.target_user_id and int(user_id) != ann.target_user_id:
            continue
        read_record = AnnouncementRead.query.filter_by(
            announcement_id=ann.id,
            user_id=user_id
        ).first()
        # Compter seulement si pas de record (non lue) OU record existe mais pas dismissed et pas lue
        # En fait: AnnouncementRead est créé pour mark-read OU dismiss
        # Si record existe avec dismissed=True -> ne pas compter
        # Si record existe avec dismissed=False -> c'est lu -> ne pas compter
        # Si pas de record -> non lue -> compter
        if not read_record:
            unread_count += 1

    return jsonify({'unread_count': unread_count}), 200


def _same_event(t1, t2, window_seconds=10):
    """Vrai si deux timestamps appartiennent au même événement
    (annonce et alerte créées dans la même transaction)."""
    if not t1 or not t2:
        return False
    return abs((t1 - t2).total_seconds()) <= window_seconds


def _mark_matching_alerts_read(user_id, title, ref_time):
    """Marque comme lues les alertes internes (DefenseNotification) qui
    correspondent à la même annonce : même titre (avec ou sans préfixe
    'Nouvelle annonce:'), même date de création."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return
    # Les notifications sont créées avec le titre "Nouvelle annonce: {title}"
    # On cherche donc les deux variantes
    alerts = DefenseNotification.query.filter(
        DefenseNotification.student_id == uid,
        DefenseNotification.is_read == False,
        (DefenseNotification.title == title) |
        (DefenseNotification.title == f"Nouvelle annonce: {title}")
    ).all()
    now = datetime.utcnow()
    for n in alerts:
        if _same_event(n.created_at, ref_time):
            n.is_read = True
            n.read_at = now


def _mark_matching_announcements_read(user_id, title, ref_time):
    """Marque comme lues les annonces (admin/all) correspondant à la même
    alerte : même titre (avec ou sans préfixe 'Nouvelle annonce:'),
    même date de publication."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return
    # Le titre de la notification peut avoir le préfixe "Nouvelle annonce: "
    # On cherche l'annonce avec le titre sans préfixe
    clean_title = title
    if title.startswith("Nouvelle annonce: "):
        clean_title = title[len("Nouvelle annonce: "):]
    announcements = Announcement.query.filter(
        (Announcement.title == title) | (Announcement.title == clean_title),
        Announcement.is_active == True,
        Announcement.target_role.in_(['admin', 'all'])
    ).all()
    for a in announcements:
        if not _same_event(a.published_at, ref_time):
            continue
        already = AnnouncementRead.query.filter_by(
            announcement_id=a.id, user_id=uid
        ).first()
        if not already:
            db.session.add(AnnouncementRead(announcement_id=a.id, user_id=uid))


@announcements_bp.route('/<int:ann_id>/mark-read', methods=['POST'])
@jwt_required()
def mark_as_read(ann_id):
    """Marque une annonce comme lue par l'utilisateur connecté.
    Marque aussi comme lue l'alerte interne correspondante (même événement)."""
    user_id = get_jwt_identity()
    ann = Announcement.query.get_or_404(ann_id)

    # Vérifier si déjà lu
    existing_read = AnnouncementRead.query.filter_by(
        announcement_id=ann_id,
        user_id=user_id
    ).first()

    if not existing_read:
        # Marquer comme lu
        read = AnnouncementRead(
            announcement_id=ann_id,
            user_id=user_id
        )
        db.session.add(read)
    # Relation : l'alerte interne du même événement passe aussi en lue
    # (idempotent — exécuté même si l'annonce était déjà marquée)
    _mark_matching_alerts_read(user_id, ann.title, ann.published_at)
    db.session.commit()

    return jsonify({'success': True, 'message': 'Annonce marquée comme lue'}), 200


@announcements_bp.route('/<int:ann_id>/dismiss', methods=['POST'])
@jwt_required()
def dismiss_announcement(ann_id):
    """Masque une annonce pour l'utilisateur connecté (ne la supprime pas pour les autres)."""
    user_id = get_jwt_identity()
    ann = Announcement.query.get_or_404(ann_id)

    # Vérifier si déjà masquée
    existing = AnnouncementRead.query.filter_by(
        announcement_id=ann_id,
        user_id=user_id
    ).first()

    if existing:
        existing.dismissed = True
    else:
        read = AnnouncementRead(
            announcement_id=ann_id,
            user_id=user_id,
            dismissed=True
        )
        db.session.add(read)

    db.session.commit()
    return jsonify({'success': True, 'message': 'Annonce masquée'}), 200


@announcements_bp.route('/jury-members', methods=['GET'])
@jwt_required()
@roles_required('admin')
def get_jury_members():
    """Retourne la liste des membres jury pour le ciblage d'annonces."""
    users = User.query.filter_by(role='jury').all()
    return jsonify([{
        'id': u.id,
        'name': u.name or u.email,
        'email': u.email
    } for u in users]), 200
