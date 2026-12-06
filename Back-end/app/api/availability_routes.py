"""
Indisponibilités des jurys.

- Le jury déclare sa propre absence depuis son espace.
- L'administration consulte uniquement les statistiques et les listes.
- Si le jury est déjà affecté à une soutenance sur le créneau, le système
  le remplace par un autre enseignant disponible et publie une annonce
  à l'étudiant concerné et à l'administration.
"""
from datetime import datetime, timedelta, date as date_type

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity

from ..models import (
    db, TeacherUnavailability, User, Jury, Soutenance,
    Announcement, DefenseNotification, Rapport, Salle,
)
from ..utils.security import roles_required

availability_bp = Blueprint(
    'availability_bp',
    __name__,
    url_prefix='/api/availability'
)

JURY_POOL_ROLES = ('teacher', 'jury', 'chef de filiere', 'chef')
DECLARE_ROLES = ('teacher', 'jury', 'chef de filiere', 'chef')


def _current_user_id():
    """Extrait l'ID de l'utilisateur connecté."""
    identity = get_jwt_identity()
    try:
        return int(identity)
    except (TypeError, ValueError):
        return None


def _role():
    """Retourne le rôle de l'utilisateur connecté."""
    return (get_jwt() or {}).get('role')


def _full_name(user):
    """Retourne le nom complet (prénom + nom) d'un utilisateur."""
    if not user:
        return 'Inconnu'
    return f"{user.prenom} {user.name}".strip()


def _overlaps(day, start_a, end_a, start_b, end_b):
    """Vérifie si deux plages horaires d'indisponibilité se chevauchent."""
    a1 = datetime.combine(day, start_a)
    a2 = datetime.combine(day, end_a)
    b1 = datetime.combine(day, start_b)
    b2 = datetime.combine(day, end_b)
    return a1 < b2 and a2 > b1


def _serialize(u):
    """Sérialise une indisponibilité en dictionnaire JSON."""
    return {
        'id': u.id,
        'teacher_id': u.teacher_id,
        'teacher_name': _full_name(u.teacher) if u.teacher else None,
        'date': u.date.strftime('%Y-%m-%d'),
        'heure_debut': u.heure_debut.strftime('%H:%M'),
        'heure_fin': u.heure_fin.strftime('%H:%M'),
        'motif': u.motif,
    }


def _is_busy(user_id, day, start, end, ignore_soutenance_id=None):
    """Indique si un membre jury est déjà occupé sur une plage horaire."""
    for block in TeacherUnavailability.query.filter_by(teacher_id=user_id, date=day).all():
        if _overlaps(day, start, end, block.heure_debut, block.heure_fin):
            return True

    assignments = (
        Jury.query.join(Soutenance)
        .filter(
            Jury.teacher_id == user_id,
            Soutenance.date_soutenance == day,
            Soutenance.statut.in_(['planned', 'postponed']),
        )
        .all()
    )
    for assignment in assignments:
        if ignore_soutenance_id and assignment.soutenance_id == ignore_soutenance_id:
            continue
        sout = assignment.soutenance
        slot_end = (
            datetime.combine(day, sout.heure_debut) + timedelta(minutes=sout.duree_minutes or 15)
        ).time()
        if _overlaps(day, start, end, sout.heure_debut, slot_end):
            return True
    return False


_JURY_LABELS = {0: 'Encadrant pédagogique', 1: 'Rapporteur', 2: 'Examinateur'}


def _jury_desc(sout):
    """'Encadrant pédagogique : X, Rapporteur : Y, Examinateur : Z' depuis les jurés actuels."""
    parts = []
    for i, j in enumerate(sorted(sout.juries, key=lambda x: x.id)):
        name = _full_name(j.teacher) if j.teacher else 'Inconnu'
        parts.append(f"{_JURY_LABELS.get(i, 'Membre')} : {name}")
    return ', '.join(parts) if parts else 'non attribué'


def _notify(user, title, message):
    """Notification in-app + email pour un utilisateur."""
    if not user:
        return
    db.session.add(DefenseNotification(
        student_id=user.id,
        title=title,
        message=message,
        notification_type='info',
    ))
    try:
        from ..services.email_service import send_announcement_email
        from ..tasks import submit_task
        from flask import current_app
        user_id = user.id
        notice = type('Notice', (), {'id': 0, 'title': title, 'content': message})()
        app = current_app._get_current_object()

        def _email_job():
            """Notifie par email les membres concernés par un changement de jury."""
            with app.app_context():
                u = User.query.get(user_id)
                if u:
                    send_announcement_email(u, notice)

        submit_task(_email_job)
    except Exception:
        pass


def _announce(title, student_content, admin_content, publisher_id, student=None, system_type=None):
    """Crée deux annonces : une pour l'étudiant (si applicable) et une pour l'admin.
    student_content : message clair pour l'étudiant concerné
    admin_content : message détaillé pour l'administration (toujours créé)
    """
    filiere = student.filiere if student else None
    niveau = student.niveau if student else None
    student_id = student.id if student else None

    # Annonce pour l'étudiant concerné (seulement si student_content fourni)
    if student_content:
        db.session.add(Announcement(
            title=title,
            content=student_content,
            target_role='student',
            target_filiere=filiere,
            target_niveau=niveau,
            target_student_id=student_id,
            is_active=True,
            published_by=publisher_id,
            source='system',
            system_type=system_type,
        ))

    # Annonce pour l'admin avec détails complets
    db.session.add(Announcement(
        title=title,
        content=admin_content,
        target_role='admin',
        is_active=True,
        published_by=publisher_id,
        source='system',
        system_type=system_type,
    ))


def _publish_change(soutenance, old_user, new_user, publisher_id):
    """Remplacement de juré : messages détaillés étudiant / jury / admin.
    Chaque membre jury reçoit SON propre message selon son rôle."""
    student = soutenance.etudiant
    student_rec = soutenance.student
    student_name = _full_name(student) if student else 'l\'étudiant'
    old_name = _full_name(old_user)
    new_name = _full_name(new_user)
    when = soutenance.date_soutenance.strftime('%d/%m/%Y')
    hour = soutenance.heure_debut.strftime('%H:%M') if soutenance.heure_debut else ''
    jury_desc = _jury_desc(soutenance)

    student_msg = (
        f"Votre soutenance du {when} à {hour} est maintenue. "
        f"Le jury a changé : le Pr. {old_name} est remplacé par le Pr. {new_name}. "
        f"Nouveau jury : {jury_desc}."
    )
    admin_msg = (
        f"Soutenance de {student_name} du {when} à {hour} : "
        f"Pr. {old_name} ne peut pas assister, remplacé par Pr. {new_name}. "
        f"Jury complet : {jury_desc}."
    )

    title = 'Changement de jury de soutenance'
    _announce(title, student_msg, admin_msg, publisher_id, student_rec, system_type='jury_change')

    # Message pour le juré remplacé (old_user)
    if old_user:
        old_msg = (
            f"Vous avez été remplacé dans la soutenance de {student_name} du {when} à {hour}. "
            f"Le Pr. {new_name} prend votre place. "
            f"Nouveau jury : {jury_desc}."
        )
        db.session.add(Announcement(
            title='Vous avez été remplacé',
            content=old_msg,
            target_role='jury',
            target_user_id=old_user.id,
            is_active=True,
            published_by=publisher_id,
            source='system',
            system_type='jury_change',
        ))

    # Message pour le nouveau juré (new_user)
    if new_user:
        new_msg = (
            f"Vous avez été affecté à la soutenance de {student_name} du {when} à {hour}. "
            f"Vous remplacez le Pr. {old_name}. "
            f"Jury complet : {jury_desc}."
        )
        db.session.add(Announcement(
            title='Nouvelle affectation jury',
            content=new_msg,
            target_role='jury',
            target_user_id=new_user.id,
            is_active=True,
            published_by=publisher_id,
            source='system',
            system_type='jury_change',
        ))

    # Message pour les autres membres jury (ni old ni new)
    for j in soutenance.juries:
        if j.teacher and j.teacher.id not in (old_user.id if old_user else None, new_user.id if new_user else None):
            jury_member_name = _full_name(j.teacher)
            other_msg = (
                f"Bonjour {jury_member_name}, la soutenance de {student_name} du {when} à {hour} "
                f"a un nouveau membre de jury : le Pr. {new_name} remplace le Pr. {old_name}. "
                f"Jury complet : {jury_desc}."
            )
            db.session.add(Announcement(
                title='Changement de jury',
                content=other_msg,
                target_role='jury',
                target_user_id=j.teacher.id,
                is_active=True,
                published_by=publisher_id,
                source='system',
                system_type='jury_change',
            ))

    if student:
        _notify(student, title, student_msg)
    # Le professeur remplacé est informé de l'effet de son absence
    _notify(
        old_user,
        'Vous avez été remplacé',
        f"Votre absence a été prise en compte : vous ne faites plus partie du jury "
        f"de la soutenance de {student_name} du {when} à {hour}. "
        f"Nouveau jury : {jury_desc}.",
    )
    for j in soutenance.juries:
        if j.teacher and j.teacher.id != new_user.id and j.teacher.id != old_user.id:
            _notify(j.teacher, 'Mise à jour du jury', jury_msg)
    for admin in User.query.filter_by(role='admin').all():
        _notify(admin, title, admin_msg)


def _daily_load(user_id, day):
    """Calcule la charge journalière d'un jury (nombre de soutenances par jour)."""
    return (
        Jury.query.join(Soutenance)
        .filter(
            Jury.teacher_id == user_id,
            Soutenance.date_soutenance == day,
            Soutenance.statut.in_(['planned', 'postponed']),
        )
        .count()
    )


def _topic_score(user, topic_text):
    """Compatibilité spécialité <-> sujet PFE (mots communs significatifs)."""
    if not topic_text:
        return 0
    profile = f"{user.specialite or ''} {user.bio or ''}".lower()
    topic = topic_text.lower()
    words = {w.strip('.,;:!?()') for w in profile.split() if len(w) > 4}
    return sum(1 for w in words if w in topic)


def _best_replacement(sout, day, start, end, exclude_id):
    """Meilleur remplaçant : disponible sur le créneau, pas déjà dans le jury,
    pas l'encadrant, charge < 6/jour, compatibilité sujet maximale."""
    already = {j.teacher_id for j in sout.juries}
    topic = sout.rapport.titre if sout.rapport else ''

    best, best_key = None, (-1, 999)
    for cand in User.query.filter(User.role.in_(JURY_POOL_ROLES)).all():
        if cand.id == exclude_id or cand.id in already:
            continue
        if _is_busy(cand.id, day, start, end, sout.id):
            continue
        load = _daily_load(cand.id, day)
        if load >= 6:
            continue
        key = (_topic_score(cand, topic), -load)
        if key > best_key:
            best, best_key = cand, key
    return best


def _slot_free_for_all(sout, day, start, end):
    """Créneau libre pour : jury complet, étudiant et salle."""
    start_dt = datetime.combine(day, start)
    end_dt = datetime.combine(day, end)

    for j in sout.juries:
        if _is_busy(j.teacher_id, day, start, end, sout.id):
            return False

    def _overlaps_other(other):
        """Vérifie le chevauchement avec les indisponibilités existantes."""
        o_start = datetime.combine(day, other.heure_debut)
        o_end = o_start + timedelta(minutes=other.duree_minutes or 30)
        return start_dt < o_end and end_dt > o_start

    for other in Soutenance.query.filter(
        Soutenance.student_id == sout.student_id,
        Soutenance.id != sout.id,
        Soutenance.date_soutenance == day,
        Soutenance.statut.in_(['planned', 'postponed']),
    ).all():
        if _overlaps_other(other):
            return False

    if sout.salle_id:
        for other in Soutenance.query.filter(
            Soutenance.salle_id == sout.salle_id,
            Soutenance.id != sout.id,
            Soutenance.date_soutenance == day,
            Soutenance.statut.in_(['planned', 'postponed']),
        ).all():
            if _overlaps_other(other):
                return False
    return True


def _publish_postponed(sout, old_str, publisher_id):
    """Notifications quand une soutenance est reportée."""
    student = sout.etudiant
    student_name = _full_name(student) if student else 'l\'étudiant'
    new_str = f"{sout.date_soutenance.strftime('%d/%m/%Y')} à {sout.heure_debut.strftime('%H:%M')}"
    salle_name = sout.salle.name if sout.salle else ''
    jury_desc = _jury_desc(sout)

    student_msg = (
        f"Votre soutenance du {old_str} est reportée au {new_str}, "
        f"salle {salle_name or 'à définir'}. "
        f"Le jury et la salle sont mis à jour."
    )
    admin_msg = (
        f"Soutenance de {student_name} reportée du {old_str} au {new_str}, "
        f"salle {salle_name or 'à définir'}. Jury : {jury_desc}."
    )
    jury_msg = (
        f"La soutenance de {student_name} est reportée au {new_str}. "
        f"Nouveau jury : {jury_desc}."
    )

    title = 'Soutenance reportée'
    _announce(title, student_msg, admin_msg, publisher_id, sout.student, system_type='soutenance_postponed')

    # Annonces pour les membres jury concernés - message personnalisé par membre
    for j in sout.juries:
        if j.teacher:
            jury_name = _full_name(j.teacher)
            jury_member_msg = (
                f"Bonjour {jury_name}, la soutenance de {student_name} "
                f"est reportée au {new_str}, salle {salle_name or 'à définir'}. "
                f"Vous êtes toujours membre du jury. "
                f"Jury complet : {jury_desc}."
            )
            db.session.add(Announcement(
                title='Soutenance reportée',
                content=jury_member_msg,
                target_role='jury',
                target_user_id=j.teacher.id,
                is_active=True,
                published_by=publisher_id,
                source='system',
                system_type='soutenance_postponed',
            ))

    if student:
        _notify(student, title, student_msg)
    for j in sout.juries:
        if j.teacher:
            _notify(j.teacher, title, jury_msg)
    for admin in User.query.filter_by(role='admin').all():
        _notify(admin, title, admin_msg)


def _try_postpone(sout, unav, publisher_id):
    """Aucun remplaçant -> report au prochain créneau libre (jury, salle, étudiant).
    Retourne 'postponed' si déplacée, 'manual' si aucun créneau, sinon None."""
    from datetime import time as dtime
    duration = sout.duree_minutes or 30
    orig_day = sout.date_soutenance
    orig_start = sout.heure_debut

    for offset in range(0, 15):  # recherche sur 15 jours
        day = unav.date + timedelta(days=offset)
        for minutes in range(8 * 60 + 30, 18 * 60 + 1, 15):
            start = dtime(*divmod(minutes, 60))
            if day == orig_day and start == orig_start:
                continue  # jamais le créneau d'origine
            eh, em = divmod(minutes + duration, 60)
            end = dtime(eh, em)
            if minutes >= 12 * 60 and minutes + duration <= 14 * 60:
                continue  # pause déjeuner
            if _slot_free_for_all(sout, day, start, end):
                old_str = f"{sout.date_soutenance.strftime('%d/%m/%Y')} {sout.heure_debut.strftime('%H:%M')}"
                sout.date_soutenance = day
                sout.heure_debut = start
                sout.statut = 'postponed'
                _publish_postponed(sout, old_str, publisher_id)
                return 'postponed'

    # Aucun créneau trouvé : notification interne admin (pas d'annonce publique)
    # Le système continuera à chercher automatiquement ou l'admin sera notifié
    student_name = _full_name(sout.etudiant) if sout.etudiant else 'un étudiant'
    teacher = User.query.get(unav.teacher_id)
    if teacher:
        _notify(
            teacher,
            'Soutenance à replanifier',
            f"Votre absence empêche le système de placer la soutenance de {student_name} "
            f"sur un nouveau créneau. Le système va continuer à chercher automatiquement.",
        )
    for admin in User.query.filter_by(role='admin').all():
        _notify(
            admin,
            'Soutenance à replanifier',
            f"Soutenance de {student_name} : aucun créneau libre trouvé après "
            f"l'indisponibilité déclarée. Le système va continuer à chercher automatiquement.",
        )
    return 'manual'


def _replace_unavailable_member(teacher, unav, publisher_id):
    """Résout les conflits : remplacement intelligent -> report -> alerte admin."""
    assignments = (
        Jury.query.join(Soutenance)
        .filter(
            Jury.teacher_id == teacher.id,
            Soutenance.statut.in_(['planned', 'postponed']),
            Soutenance.date_soutenance == unav.date,
        )
        .all()
    )
    results = []
    pool = User.query.filter(User.role.in_(JURY_POOL_ROLES), User.id != teacher.id).all()

    for assignment in assignments:
        sout = assignment.soutenance
        slot_end = (
            datetime.combine(unav.date, sout.heure_debut) + timedelta(minutes=sout.duree_minutes or 15)
        ).time()
        if not _overlaps(unav.date, sout.heure_debut, slot_end, unav.heure_debut, unav.heure_fin):
            continue

        student_name = _full_name(sout.etudiant)
        teacher_name = _full_name(teacher)
        sout_date = sout.date_soutenance.strftime('%d/%m/%Y')
        sout_time = sout.heure_debut.strftime('%H:%M') if sout.heure_debut else ''

        # Annonce "Absence jury" pour l'étudiant concerné
        student_rec = sout.student
        if student_rec:
            absence_content = (
                f"Un membre de votre jury, le Pr. {teacher_name}, est absent le {unav.date.strftime('%d/%m/%Y')} "
                f"de {unav.heure_debut.strftime('%H:%M')} à {unav.heure_fin.strftime('%H:%M')}. "
                f"Votre soutenance du {sout_date} à {sout_time} est en cours de réorganisation."
            )
            db.session.add(Announcement(
                title=f"Absence jury : {teacher_name}",
                content=absence_content,
                target_role='student',
                target_filiere=student_rec.filiere,
                target_niveau=student_rec.niveau,
                target_student_id=student_rec.id,
                is_active=True,
                published_by=teacher.id,
                source='system',
                system_type='jury_absence',
            ))

        # Annonces pour TOUS les membres jury de cette soutenance
        # (y compris ceux qui ne sont pas remplacés)
        for j in sout.juries:
            if j.teacher and j.teacher.id != teacher.id:  # Exclure celui qui a déclaré l'absence
                jury_member_name = _full_name(j.teacher)
                jury_absence_msg = (
                    f"Bonjour {jury_member_name}, un membre de votre jury, le Pr. {teacher_name}, "
                    f"est absent le {unav.date.strftime('%d/%m/%Y')} "
                    f"de {unav.heure_debut.strftime('%H:%M')} à {unav.heure_fin.strftime('%H:%M')}. "
                    f"La soutenance de {student_name} du {sout_date} à {sout_time} est en cours de réorganisation."
                )
                db.session.add(Announcement(
                    title=f"Absence jury : {teacher_name}",
                    content=jury_absence_msg,
                    target_role='jury',
                    target_user_id=j.teacher.id,
                    is_active=True,
                    published_by=teacher.id,
                    source='system',
                    system_type='jury_absence',
                ))

        replacement = _best_replacement(sout, unav.date, sout.heure_debut, slot_end, teacher.id)

        if replacement:
            assignment.teacher_id = replacement.id
            _publish_change(sout, teacher, replacement, publisher_id)
            results.append({
                'soutenance_id': sout.id,
                'student': student_name,
                'replaced': True,
                'postponed': False,
                'new_jury': _full_name(replacement),
            })
        else:
            outcome = _try_postpone(sout, unav, publisher_id)
            if outcome == 'postponed':
                results.append({
                    'soutenance_id': sout.id,
                    'student': student_name,
                    'replaced': False,
                    'postponed': True,
                    'new_date': sout.date_soutenance.strftime('%Y-%m-%d'),
                    'new_time': sout.heure_debut.strftime('%H:%M'),
                })
            else:
                results.append({
                    'soutenance_id': sout.id,
                    'student': student_name,
                    'replaced': False,
                    'postponed': False,
                    'manual': True,
                    'message': 'Aucun remplaçant ni créneau libre — replanification manuelle requise',
                })
    return results


@availability_bp.route('/', methods=['GET'])
@jwt_required()
@roles_required('admin', 'chef', 'teacher', 'chef de filiere', 'jury')
def list_unavailabilities():
    """Le jury ne voit que les siennes. L'administration voit tout."""
    query = TeacherUnavailability.query
    date_str = request.args.get('date')
    teacher_id = request.args.get('teacher_id', type=int)
    role = _role()
    if role in DECLARE_ROLES and role != 'chef' and role != 'chef de filiere':
        teacher_id = _current_user_id()
    if date_str:
        try:
            query = query.filter(TeacherUnavailability.date == datetime.strptime(date_str, '%Y-%m-%d').date())
        except ValueError:
            return jsonify({'error': 'Format de date invalide (YYYY-MM-DD)'}), 400
    if teacher_id:
        query = query.filter(TeacherUnavailability.teacher_id == teacher_id)

    items = query.order_by(TeacherUnavailability.date, TeacherUnavailability.heure_debut).all()
    return jsonify([_serialize(u) for u in items]), 200


@availability_bp.route('/', methods=['POST'])
@jwt_required()
@roles_required(*DECLARE_ROLES)
def create_unavailability():
    """Le jury déclare sa propre indisponibilité. L'administration ne déclare pas à sa place."""
    data = request.get_json() or {}
    user_id = _current_user_id()
    teacher = User.query.get(user_id) if user_id else None
    if not teacher or teacher.role not in DECLARE_ROLES:
        return jsonify({'error': 'Seul un membre du jury peut déclarer sa propre indisponibilité'}), 403

    date_str = data.get('date')
    if not all([date_str, data.get('heure_debut'), data.get('heure_fin')]):
        return jsonify({'error': 'date, heure_debut et heure_fin sont requis'}), 400

    try:
        unav = TeacherUnavailability(
            teacher_id=teacher.id,
            date=datetime.strptime(date_str, '%Y-%m-%d').date(),
            heure_debut=datetime.strptime(data['heure_debut'], '%H:%M').time(),
            heure_fin=datetime.strptime(data['heure_fin'], '%H:%M').time(),
            motif=data.get('motif'),
        )
    except ValueError:
        return jsonify({'error': 'Format de date ou d\'heure invalide'}), 400

    if unav.heure_fin <= unav.heure_debut:
        return jsonify({'error': 'heure_fin doit être postérieure à heure_debut'}), 400

    # Interdire les indisponibilités dans le passé
    if unav.date < date_type.today():
        return jsonify({'error': 'Impossible de déclarer une indisponibilité dans le passé'}), 400

    # Détecter si le professeur a déjà une soutenance planifiée sur ce créneau
    # (avertissement affiché à l'utilisateur + notification envoyée à l'admin)
    from ..models import Jury as _J, Soutenance as _S
    planned = (
        _J.query.join(_S)
        .filter(_J.teacher_id == teacher.id, _S.statut.in_(['planned', 'postponed']), _S.date_soutenance == unav.date)
        .all()
    )
    has_conflict = False
    for assignment in planned:
        sout = assignment.soutenance
        slot_end = (
            datetime.combine(unav.date, sout.heure_debut) + timedelta(minutes=sout.duree_minutes or 15)
        ).time()
        if _overlaps(unav.date, sout.heure_debut, slot_end, unav.heure_debut, unav.heure_fin):
            has_conflict = True
            break

    db.session.add(unav)
    db.session.flush()

    # Annonce système : déclaration d'absence du jury
    teacher_name = _full_name(teacher)
    absence_title = f"Absence déclarée : {teacher_name}"
    absence_content = (
        f"{teacher_name} a déclaré une indisponibilité le {unav.date.strftime('%d/%m/%Y')} "
        f"de {unav.heure_debut.strftime('%H:%M')} à {unav.heure_fin.strftime('%H:%M')}."
    )
    if unav.motif:
        absence_content += f"\nMotif : {unav.motif}"

    db.session.add(Announcement(
        title=absence_title,
        content=absence_content,
        target_role='admin',
        is_active=True,
        published_by=teacher.id,
        source='system',
        system_type='jury_absence',
    ))

    replacements = _replace_unavailable_member(teacher, unav, teacher.id)
    db.session.commit()

    replaced = [r for r in replacements if r.get('replaced')]
    postponed = [r for r in replacements if r.get('postponed')]
    manual = [r for r in replacements if r.get('manual')]
    message = 'Indisponibilité enregistrée'
    if replaced:
        names = ', '.join(r['new_jury'] for r in replaced)
        message += f'. Jury remplacé par {names}. Annonce envoyée à l\'étudiant et à l\'administration.'
    if postponed:
        message += ' Aucune soutenance placée entre ces horaires (créneau reporté automatiquement).'
    if manual:
        message += ' Certaines soutenances nécessitent une replanification manuelle (admin prévenu).'

    return jsonify({
        'success': True,
        'id': unav.id,
        'message': message,
        'has_conflict': has_conflict or bool(replaced or postponed or manual),
        'replacements': replacements,
    }), 201


@availability_bp.route('/<int:unav_id>', methods=['PUT'])
@jwt_required()
@roles_required('admin', 'chef', 'teacher', 'chef de filiere', 'jury')
def update_unavailability(unav_id):
    """Le jury modifie sa propre indisponibilité. L'administration peut aussi la modifier."""
    unav = TeacherUnavailability.query.get_or_404(unav_id)
    role = _role()
    user_id = _current_user_id()

    if role in ('jury', 'teacher') and unav.teacher_id != user_id:
        return jsonify({'error': 'Vous ne pouvez modifier que votre propre indisponibilité'}), 403

    data = request.get_json() or {}
    date_str = data.get('date')
    heure_debut_str = data.get('heure_debut')
    heure_fin_str = data.get('heure_fin')
    motif = data.get('motif')

    if not all([date_str, heure_debut_str, heure_fin_str]):
        return jsonify({'error': 'date, heure_debut et heure_fin sont requis'}), 400

    try:
        new_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        new_heure_debut = datetime.strptime(heure_debut_str, '%H:%M').time()
        new_heure_fin = datetime.strptime(heure_fin_str, '%H:%M').time()
    except ValueError:
        return jsonify({'error': 'Format de date ou d\'heure invalide'}), 400

    if new_heure_fin <= new_heure_debut:
        return jsonify({'error': 'heure_fin doit être postérieure à heure_debut'}), 400

    if new_date < date_type.today():
        return jsonify({'error': 'Impossible de déclarer une indisponibilité dans le passé'}), 400

    unav.date = new_date
    unav.heure_debut = new_heure_debut
    unav.heure_fin = new_heure_fin
    unav.motif = motif

    db.session.commit()
    return jsonify({'success': True, 'message': 'Indisponibilité modifiée avec succès'}), 200


@availability_bp.route('/<int:unav_id>', methods=['DELETE'])
@jwt_required()
@roles_required('admin', 'chef', 'teacher', 'chef de filiere', 'jury')
def delete_unavailability(unav_id):
    """Le jury supprime sa déclaration. L'administration peut aussi la retirer."""
    unav = TeacherUnavailability.query.get_or_404(unav_id)
    role = _role()
    if role in ('jury', 'teacher') and unav.teacher_id != _current_user_id():
        return jsonify({'error': 'Vous ne pouvez supprimer que votre propre indisponibilité'}), 403
    db.session.delete(unav)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Indisponibilité supprimée'}), 200
