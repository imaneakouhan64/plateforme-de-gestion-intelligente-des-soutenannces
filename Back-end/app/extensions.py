from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
jwt = JWTManager()

# Rate limiting : protection anti brute-force / anti abus sur les endpoints sensibles
limiter = Limiter(key_func=get_remote_address, default_limits=[])

def init_extensions(app):
    """Initialise les extensions Flask (SQLAlchemy, JWT, CORS, Limiter, Mail)."""
    jwt.init_app(app)
    limiter.init_app(app)
