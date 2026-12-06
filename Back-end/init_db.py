"""
Script d'initialisation et d'amorçage de la base de données
Fonctionne avec MySQL et SQLite
"""
import os
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash
from app import create_app
from app.extensions import db
from app.models import (
    Salle, User, EvaluationCriterion,
    DefenseCampaign, RequiredDocument, StudentDefenseFile,
    DocumentSubmission, DocumentVerification, DefenseNotification,
    Announcement, AnnouncementRead
)

# Colonnes ajoutées après la première version du schéma
COLUMN_MIGRATIONS = {
    "users": {
        "specialite": "VARCHAR(255)",
        "bio": "TEXT",
    },
    "rapports": {
        "sha256_hash": "VARCHAR(64)",
        "certified_at": "DATETIME",
    },
    "announcements": {},
    "document_submissions": {
        "naming_valid": "BOOLEAN",
        "naming_error": "VARCHAR(255)",
    },
}


def _ensure_columns():
    """Ajoute les colonnes manquantes sur les tables existantes (ALTER TABLE léger)."""
    inspector = inspect(db.engine)
    existing_tables = inspector.get_table_names()

    for table, columns in COLUMN_MIGRATIONS.items():
        if table not in existing_tables:
            continue
        existing_cols = {c["name"] for c in inspector.get_columns(table)}
        for col_name, col_type in columns.items():
            if col_name not in existing_cols:
                db.session.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}")
                )
                print(f"[OK] Colonne {table}.{col_name} ajoutée.")
    db.session.commit()


def _migrate_defense_notifications_nullable():
    """
    SQLite ne supporte pas ALTER COLUMN : si defense_notifications.defense_file_id
    est NOT NULL, on reconstruit la table pour le rendre nullable
    (les notifications d'annonces n'ont pas de dossier de soutenance).
    """
    inspector = inspect(db.engine)
    if 'defense_notifications' not in inspector.get_table_names():
        return

    cols = {c["name"]: c for c in inspector.get_columns('defense_notifications')}
    file_col = cols.get('defense_file_id')
    if not file_col or file_col.get('nullable', True):
        return  # déjà nullable ou colonne absente

    print("[MIGRATION] Reconstruction de defense_notifications (defense_file_id -> nullable)...")
    db.session.execute(text("ALTER TABLE defense_notifications RENAME TO defense_notifications_old"))
    db.session.execute(text("""
        CREATE TABLE defense_notifications (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            defense_file_id INTEGER,
            student_id INTEGER NOT NULL,
            title VARCHAR(255) NOT NULL,
            message TEXT NOT NULL,
            notification_type VARCHAR(20),
            is_read BOOLEAN,
            read_at DATETIME,
            created_at DATETIME,
            FOREIGN KEY(defense_file_id) REFERENCES student_defense_files (id) ON DELETE CASCADE,
            FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
        )
    """))
    db.session.execute(text("""
        INSERT INTO defense_notifications
        (id, defense_file_id, student_id, title, message, notification_type, is_read, read_at, created_at)
        SELECT id, defense_file_id, student_id, title, message, notification_type, is_read, read_at, created_at
        FROM defense_notifications_old
    """))
    db.session.execute(text("DROP TABLE defense_notifications_old"))
    db.session.commit()
    print("[OK] Table defense_notifications migrée.")


def init_database():
    app = create_app()
    with app.app_context():
        try:
            print("[...] Vérification et création des tables...")
            db.create_all()
            print("[OK] Toutes les tables sont créées avec succès !")

            _ensure_columns()
            _migrate_defense_notifications_nullable()

            # Initialiser les critères d'évaluation par défaut
            if EvaluationCriterion.query.count() == 0:
                c1 = EvaluationCriterion(id=1, name="Qualité du Rapport Écrit", description="Structure, clarté et bibliographie", max_score=5.0)
                c2 = EvaluationCriterion(id=2, name="Maîtrise Technique & Réalisation", description="Complexité du code et intégration IA", max_score=7.0)
                c3 = EvaluationCriterion(id=3, name="Présentation Orale", description="Aisance, gestion du temps et clarté", max_score=4.0)
                c4 = EvaluationCriterion(id=4, name="Réponses aux Questions", description="Pertinence et maîtrise du sujet", max_score=4.0)
                db.session.add_all([c1, c2, c3, c4])
                db.session.commit()
                print("[OK] 4 critères d'évaluation créés.")

            # Initialiser les salles par défaut
            if Salle.query.count() == 0:
                s1 = Salle(id=1, name="Amphi A - IA")
                s2 = Salle(id=2, name="Salle B2 - Projets")
                s3 = Salle(id=3, name="Salle C1 - Soutenances")
                db.session.add_all([s1, s2, s3])
                db.session.commit()
                print("[OK] Salles par défaut configurées.")

            # Amorçage : crée le premier compte admin si aucun n'existe.
            # Identifiants via variables d'environnement (défauts dev uniquement) :
            #   ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_NAME, ADMIN_PRENOM
            if User.query.filter_by(role='admin').count() == 0:
                admin = User(
                    name=os.getenv('ADMIN_NAME', 'Admin'),
                    prenom=os.getenv('ADMIN_PRENOM', 'ENSIASD'),
                    email=os.getenv('ADMIN_EMAIL', 'admin@ensiasd.ac.ma'),
                    password_hash=generate_password_hash(
                        os.getenv('ADMIN_PASSWORD', 'admin123')),
                    role='admin'
                )
                db.session.add(admin)
                db.session.commit()
                print(f"[OK] Compte admin créé : {admin.email}")

            print("[SUCCES] Base de données prête et opérationnelle !")
        except Exception as e:
            print(f"[ERREUR] Erreur lors de l'initialisation : {e}")


if __name__ == '__main__':
    init_database()
