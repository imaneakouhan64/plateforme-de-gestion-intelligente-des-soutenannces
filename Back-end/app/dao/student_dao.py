from ..extensions import db
from ..models import Student, User

class StudentDAO:

    @staticmethod
    def create(student):
        """Crée un profil étudiant en base."""
        db.session.add(student)
        db.session.commit()
        return student

    @staticmethod
    def get_by_cin(cin):
        """Recherche un étudiant par sa CIN."""
        return Student.query.filter_by(cin=cin).first()

    @staticmethod
    def get_by_cne(cne):
        """Recherche un étudiant par son CNE."""
        return Student.query.filter_by(cne=cne).first()

    @staticmethod
    def get_full_profile(user_id):
        """Retourne le profil complet d'un étudiant."""
        user = db.session.get(User, user_id)
        student = Student.query.filter_by(user_id=user_id).first()
        return user, student

    @staticmethod
    def update_profile(user, student, data):
        """Met à jour le profil d'un étudiant."""
        user.name = data.get("name", user.name)
        user.prenom = data.get("prenom", user.prenom)

        if student:
            student.tel = data.get("tel", student.tel)
            student.filiere = data.get("filiere", student.filiere)
            student.niveau = data.get("niveau", student.niveau)

        db.session.commit()
        return user, student
