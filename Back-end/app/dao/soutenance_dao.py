from sqlalchemy.orm import joinedload
from ..models import Soutenance, Jury

class SoutenanceDAO:

    @staticmethod
    def get_by_student(student_id):
        """Retourne la soutenance d'un étudiant."""
        return (
            Soutenance.query
            .options(
                joinedload(Soutenance.salle),
                joinedload(Soutenance.juries).joinedload(Jury.teacher)
            )
            .filter_by(student_id=student_id)
            .order_by(Soutenance.date_soutenance.desc())
            .first()
        )

    @staticmethod
    def get_all_by_student(student_id):
        """Retourne toutes les soutenances d'un étudiant."""
        return (
            Soutenance.query
            .options(
                joinedload(Soutenance.salle),
                joinedload(Soutenance.juries).joinedload(Jury.teacher)
            )
            .filter_by(student_id=student_id)
            .filter(Soutenance.statut != 'cancelled')  # Exclure les annulées
            .order_by(Soutenance.date_soutenance.desc(), Soutenance.heure_debut.desc())
            .all()
        )
