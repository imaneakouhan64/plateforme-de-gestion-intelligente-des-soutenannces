from datetime import datetime, timedelta
import os
from sqlalchemy import func, case
from app.extensions import db
from app.models import Jury, Soutenance, Rapport, Evaluation, EvaluationGrade, EvaluationCriterion

def get_dashboard_stats(user_id):
    """
    Get dashboard statistics for a jury member.

    Définitions alignées sur les rapports réellement assignés :
    - total_reports   : tous les rapports des soutenances où le jury est affecté
    - completed       : rapports avec une évaluation validée (note enregistrée)
    - pending         : rapports sans note validée (tous statuts)
    - average_grade   : moyenne des notes de CE jury uniquement
    """
    results = db.session.query(
        Rapport, Soutenance, Evaluation
    ).join(
        Soutenance, Soutenance.student_id == Rapport.auteur_id
    ).join(
        Jury, Jury.soutenance_id == Soutenance.id
    ).outerjoin(
        Evaluation, (Evaluation.jury_id == user_id) & (
            (Evaluation.soutenance_id == Soutenance.id) |
            (Evaluation.rapport_id == Rapport.id)
        )
    ).filter(
        Jury.teacher_id == user_id,
        Soutenance.statut != 'cancelled'  # Exclure les soutenances annulées
    ).all()

    seen = set()
    total_reports = 0
    completed = 0
    pending = 0
    grades = []

    for rapport, soutenance, evaluation in results:
        if rapport.id in seen:
            continue
        seen.add(rapport.id)
        total_reports += 1

        has_note = evaluation is not None and evaluation.statut == 'completed' and evaluation.final_note is not None
        if has_note:
            completed += 1
            grades.append(float(evaluation.final_note))
        else:
            # Tout rapport sans note validée est "en attente"
            pending += 1

    avg_grade = sum(grades) / len(grades) if grades else None

    # Répartition réelle des notes par tranches de 5 points
    grade_distribution = [
        {"range": "0-5", "count": 0},
        {"range": "6-10", "count": 0},
        {"range": "11-15", "count": 0},
        {"range": "16-20", "count": 0},
    ]
    for g in grades:
        if g <= 5:
            grade_distribution[0]["count"] += 1
        elif g <= 10:
            grade_distribution[1]["count"] += 1
        elif g <= 15:
            grade_distribution[2]["count"] += 1
        else:
            grade_distribution[3]["count"] += 1

    stats = {
        "total_reports": total_reports,
        "pending_evaluations": pending,
        "completed_evaluations": completed,
        "average_grade": avg_grade,
        "grade_distribution": grade_distribution,
    }

    return stats

def get_upcoming_soutenances(user_id):
    """
    Get upcoming soutenances for the jury member.
    Exclut les soutenances annulées.
    """
    now = datetime.now()
    # Get all soutenances for this jury (planned and done, excluding cancelled)
    soutenances = db.session.query(Soutenance).join(
        Jury, Jury.soutenance_id == Soutenance.id
    ).filter(
        Jury.teacher_id == user_id,
        Soutenance.statut != 'cancelled',  # Exclure les annulées
        Soutenance.date_soutenance >= now.date() - timedelta(days=7)  # Include recent past
    ).order_by(Soutenance.date_soutenance.desc(), Soutenance.heure_debut).limit(10).all()

    results = []
    for s in soutenances:
        # Find rapport via student_id instead of direct link
        rapport = None
        if s.student_id:
            rapport = Rapport.query.filter_by(auteur_id=s.student_id).first()
        
        # Check if report file exists physically (if rapport found)
        if rapport and rapport.storage_path:
            file_path = os.path.join(os.getcwd(), rapport.storage_path)
            if not os.path.exists(file_path):
                rapport = None  # Mark as no rapport if file doesn't exist
        
        # Get student info safely
        student_name = "N/A"
        filiere = "N/A"
        if s.etudiant:
            student_name = f"{s.etudiant.prenom} {s.etudiant.name}"
            # Try to get filiere from student profile
            if s.etudiant.student_profile:
                filiere = s.etudiant.student_profile.filiere

        results.append({
            "id": s.id,
            "title": rapport.titre if rapport else "Sans Rapport",
            "student": student_name,
            "filiere": filiere,
            "date": s.date_soutenance.isoformat(),
            "time": s.heure_debut.isoformat(),
            "salle": s.salle.name if s.salle else "N/A",
            "storage_path": rapport.storage_path if rapport else None,
            "filename": rapport.filename if rapport else None,
            "statut": s.statut,
            "student_present": s.student_present,
            "student_name": student_name,
            "rapport_title": rapport.titre if rapport else "Sans Rapport",
            "role": "jury"
        })
    
    return results

def get_assigned_reports(user_id):
    """
    Get all reports assigned to the jury member with evaluation status.
    """
    
    # Modified query to join via student_id instead of rapport_id
    # since soutenances.rapport_id can be NULL
    results = db.session.query(
        Rapport,
        Soutenance,
        Evaluation
    ).join(
        Soutenance, Soutenance.student_id == Rapport.auteur_id
    ).join(
        Jury, Jury.soutenance_id == Soutenance.id
    ).outerjoin(
        # L'évaluation peut être liée à une autre soutenance du même étudiant :
        # on matche aussi par rapport_id pour que la note s'affiche toujours.
        Evaluation, (Evaluation.jury_id == user_id) & (
            (Evaluation.soutenance_id == Soutenance.id) |
            (Evaluation.rapport_id == Rapport.id)
        )
    ).filter(
        Jury.teacher_id == user_id,
        Soutenance.statut != 'cancelled'  # Exclure les soutenances annulées
    ).order_by(Soutenance.date_soutenance.desc()).all()


    # Calculer le statut effectif de la soutenance (basé sur la date)
    from datetime import date as date_type
    today = date_type.today()

    reports_data = []
    seen_reports = set()
    for i, (rapport, soutenance, evaluation) in enumerate(results):
        
        # Check if report file exists
        # TEMPORARY: Commented out to show reports even if files don't exist
        # if not rapport.storage_path or not os.path.exists(rapport.storage_path):
        # continue
            
        # Deduplication
        if rapport.id in seen_reports:
            continue
        seen_reports.add(rapport.id)

        student_name = "N/A"
        filiere = "N/A"
        niveau = "N/A"
        
        try:
            if soutenance.etudiant:
                student_name = f"{soutenance.etudiant.prenom} {soutenance.etudiant.name}"
                if soutenance.etudiant.student_profile:
                    filiere = soutenance.etudiant.student_profile.filiere
                    niveau = soutenance.etudiant.student_profile.niveau
        except Exception:
            pass

        # Statut effectif : si la date est passée et statut=planned, considérer comme "done"
        effective_status = soutenance.statut
        if soutenance.date_soutenance and soutenance.date_soutenance <= today and soutenance.statut == 'planned':
            effective_status = 'done'

        # Logique cohérente :
        # - Présence affichée dès qu'elle est marquée (peu importe le statut)
        # - "Noté" si évaluation a une note (même 0/20 pour absence)
        # - Note affichée si elle existe
        # - Quand le jury note -> soutenance passe à "done" automatiquement (backend save_evaluation)
        has_note = evaluation and evaluation.final_note is not None and evaluation.statut == 'completed'
        eval_status = 'completed' if has_note else 'pending'
        note_value = float(evaluation.final_note) if has_note else None
        presence = soutenance.student_present  # Toujours retourner la vraie valeur

        report_data = {
            "id": rapport.id,
            "title": rapport.titre,
            "student": student_name,
            "filiere": filiere,
            "niveau": niveau,
            "soutenance_date": soutenance.date_soutenance.isoformat(),
            "soutenance_time": soutenance.heure_debut.strftime('%H:%M') if soutenance.heure_debut else None,
            "soutenance_status": effective_status,
            "student_present": presence,
            "evaluation_status": eval_status,
            "note": note_value,
            "soutenance_id": soutenance.id,
            "storage_path": rapport.storage_path,
            "filename": rapport.filename
        }
        reports_data.append(report_data)
    
    return reports_data

def get_evaluation_details(user_id, rapport_id):
    """
    Get detailed evaluation data including criteria grades.
    If evaluation doesn't exist, create a pending one.
    """
    # First, get the rapport to find the student
    rapport = Rapport.query.get(rapport_id)
    if not rapport:
        return None, "Report not found"
    
    # Un étudiant peut avoir plusieurs soutenances : retrouver d'abord
    # l'évaluation existante par rapport (évite de créer un doublon sur la
    # mauvaise soutenance).
    evaluation = Evaluation.query.filter_by(
        rapport_id=rapport_id,
        jury_id=user_id
    ).first()

    if evaluation:
        soutenance = evaluation.soutenance or Soutenance.query.get(evaluation.soutenance_id)
        if not soutenance:
            return None, "Soutenance introuvable pour cette évaluation"
    else:
        # Choisir la soutenance où ce juré est réellement affecté
        # (la plus récente d'abord).
        soutenances = (
            Soutenance.query
            .filter(Soutenance.student_id == rapport.auteur_id)
            .order_by(Soutenance.date_soutenance.desc())
            .all()
        )
        soutenance = next(
            (
                s for s in soutenances
                if Jury.query.filter_by(soutenance_id=s.id, teacher_id=user_id).first()
            ),
            None,
        )
        if not soutenance:
            return None, "Report not assigned to this user"

        # Créer l'évaluation pending sur la bonne soutenance
        evaluation = Evaluation(
            soutenance_id=soutenance.id,
            rapport_id=rapport_id,
            jury_id=user_id,
            statut='pending'
        )
        db.session.add(evaluation)
        db.session.commit()

    # Get all criteria
    criteria = EvaluationCriterion.query.all()
    
    # Get existing grades mapped by criterion_id
    grades = {g.criterion_id: g for g in evaluation.grades}
    
    criteria_data = []
    for c in criteria:
        grade = grades.get(c.id)
        criteria_data.append({
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "max": c.max_score,
            "score": float(grade.score) if grade and grade.score is not None else 0,
            "comment": grade.comment if grade else ""
        })
    
    return {
        "id": evaluation.id,
        "rapport_id": rapport_id,
        "soutenance_id": evaluation.soutenance_id,
        "statut": evaluation.statut,
        "global_comment": evaluation.global_comment,
        "final_note": float(evaluation.final_note) if evaluation.final_note else None,
        "criteria": criteria_data
    }, None

def save_evaluation(user_id, data):
    """
    Save or update evaluation.
    data format:
    {
        "evaluation_id": 1,
        "global_comment": "...",
        "grades": [
            {"criterion_id": 1, "score": 15, "comment": "Good"},
            ...
        ],
        "submit": true/false # if true, mark as completed
    }
    """
    evaluation_id = data.get("evaluation_id")
    evaluation = Evaluation.query.filter_by(id=evaluation_id, jury_id=user_id).first()
    
    if not evaluation:
        return None, "Evaluation not found"

    # Update global fields
    if "global_comment" in data:
        evaluation.global_comment = data["global_comment"]
    
    # Update grades
    total_score = 0
    total_max = 0
    
    criteria_map = {c.id: c.max_score for c in EvaluationCriterion.query.all()}
    
    for item in data.get("grades", []):
        c_id = item["criterion_id"]
        score = item["score"]
        comment = item.get("comment", "")
        
        if c_id not in criteria_map:
            continue
            
        grade = EvaluationGrade.query.filter_by(
            evaluation_id=evaluation.id,
            criterion_id=c_id
        ).first()
        
        if not grade:
            grade = EvaluationGrade(
                evaluation_id=evaluation.id,
                criterion_id=c_id
            )
            db.session.add(grade)
        
        grade.score = score
        grade.comment = comment
        
        # For auto-calculation (simple sum for now, or weighted average?)
        # Assuming sum of scores is the final note, scaled to 20?
        # Let's assume the criteria max scores sum up to 20.
        total_score += float(score)
        total_max += criteria_map[c_id]
        
    # Auto-calculate final note
    # If total_max is 20, just use total_score.
    # If total_max != 20, normalize?
    # Let's assume simple sum for now as per "Note finale automatique"
    evaluation.final_note = total_score

    if data.get("submit"):
        # Une note de 0/20 est valide (cas absence) - seule None est refusée
        if total_score is None:
            return None, "Impossible de valider sans note. Veuillez saisir au moins une note (0/20 pour absence)."
        evaluation.statut = 'completed'

        # Quand un rapport est noté, la soutenance passe automatiquement à "done"
        from ..models import Soutenance
        if evaluation.soutenance_id:
            sout = Soutenance.query.get(evaluation.soutenance_id)
            if sout and sout.statut != 'done':
                sout.statut = 'done'
                sout.completed_at = sout.completed_at or datetime.utcnow()

    db.session.commit()

    return evaluation, None
