"""
Routes de gestion des utilisateurs (admin uniquement) :
CRUD utilisateurs, suppression avec cascade des données liées.
"""
from flask import Blueprint, request, jsonify
from ..models import (
    User, db, StudentDefenseFile, DocumentSubmission, AnnouncementRead,
    TeacherUnavailability, Jury, Soutenance, Rapport, Student,
    DefenseNotification, SalleBlockage, AsyncTask, OralCoachSession, Evaluation
)
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..utils.security import admin_only
from werkzeug.security import generate_password_hash

users_bp = Blueprint('users_bp', __name__, url_prefix='/api/users')

@users_bp.route('/')
@jwt_required()
@admin_only
def get_users():
    """Liste tous les utilisateurs avec leurs profils étudiants."""
    users = User.query.all()
    result = []
    for user in users:
        user_data = {
            'id': user.id,
            'prenom': user.prenom,
            'name': user.name,
            'email': user.email,
            'role': user.role,
            'created_at': user.created_at.isoformat() if user.created_at else None,
            'updated_at': user.updated_at.isoformat() if user.updated_at else None
        }
        # Ajouter filiere, niveau, cin, cne, tel si c'est un étudiant
        if user.role == 'student':
            student = Student.query.filter_by(user_id=user.id).first()
            if student:
                user_data['filiere'] = student.filiere
                user_data['niveau'] = student.niveau
                user_data['cin'] = student.cin
                user_data['cne'] = student.cne
                user_data['tel'] = student.tel
        result.append(user_data)
    return jsonify(result)

@users_bp.route('/', methods=['POST'])
@jwt_required()
@admin_only
def create_user():
    """Crée un utilisateur (tous rôles) avec profil étudiant si applicable."""
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    if not email or not data.get('password'):
        return jsonify({'error': 'email et password requis'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email déjà utilisé'}), 409
    role = data.get('role', 'teacher')
    if role not in ('teacher', 'jury', 'chef', 'student', 'admin', 'chef de filiere'):
        return jsonify({'error': 'Role invalide'}), 400
    user = User(
        prenom=data.get('prenom', ''),
        name=data.get('name', ''),
        email=email,
        role=role,
        password_hash=generate_password_hash(data['password'])
    )
    db.session.add(user)
    db.session.commit()
    
    # Si c'est un étudiant, créer le profil étudiant avec filiere et niveau
    if role == 'student' and ('filiere' in data or 'niveau' in data):
        student = Student(
            user_id=user.id,
            cin=data.get('cin', ''),
            cne=data.get('cne', ''),
            tel=data.get('tel', ''),
            filiere=data.get('filiere', ''),
            niveau=data.get('niveau', '')
        )
        db.session.add(student)
        db.session.commit()
    
    return jsonify({'message': 'Utilisateur créé', 'id': user.id}), 201

# Mettre à jour un utilisateur
@users_bp.route('/<int:user_id>', methods=['PUT'])
@jwt_required()
@admin_only
def update_user(user_id):
    """Met à jour le profil d'un utilisateur."""
    user = User.query.get_or_404(user_id)
    data = request.get_json()

    try:
        # Vérifier si l'email existe déjà pour un autre utilisateur
        if 'email' in data and data['email'] != user.email:
            existing_user = User.query.filter_by(email=data['email']).first()
            if existing_user and existing_user.id != user_id:
                return jsonify({'error': 'Cet email est déjà utilisé'}), 400

        # Mettre à jour les champs utilisateur
        if 'prenom' in data:
            user.prenom = data['prenom']
        if 'name' in data:
            user.name = data['name']
        if 'email' in data:
            user.email = data['email']
        if 'role' in data and data['role'] in ['student', 'teacher', 'jury', 'admin', 'chef', 'chef de filiere']:
            user.role = data['role']
        if 'password' in data and data['password']:
            user.password_hash = generate_password_hash(data['password'])

        # Mettre à jour le profil étudiant si c'est un étudiant
        if user.role == 'student' and any(key in data for key in ['filiere', 'niveau', 'cin', 'cne', 'tel']):
            student = Student.query.filter_by(user_id=user_id).first()
            if student:
                if 'filiere' in data:
                    student.filiere = data['filiere']
                if 'niveau' in data:
                    student.niveau = data['niveau']
                if 'cin' in data:
                    student.cin = data['cin']
                if 'cne' in data:
                    student.cne = data['cne']
                if 'tel' in data:
                    student.tel = data['tel']

        user.updated_at = db.func.current_timestamp()
        db.session.commit()

        return jsonify({
            'message': 'Utilisateur mis à jour avec succès',
            'user': {
                'id': user.id,
                'prenom': user.prenom,
                'name': user.name,
                'email': user.email,
                'role': user.role
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@users_bp.route('/<int:user_id>', methods=['DELETE'])
@jwt_required()
@admin_only
def delete_user(user_id):
    """Supprime un utilisateur et toutes ses données liées (cascade)."""
    user = User.query.get_or_404(user_id)

    # JWT identity est une STRING
    current_user_id = int(get_jwt_identity())

    if user_id == current_user_id:
        return jsonify({
            'error': 'Vous ne pouvez pas supprimer votre propre compte'
        }), 400

    try:
        # 1. Supprimer les lectures d'annonces liées
        AnnouncementRead.query.filter_by(user_id=user_id).delete()
        
        # 2. Supprimer les notifications de défense liées
        DefenseNotification.query.filter_by(student_id=user_id).delete()
        
        # 3. Supprimer les sessions de coach oral liées
        OralCoachSession.query.filter_by(student_id=user_id).delete()
        
        # 4. Supprimer les évaluations données par l'utilisateur (si jury)
        Evaluation.query.filter_by(jury_id=user_id).delete()
        
        # 5. Supprimer les indisponibilités d'enseignant (si l'utilisateur est un enseignant/jury)
        TeacherUnavailability.query.filter_by(teacher_id=user_id).delete()
        
        # 6. Supprimer les jurys où l'utilisateur est membre
        Jury.query.filter_by(teacher_id=user_id).delete()
        
        # 7. Supprimer les blocages de salles créés par l'utilisateur
        SalleBlockage.query.filter_by(created_by=user_id).delete()
        
        # 8. Si l'utilisateur est un étudiant, supprimer son profil étudiant et les données liées
        student = Student.query.filter_by(user_id=user_id).first()
        if student:
            # Supprimer les soutenances de l'étudiant
            Soutenance.query.filter_by(student_id=user_id).delete()
            # Supprimer le profil étudiant
            db.session.delete(student)
        
        # 9. Supprimer les dossiers de soutenance liés (si étudiant)
        defense_files = StudentDefenseFile.query.filter_by(student_id=user_id).all()
        for df in defense_files:
            # Supprimer les soumissions de documents liées
            DocumentSubmission.query.filter_by(defense_file_id=df.id).delete()
            db.session.delete(df)

        db.session.delete(user)
        db.session.commit()
        return jsonify({
            'message': 'Utilisateur supprimé avec succès'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500



