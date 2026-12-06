
from ..extensions import db
from ..models import User

class UserDAO:

    @staticmethod
    def get_by_email(email):
        """Recherche un utilisateur par son email."""
        return User.query.filter_by(email=email).first()

    @staticmethod
    def create_user(name, prenom, email, password_hash, role):
        """Crée un nouvel utilisateur en base."""
        user = User(
            name=name,
            prenom=prenom,

            email=email,
            password_hash=password_hash,
            role=role
        )
        db.session.add(user)
        db.session.commit()   # OBLIGATOIRE !!!
        return user
