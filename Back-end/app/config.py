import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

def _with_utf8(uri):
    """Force utf8mb4 pour que « 1ère année » ne sorte pas en caractères cassés."""
    if not uri or not uri.startswith("mysql"):
        return uri
    if "charset=" in uri:
        return uri
    joiner = "&" if "?" in uri else "?"
    return f"{uri}{joiner}charset=utf8mb4"


class Config:
    # Base de données (MySQL avec fallback SQLite si MySQL non lancé)
    SQLALCHEMY_DATABASE_URI = _with_utf8(os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:@localhost/projet_soutenances_simplifie"
    ))
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_AS_ASCII = False

    # Sécurité JWT & Flask
    SECRET_KEY = os.getenv("SECRET_KEY", "ensiasd_il_s7_g6_secure_key_2026")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "jwt_super_secret_g6_ensiasd_token")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)

    # Dossier d'upload & fichiers
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", os.path.join(os.path.dirname(__file__), "uploads"))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max

    # Clé API Google Gemini si utilisée
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

    # Configuration Email (SMTP)
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "noreply@ensiasd.ac.ma")

    # Celery & Redis
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
