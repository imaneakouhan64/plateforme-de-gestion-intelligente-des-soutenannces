from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required
from datetime import datetime, time, timedelta
from ..models import db, Soutenance, Jury, User, Salle, Student
from ..services.soutenance_service import SoutenanceService
from ..utils.security import staff_only, admin_staff_only
from ..tasks import submit_task
import traceback


# UN SEUL BLUEPRINT
soutenances_bp = Blueprint(
    'soutenances_bp',
    __name__,
    url_prefix='/api/soutenances'
)

# =====================================================
# GET /api/soutenances (soutenances du jour, filtrées)
# =====================================================
@soutenances_bp.route('/', methods=['GET'])
@jwt_required()
@staff_only
def get_soutenances():
    """Retourne les soutenances filtrées par date/filière."""
    # Mettre à jour les statuts automatiquement
    SoutenanceService.update_soutenances_status()

    date_str = request.args.get('date')
    filiere = request.args.get('filiere')
    niveau = request.args.get('niveau')

    if not date_str:
        return jsonify([])

    date_soutenance = datetime.strptime(date_str, '%Y-%m-%d').date()

    soutenances = SoutenanceService.get_soutenances_by_date_and_filiere(
        date_soutenance,
        filiere,
        niveau
    )

    return jsonify(soutenances)


# =====================================================
# POST /api/soutenances/<id>/complete
# =====================================================
@soutenances_bp.route('/<int:id>/complete', methods=['POST'])
@jwt_required()
@staff_only
def complete_soutenance(id):
    """
    Marquer une soutenance comme effectuée et indiquer la présence de l'étudiant
    """
    try:
        from flask_jwt_extended import get_jwt_identity
        user_id = get_jwt_identity()

        soutenance = Soutenance.query.get_or_404(id)
        data = request.get_json() or {}

        student_present = data.get('student_present')
        if student_present is None:
            return jsonify({'error': 'Le champ student_present est requis (true/false)'}), 400

        # Le jury a marqué la présence (présent ou absent) -> la soutenance a eu lieu -> "done"
        # Le jury décide de la valeur (présent/absent), le système passe le statut à done.
        soutenance.student_present = student_present
        soutenance.statut = 'done'
        soutenance.completed_at = datetime.utcnow()
        soutenance.marked_by = user_id

        # Si l'étudiant est absent, envoyer une notification et un email
        if not student_present:
            from ..models import DefenseNotification
            from ..services.email_service import send_absence_email

            student_user = soutenance.student.user if soutenance.student else None
            if student_user:
                # Créer la notification in-app
                notif = DefenseNotification(
                    student_id=student_user.id,
                    title="Absence à la soutenance",
                    message=f"Vous étiez absent à votre soutenance prévue le {soutenance.date_soutenance}. Veuillez vous présenter à l'administration pour justifier votre absence.",
                    notification_type='info'
                )
                db.session.add(notif)

                # Envoyer l'email en tâche de fond (SMTP ~1-2s, ne pas bloquer la requête)
                sout_id = soutenance.id
                student_user_id = student_user.id
                app = current_app._get_current_object()

                def _absence_email_job():
                    """Envoie l'email d'absence à l'étudiant en tâche de fond."""
                    with app.app_context():
                        from ..services.email_service import send_absence_email
                        from ..models import User as _User, Soutenance as _Soutenance
                        u = _User.query.get(student_user_id)
                        s = _Soutenance.query.get(sout_id)
                        if u and s:
                            send_absence_email(u, s)
                            current_app.logger.info(f"Email d'absence envoyé à {u.email}")

                try:
                    submit_task(_absence_email_job)
                except Exception as email_err:
                    current_app.logger.error(f"Erreur envoi email absence: {email_err}")

        db.session.commit()

        current_app.logger.info(f"Soutenance {id} marquée comme effectuée - Présence: {student_present}")

        return jsonify({
            'status': 'completed',
            'id': id,
            'student_present': student_present,
            'message': 'Soutenance marquée comme effectuée'
        })

    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Erreur marquage soutenance {id}: {str(e)}")
        return jsonify({'error': str(e)}), 500


# =====================================================
# GET /api/soutenances/by-filiere-niveau
# =====================================================
@soutenances_bp.route('/by-filiere-niveau', methods=['GET'])
@jwt_required()
@staff_only
def get_soutenances_by_filiere_niveau():
    """Récupérer toutes les soutenances groupées par filière et niveau"""
    try:
        # Récupérer toutes les soutenances avec les relations
        soutenances = Soutenance.query \
            .join(Student) \
            .join(User) \
            .outerjoin(Salle) \
            .order_by(
            Student.filiere,
            Student.niveau,
            Soutenance.date_soutenance,
            Soutenance.heure_debut
        ) \
            .all()

        # Grouper par filière et niveau
        grouped_data = {}

        for s in soutenances:
            filiere = s.student.filiere or 'Filière non spécifiée'
            niveau = s.student.niveau or 'Non spécifié'

            key = f"{filiere}-{niveau}"

            if key not in grouped_data:
                grouped_data[key] = {
                    'filiere': filiere,
                    'niveau': niveau,
                    'soutenances': []
                }

            # Préparer les données du jury
            teachers = []
            for jury in s.juries:
                teachers.append({
                    'id': jury.teacher.id,
                    'name': f"{jury.teacher.prenom} {jury.teacher.name}",
                    'role': jury.role
                })

            # Ajouter la soutenance
            grouped_data[key]['soutenances'].append({
                'id': s.id,
                'heure_debut': s.heure_debut.strftime('%H:%M'),
                'date_soutenance': s.date_soutenance.strftime('%Y-%m-%d'),
                'salle': s.salle.name if s.salle else None,
                'salle_id': s.salle_id,
                'student': {
                    'id': s.student.user_id,
                    'name': f"{s.student.user.prenom} {s.student.user.name}",
                    'cne': s.student.cne,
                    'filiere': s.student.filiere,
                    'niveau': niveau
                },
                'teachers': teachers,
                'statut': s.statut,
                'student_present': s.student_present
            })

        # Convertir en liste
        result = list(grouped_data.values())

        # Trier par filière puis niveau
        result.sort(key=lambda x: (x['filiere'], x['niveau']))

        return jsonify(result)

    except Exception as e:
        current_app.logger.error(f"Erreur récupération groupée: {str(e)}")
        current_app.logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500


def _build_work_creneaux(date_soutenance, start_time, end_time, duree):
    """Génère les créneaux de travail en excluant la pause déjeuner (12h30-14h30)."""
    creneaux = []
    cid = 0
    current = datetime.combine(date_soutenance, start_time)
    end_dt = datetime.combine(date_soutenance, end_time)
    while current < end_dt:
        t = current.time()
        if not (time(12, 30) < t < time(14, 30)):
            creneaux.append({'id': cid, 'date': date_soutenance.strftime('%Y-%m-%d'),
                             'heure': t.strftime('%H:%M'), 'duree': duree})
            cid += 1
        current += timedelta(minutes=duree)
    return creneaux


def _load_teacher_unavailability_blocked(date_soutenance, creneaux):
    """
    Charge les indisponibilités déclarées et retourne le mapping
    {teacher_id: {creneau_id, ...}} consommé par le solveur CP-SAT.
    Un créneau est bloqué si [heure, heure+duree) chevauche [debut, fin).
    """
    from ..models import TeacherUnavailability
    blocked = {}
    unavs = TeacherUnavailability.query.filter_by(date=date_soutenance).all()
    for u in unavs:
        for c in creneaux:
            c_start = datetime.strptime(c['heure'], '%H:%M').time()
            c_end_dt = datetime.combine(date_soutenance, c_start) + timedelta(minutes=c['duree'])
            c_end = c_end_dt.time()
            if c_start < u.heure_fin and c_end > u.heure_debut:
                blocked.setdefault(u.teacher_id, set()).add(c['id'])
    return blocked


def _execute_smart_schedule(data):
    """
    Moteur de planification OR-Tools CP-SAT.
    Retourne (http_status, payload_dict). Ne commit en base qu'après
    une solution valide du solveur — aucune écriture partielle possible.
    """
    from ..services.scheduler_service import SmartScheduler
    from ..models import Rapport, TeacherUnavailability, Student  # noqa: F401

    date_s = data.get('date')
    niveau = data.get('niveau')
    filiere = data.get('filiere')
    if not date_s or not niveau or not filiere:
        return 400, {'success': False, 'error': 'Date, filière et niveau obligatoires'}

    date_soutenance = datetime.strptime(date_s, '%Y-%m-%d').date()
    if date_soutenance < datetime.now().date():
        return 400, {'success': False, 'error': 'La date de soutenance doit être aujourd\'hui ou dans le futur'}
    start_time = datetime.strptime(data.get('start_time', '08:30'), '%H:%M').time()
    end_time = datetime.strptime(data.get('end_time', '18:30'), '%H:%M').time()
    duree = int(data.get('duree_minutes', 15))
    nb_jurys = int(data.get('nb_jurys', 3))
    return _planify_single_filiere(data, date_soutenance, start_time, end_time, duree, nb_jurys)


def _planify_single_filiere(data, date_soutenance, start_time, end_time, duree, nb_jurys):
    """
    Planification pour une filière spécifique
    """
    from ..services.scheduler_service import SmartScheduler
    from ..models import Rapport, TeacherUnavailability, Student

    filiere = data.get('filiere')
    niveau = data.get('niveau')

    # 0. Vérifier si des étudiants de cette filière/niveau ont déjà des soutenances sur CETTE date
    # On ne bloque que si les MÊMES étudiants ont déjà une soutenance sur la même date
    query = Student.query.filter_by(filiere=filiere)
    if niveau:
        query = query.filter_by(niveau=niveau)
    students = query.all()

    existing_on_same_date = []
    for st in students:
        exists = Soutenance.query.filter_by(
            student_id=st.user_id,
            date_soutenance=date_soutenance
        ).first()
        if exists:
            existing_on_same_date.append(st)

    if existing_on_same_date:
        # Vérifier si TOUS les étudiants ont déjà une soutenance sur cette date
        if len(existing_on_same_date) == len(students):
            return 409, {
                'success': False,
                'error': f'Tous les étudiants de {filiere} {niveau or ""} ont déjà une soutenance planifiée sur cette date.',
                'message': f'Planification déjà existante pour {filiere} {niveau or ""} sur {data.get("date")}'
            }
        # Sinon, on continue avec ceux qui n'ont pas encore de soutenance

    # 1. Étudiants de la filière/niveau sans soutenance ce jour-là
    query = Student.query.filter_by(filiere=filiere)
    if niveau:
        query = query.filter_by(niveau=niveau)
    students = query.all()

    pending = []
    for st in students:
        exists = Soutenance.query.filter_by(
            student_id=st.user_id, date_soutenance=date_soutenance
        ).first()
        if not exists:
            rapport = Rapport.query.filter_by(auteur_id=st.user_id).order_by(Rapport.created_at.desc()).first()
            pending.append({
                'id': st.user_id,
                'etudiant_id': st.user_id,
                'etudiant_nom': f"{st.user.prenom} {st.user.name}".strip(),
                'encadrant_id': None,
                'titre': rapport.titre if rapport and rapport.titre else f"PFE {st.user.prenom} {st.user.name}",
                'sujet': rapport.titre if rapport and rapport.titre else f"PFE {st.user.prenom} {st.user.name}"
            })

    if not pending:
        return 200, {'success': False, 'message': f'Aucun étudiant à planifier pour {filiere} {niveau or ""}'}

    # 2. Créneaux de travail + indisponibilités enseignants
    creneaux = _build_work_creneaux(date_soutenance, start_time, end_time, duree)
    if not creneaux:
        return 400, {'success': False, 'message': 'Aucun créneau valide dans la plage horaire'}
    indisponibilites = _load_teacher_unavailability_blocked(date_soutenance, creneaux)

    # 3. Salles & professeurs
    salles = [{'id': s.id, 'name': s.name} for s in Salle.query.all()]
    professeurs = [
        {'id': u.id, 'name': f"{u.prenom} {u.name}", 'speciality': u.specialite or '', 'bio': u.bio or ''}
        for u in User.query.filter(User.role.in_(['teacher', 'chef de filiere', 'jury', 'chef'])).all()
    ]

    if len(salles) < 1 or len(professeurs) < nb_jurys:
        return 400, {'success': False, 'message': 'Ressources insuffisantes (salles/professeurs)'}

    # 4. Résolution CP-SAT avec scores IA
    # Calculer les scores de matching pour chaque soutenance
    from ..ai.smart_matcher import SmartJuryMatcher
    matcher = SmartJuryMatcher.get_instance()
    
    # Préparer les données pour le matching
    matching_scores = {}
    for s in pending:
        # Récupérer le titre et abstract du rapport
        rapport = Rapport.query.filter_by(auteur_id=s['etudiant_id']).order_by(Rapport.created_at.desc()).first()
        if rapport:
            topic_title = rapport.titre or f"PFE {s.get('titre', '')}"
            topic_abstract = getattr(rapport, 'abstract', '') or getattr(rapport, 'description', '')
            
            # Obtenir les scores de matching pour ce sujet
            ranked_profs = matcher.rank_professors_for_topic(topic_title, topic_abstract, professeurs)
            
            # Créer le mapping {professeur_id: score}
            matching_scores[s['id']] = {p['id']: p.get('matching_score', 0) for p in ranked_profs}
    
    # Appeler le scheduler avec les scores IA
    result = SmartScheduler().solve(
        pending, salles, creneaux, professeurs,
        nb_jurys_par_soutenance=nb_jurys,
        indisponibilites=indisponibilites,
        matching_scores=matching_scores,
        lunch_break=True
    )
    if result is None:
        return 409, {'success': False, 'message': 'Aucune solution sans conflit trouvée pour ces contraintes'}

    # 5. Persistance du planning optimal
    # Rôles affichés : Encadrant pédagogique, Rapporteur, Examinateur
    # (la BDD stocke president/member/member — l'enum Jury.role)
    JURY_ROLE_LABELS = ['Encadrant pédagogique', 'Rapporteur', 'Examinateur']
    pending_by_id = {p['etudiant_id']: p for p in pending}
    created = []
    roles = ['president'] + ['member'] * (nb_jurys - 1)

    for item in result['planning']:
        src = pending_by_id.get(item['etudiant_id'], {})
        c = item['creneau']
        heure_debut = datetime.strptime(c['heure'], '%H:%M').time()
        sout = Soutenance(
            student_id=item['etudiant_id'],
            date_soutenance=date_soutenance,
            heure_debut=heure_debut,
            duree_minutes=duree,
            salle_id=item['salle']['id'],
            statut='planned'
        )
        db.session.add(sout)
        db.session.flush()

        # Scores de compatibilité des jurés choisis pour ce sujet
        s_scores = matching_scores.get(item['etudiant_id'], {})
        jury_entries = []
        jury_scores = []
        # Si aucun professeur n'a de score > 0, on affecte quand même le
        # meilleur disponible (jury approximatif) plutôt que de laisser vacant.
        jury_approxime = not any(float(v) > 0 for v in s_scores.values())
        for idx, (prof, role) in enumerate(zip(item['jury'], roles)):
            db.session.add(Jury(soutenance_id=sout.id, teacher_id=prof['id'], role=role))
            p_score = round(float(s_scores.get(prof['id'], 0)), 1)
            jury_scores.append(p_score)
            jury_entries.append({
                'id': prof['id'],
                'teacher_id': prof['id'],
                'name': prof.get('name'),
                'role': role,
                'role_label': JURY_ROLE_LABELS[idx] if idx < len(JURY_ROLE_LABELS) else 'member',
                'score': p_score
            })

        global_score = round(sum(jury_scores) / len(jury_scores), 1) if jury_scores else 0
        created.append({
            'id': sout.id,
            'student_id': item['etudiant_id'],
            'etudiant_nom': src.get('etudiant_nom', ''),
            'titre': item.get('titre'),
            'sujet': src.get('sujet', item.get('titre')),
            'date': date_soutenance.strftime('%Y-%m-%d'),
            'heure_debut': c['heure'],
            'salle': item['salle']['name'],
            'salle_id': item['salle']['id'],
            'jury': jury_entries,
            'jury_approxime': jury_approxime,
            'score': global_score
        })

    db.session.commit()
    SoutenanceService.update_teacher_roles()

    return 201, {
        'success': True,
        'statut_solveur': result.get('statut_solveur'),
        'count': len(created),
        'soutenances': created
    }


# =====================================================
# POST /api/soutenances/smart-schedule
# Planification intelligente multi-contraintes (Google OR-Tools CP-SAT)
# =====================================================
@soutenances_bp.route('/smart-schedule', methods=['POST'])
@jwt_required()
@admin_staff_only
def smart_schedule_soutenances():
    """
    Planification automatique sans conflit via le solveur CP-SAT.
    Body JSON: {"filiere": "..." (optionnel), "niveau": "..." (optionnel), "date": "YYYY-MM-DD",
                "start_time": "08:30", "end_time": "18:30", "duree_minutes": 15,
                "nb_jurys": 3}
    Si filiere n'est pas spécifiée, planifie pour tous les étudiants éligibles.
    Le solveur CP-SAT peut être long : la planification tourne en tâche de fond
    et retourne immédiatement un task_id à interroger sur /api/ai/tasks/<id>.
    """
    payload_in = request.get_json() or {}
    app = current_app._get_current_object()

    def _job():
        """Tâche de fond : exécute la planification intelligente (OR-Tools)."""
        with app.app_context():
            try:
                status, payload = _execute_smart_schedule(payload_in)
                return {"http_status": status, **payload}
            except Exception as e:
                db.session.rollback()
                current_app.logger.error(traceback.format_exc())
                return {"http_status": 500, "success": False, "error": str(e)}

    task_id = submit_task(_job)
    return jsonify({
        'success': True,
        'task_id': task_id,
        'status': 'pending',
        'poll_url': f'/api/ai/tasks/{task_id}',
        'message': 'Planification lancée en arrière-plan...'
    }), 202


