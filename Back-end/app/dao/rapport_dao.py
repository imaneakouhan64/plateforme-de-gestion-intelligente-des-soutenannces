from ..extensions import db
from ..models import Rapport, Soutenance


class RapportDAO:

    @staticmethod
    def create(auteur_id, titre, filename, storage_path, sha256_hash=None, certified_at=None):
        """Crée et persiste un nouveau rapport en base."""
        rapport = Rapport(
            auteur_id=auteur_id,
            titre=titre,
            filename=filename,
            storage_path=storage_path,
            sha256_hash=sha256_hash,
            certified_at=certified_at
        )
        db.session.add(rapport)
        db.session.flush()

        soutenance = Soutenance.query.filter_by(student_id=auteur_id).first()
        if soutenance:
            soutenance.rapport_id = rapport.id

        db.session.commit()
        return rapport

    @staticmethod
    def get_latest_by_student(student_id):
        """Retourne le rapport le plus récent d'un étudiant."""
        return Rapport.query.filter_by(auteur_id=student_id).order_by(Rapport.created_at.desc()).first()

    @staticmethod
    def get_all_by_student(student_id):
        """Retourne tous les rapports d'un étudiant."""
        return Rapport.query.filter_by(auteur_id=student_id).order_by(Rapport.created_at.desc()).all()
