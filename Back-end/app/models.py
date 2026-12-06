from datetime import datetime, time, date
from .extensions import db
from sqlalchemy import event


class Salle(db.Model):
    __tablename__ = 'salles'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(150), nullable=False)

    def __repr__(self):
        return f"<Salle {self.name}>"


class SalleBlockage(db.Model):
    """
    Indisponibilité déclarée d'une salle par l'administration.
    date NULL = salle indisponible en permanence.
    """
    __tablename__ = 'salle_blockages'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    salle_id = db.Column(db.Integer, db.ForeignKey('salles.id', ondelete='CASCADE'), nullable=False)
    date = db.Column(db.Date, nullable=True)
    motif = db.Column(db.String(255), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    salle = db.relationship('Salle', backref='blockages')


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    prenom = db.Column(db.String(150), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(200), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.String(50),
        nullable=False
    )
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, nullable=True)
    # Domaine d'expertise utilisé par le matching sémantique des jurys
    specialite = db.Column(db.String(255), nullable=True)
    bio = db.Column(db.Text, nullable=True)

    # Relation 1–1 avec Student
    student_profile = db.relationship(
        'Student',
        back_populates='user',
        uselist=False,
        cascade='all, delete-orphan'
    )





class Soutenance(db.Model):
    __tablename__ = 'soutenances'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # Champs directs
    student_id = db.Column(
        db.Integer,
        db.ForeignKey('students.user_id', ondelete='CASCADE'),
        nullable=False
    )
    salle_id = db.Column(
        db.Integer,
        db.ForeignKey('salles.id'),
        nullable=True
    )
    rapport_id = db.Column(db.Integer, db.ForeignKey('rapports.id'), nullable=True)
    rapport = db.relationship("Rapport", backref="soutenance", uselist=False)

    # Date et durée
    date_soutenance = db.Column(db.Date, nullable=False)
    heure_debut = db.Column(db.Time, nullable=False)
    duree_minutes = db.Column(db.Integer, default=15)

    # Statut
    statut = db.Column(
        db.Enum('planned', 'done', 'cancelled', 'postponed'),
        default='planned'
    )
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Statut de présence et validation
    student_present = db.Column(db.Boolean, nullable=True)  # True=présent, False=absent, None=non défini
    completed_at = db.Column(db.DateTime, nullable=True)  # Quand la soutenance a été marquée comme effectuée
    marked_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # Qui a marqué la soutenance comme effectuée

    # Relations ORM
    salle = db.relationship('Salle', backref='soutenances')
    student = db.relationship('Student', backref='soutenances')

    juries = db.relationship(
        'Jury',
        back_populates='soutenance',
        cascade='all, delete-orphan'
    )

    # Propriété pour récupérer l'utilisateur étudiant
    @property
    def etudiant(self):
        return self.student.user if self.student else None

    # Méthode pour récupérer la soutenance en dictionnaire
    def to_dict(self):
        return {
            "id": self.id,
            "date_debut": f"{self.date_soutenance} {self.heure_debut}",
            "duree_minutes": self.duree_minutes,
            "statut": self.statut,
            "student_present": self.student_present,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "salle": self.salle.name if self.salle else None,
            "jury": [
                {
                    "id": j.teacher.id,
                    "nom": f"{j.teacher.prenom} {j.teacher.name}",
                    "role": j.role
                }
                for j in self.juries
            ]
        }

    def __repr__(self):
        return f"<Soutenance {self.id} - {self.statut}>"

class Rapport(db.Model):
    __tablename__ = "rapports"

    id = db.Column(db.Integer, primary_key=True)
    auteur_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    titre = db.Column(db.String(255), nullable=True)
    filename = db.Column(db.String(200), nullable=False)
    storage_path = db.Column(db.String(300), nullable=False)
    status = db.Column(db.String(20), default="pending")
    # Empreinte SHA-256 certifiée par le SecureStorageVault (anti-fraude)
    sha256_hash = db.Column(db.String(64), nullable=True)
    certified_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    author = db.relationship("User", foreign_keys=[auteur_id])

    def to_dict(self):
        return {
            "id": self.id,
            "titre": self.titre,
            "filename": self.filename,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "storage_path": self.storage_path,
            "sha256_hash": self.sha256_hash
        }

class Jury(db.Model):
    __tablename__ = 'juries'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    soutenance_id = db.Column(db.Integer, db.ForeignKey('soutenances.id', ondelete='CASCADE'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role = db.Column(db.Enum('president', 'member', 'supervisor'), default='member')

    # Relations
    # Relation inverse vers Soutenance
    soutenance = db.relationship(
        'Soutenance',
        back_populates='juries'
    )
    teacher = db.relationship('User', backref='jury_assignments')

# Le statut 'done' n'est plus automatique : seule l'équipe jury/admin
# marque une soutenance comme effectuée via POST /api/soutenances/<id>/complete.
# Une soutenance planifiée reste 'planned' ("pas encore passée") jusqu'au marquage.

"""Asmae"""
from .extensions import db




class Student(db.Model):
    __tablename__ = "students"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True
    )

    cin = db.Column(db.String(20), nullable=False, unique=True)
    cne = db.Column(db.String(20), nullable=False, unique=True)
    tel = db.Column(db.String(20))
    filiere = db.Column(db.String(100))
    niveau = db.Column(db.String(50))


    # Relation inverse vers User
    user = db.relationship(
        "User",
        back_populates="student_profile"
    )

# --- JURY & EVALUATION EXTENSIONS ---

class Evaluation(db.Model):
    __tablename__ = 'evaluations'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    soutenance_id = db.Column(db.Integer, db.ForeignKey('soutenances.id', ondelete='CASCADE'), nullable=True)
    rapport_id = db.Column(db.Integer, db.ForeignKey('rapports.id'), nullable=True)
    jury_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    statut = db.Column(db.String(20), default='pending') # pending, completed
    final_note = db.Column(db.Float, nullable=True)
    global_comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    soutenance = db.relationship('Soutenance', backref='evaluations')
    jury = db.relationship('User', backref='evaluations_given')
    grades = db.relationship('EvaluationGrade', back_populates='evaluation', cascade='all, delete-orphan')
    
    # Helper property to get the rapport through soutenance or direct link
    @property
    def rapport(self):
        if self.rapport_id:
            return db.session.get(Rapport, self.rapport_id)
        return self.soutenance.rapport if self.soutenance else None

class EvaluationCriterion(db.Model):
    __tablename__ = 'evaluation_criteria'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    max_score = db.Column(db.Float, nullable=False)

class EvaluationGrade(db.Model):
    __tablename__ = 'evaluation_grades'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey('evaluations.id'), nullable=False)
    criterion_id = db.Column(db.Integer, db.ForeignKey('evaluation_criteria.id'), nullable=False)
    score = db.Column(db.Float)
    comment = db.Column(db.Text)

    evaluation = db.relationship('Evaluation', back_populates='grades')
    criterion = db.relationship('EvaluationCriterion')








class VerificationLog(db.Model):
    """
    Historique infalsifiable des audits d'intégrité du coffre-fort.
    Chaque vérification SHA-256 est tracée avec l'utilisateur et le résultat.
    """
    __tablename__ = 'verification_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    rapport_id = db.Column(db.Integer, db.ForeignKey('rapports.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    is_valid = db.Column(db.Boolean, nullable=False)
    expected_hash = db.Column(db.String(64), nullable=True)
    current_hash = db.Column(db.String(64), nullable=True)
    verified_at = db.Column(db.DateTime, default=datetime.utcnow)

    rapport = db.relationship('Rapport', backref='verification_logs')


class TeacherUnavailability(db.Model):
    """
    Indisponibilités déclarées des enseignants/jurys.
    Consommées par le solveur OR-Tools pour exclure les créneaux bloqués.
    """
    __tablename__ = 'teacher_unavailabilities'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    heure_debut = db.Column(db.Time, nullable=False)
    heure_fin = db.Column(db.Time, nullable=False)
    motif = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    teacher = db.relationship('User', backref='unavailabilities')


class DeliberationRecord(db.Model):
    """
    Registre officiel des délibérations de promotion validées.
    Conserve l'instantané des résultats pour audit et historique.
    """
    __tablename__ = 'deliberation_records'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    filiere = db.Column(db.String(100), nullable=True)
    niveau = db.Column(db.String(50), nullable=True)
    date_soutenance = db.Column(db.String(20), nullable=True)
    result_json = db.Column(db.Text, nullable=False)
    total_candidats = db.Column(db.Integer, default=0)
    moyenne_promotion = db.Column(db.Float, nullable=True)
    taux_reussite = db.Column(db.Float, nullable=True)
    validated_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class OralCoachSession(db.Model):
    """
    Historique des sessions du Coach de répétition orale (espace étudiant).
    Permet à l'étudiant de suivre ses progrès d'entraînement.
    """
    __tablename__ = 'oral_coach_sessions'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    title = db.Column(db.String(255), nullable=True)
    allocated_minutes = db.Column(db.Integer, nullable=True)
    total_words = db.Column(db.Integer, nullable=True)
    estimated_minutes = db.Column(db.Float, nullable=True)
    pacing_status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship('User', backref='oral_coach_sessions')


class Announcement(db.Model):
    """
    Annonces officielles publiées par l'administration.
    Peuvent cibler tous les utilisateurs ou des rôles spécifiques (student, jury, teacher).
    Possibilité d'attacher un fichier PDF (ex: planning hebdomadaire des soutenances).
    Possibilité de cibler par filière et/ou niveau pour les étudiants.
    """
    __tablename__ = 'announcements'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    attachment_path = db.Column(db.String(512), nullable=True)
    target_role = db.Column(db.String(20), nullable=True, default='all')
    target_filiere = db.Column(db.String(100), nullable=True)  # Filtrer par filière
    target_niveau = db.Column(db.String(50), nullable=True)    # Filtrer par niveau
    target_student_id = db.Column(db.Integer, nullable=True)  # Cibler un étudiant spécifique (ID user)
    target_user_id = db.Column(db.Integer, nullable=True)  # Cibler un utilisateur spécifique (jury, prof, etc.)
    is_active = db.Column(db.Boolean, default=True)
    published_at = db.Column(db.DateTime, default=datetime.utcnow)
    published_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    source = db.Column(db.String(20), default='admin')  # 'admin' ou 'system'
    system_type = db.Column(db.String(50), nullable=True)  # 'jury_absence', 'jury_change', 'soutenance_postponed', 'soutenance_manual'

    publisher = db.relationship('User', backref='announcements')
    reads = db.relationship('AnnouncementRead', backref='announcement', cascade='all, delete-orphan')


class AnnouncementRead(db.Model):
    """
    Suivi des lectures d'annonces par les utilisateurs.
    Permet de savoir quelles annonces ont été lues par quels utilisateurs.
    """
    __tablename__ = 'announcement_reads'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    announcement_id = db.Column(db.Integer, db.ForeignKey('announcements.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    read_at = db.Column(db.DateTime, default=datetime.utcnow)
    dismissed = db.Column(db.Boolean, default=False)  # Étudiant a masqué cette annonce

    # Relations
    user = db.relationship('User', backref='announcement_reads')

    def __repr__(self):
        return f"<AnnouncementRead ann_id={self.announcement_id} user_id={self.user_id}>"


class PlagiatAnalysis(db.Model):
    __tablename__ = 'plagiat_analyses'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    rapport_id = db.Column(db.Integer, db.ForeignKey('rapports.id'), nullable=False)
    similarity_score = db.Column(db.Float, default=0.0)
    originality_score = db.Column(db.Float, default=100.0)
    risk_level = db.Column(db.String(50), default='none')  # none, low, medium, high
    
    total_matches = db.Column(db.Integer, default=0)
    sources_count = db.Column(db.Integer, default=0)
    
    status = db.Column(db.String(50), default='pending')  # pending, processing, completed, error
    error_message = db.Column(db.Text, nullable=True)
    
    analyzed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Métriques détaillées
    ai_score = db.Column(db.Float, default=0.0)
    chunks_analyzed = db.Column(db.Integer, default=0)
    chunks_with_matches = db.Column(db.Integer, default=0)
    

    # Statistiques du texte
    word_count = db.Column(db.Integer, default=0)
    unique_words = db.Column(db.Integer, default=0)
    readability_score = db.Column(db.Float, default=0.0)
    detection_time = db.Column(db.Float, default=0.0)
    character_count = db.Column(db.Integer, default=0)
    paragraph_count = db.Column(db.Integer, default=0)

    # Relations
    matches = db.relationship('PlagiatMatch', backref='analysis', cascade='all, delete-orphan')
    rapport = db.relationship('Rapport', backref=db.backref('plagiat_analysis', uselist=False))

    def __repr__(self):
        return f"<PlagiatAnalysis {self.id} for Rapport {self.rapport_id}>"

class PlagiatMatch(db.Model):
    __tablename__ = 'plagiat_matches'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    analysis_id = db.Column(db.Integer, db.ForeignKey('plagiat_analyses.id'), nullable=False)

    # Contenu matché
    text = db.Column(db.Text)  # Le texte du rapport qui a matché
    matched_text = db.Column(db.Text)  # Le texte trouvé ailleurs (source)
    original_text = db.Column(db.Text) # Contexte original si disponible

    # Source
    source_url = db.Column(db.String(500))
    source = db.Column(db.String(100), default='web')  # web, database, etc.

    # Scores
    similarity = db.Column(db.Float)  # Pourcentage de similarité pour ce match
    score = db.Column(db.Float)       # Score brut si applicable

    # Localisation
    page = db.Column(db.Integer)
    chunk_index = db.Column(db.Integer)

    def __repr__(self):
        return f"<PlagiatMatch {self.id} {self.similarity}%>"


# --- SMART DEFENSE FILE SYSTEM ---

class DefenseCampaign(db.Model):
    """
    Campagne de dépôt des dossiers de soutenance de stage.
    Définie par l'administration pour une période donnée.
    """
    __tablename__ = 'defense_campaigns'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)

    # Période de dépôt
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)

    # Filières et semestres concernés
    filieres = db.Column(db.JSON, nullable=True)  # ['IA', 'GL', 'SE', ...]
    semestres = db.Column(db.JSON, nullable=True)  # ['S3', 'S5']

    # Statut
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Relations
    creator = db.relationship('User', backref='defense_campaigns')
    required_documents = db.relationship('RequiredDocument', backref='campaign', cascade='all, delete-orphan')
    student_files = db.relationship('StudentDefenseFile', backref='campaign', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<DefenseCampaign {self.title}>"


class RequiredDocument(db.Model):
    """
    Définition des documents obligatoires pour une campagne de soutenance.
    """
    __tablename__ = 'required_documents'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('defense_campaigns.id', ondelete='CASCADE'), nullable=False)

    name = db.Column(db.String(200), nullable=False)  # ex: "Attestation de stage"
    description = db.Column(db.Text, nullable=True)
    document_type = db.Column(
        db.Enum('digital', 'physical', 'both'),
        nullable=False,
        default='both'
    )  # digital = upload fichier, physical = remise papier, both = les deux
    is_required = db.Column(db.Boolean, default=True)
    order = db.Column(db.Integer, default=0)  # Ordre d'affichage

    def __repr__(self):
        return f"<RequiredDocument {self.name}>"


class StudentDefenseFile(db.Model):
    """
    Dossier de soutenance d'un étudiant pour une campagne donnée.
    Contient le statut global et les fichiers déposés.
    """
    __tablename__ = 'student_defense_files'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('defense_campaigns.id', ondelete='CASCADE'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    # Statut global du dossier
    status = db.Column(
        db.Enum('pending', 'incomplete', 'complete', 'validated', 'rejected'),
        default='pending'
    )

    # Informations de soumission
    submitted_at = db.Column(db.DateTime, nullable=True)
    validated_at = db.Column(db.DateTime, nullable=True)
    validated_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Relations
    student = db.relationship('User', foreign_keys=[student_id], backref='defense_files')
    validator = db.relationship('User', foreign_keys=[validated_by])
    document_submissions = db.relationship('DocumentSubmission', backref='defense_file', cascade='all, delete-orphan')
    verifications = db.relationship('DocumentVerification', backref='defense_file', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<StudentDefenseFile student_id={self.student_id} status={self.status}>"

    def to_dict(self):
        # Compteurs cohérents basés sur les documents requis de la campagne :
        # - document_count : nb de documents requis ayant au moins une soumission
        # - verified_count : nb de documents requis approuvés (numérique ou physique)
        required_docs = RequiredDocument.query.filter_by(campaign_id=self.campaign_id).all()
        submissions_by_req = {}
        for sub in self.document_submissions:
            submissions_by_req.setdefault(sub.required_document_id, []).append(sub)

        document_count = 0
        verified_count = 0
        for req_doc in required_docs:
            subs = submissions_by_req.get(req_doc.id, [])
            if subs:
                document_count += 1
                if any(s.verification and s.verification.status == 'approved' for s in subs):
                    verified_count += 1
            else:
                # Document physique : vérification administrative sans soumission
                phys = next(
                    (v for v in self.verifications
                     if v.required_document_id == req_doc.id and v.submission_id is None),
                    None
                )
                if phys and phys.status == 'approved':
                    verified_count += 1

        has_content = document_count > 0 or verified_count > 0
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "student_id": self.student_id,
            "student_name": f"{self.student.prenom} {self.student.name}" if self.student else None,
            "status": self.status,
            "submitted_at": self.submitted_at.isoformat() if (self.submitted_at and has_content) else None,
            "validated_at": self.validated_at.isoformat() if self.validated_at else None,
            "document_count": document_count,
            "verified_count": verified_count,
            "required_count": len(required_docs)
        }


class DocumentSubmission(db.Model):
    """
    Fichier numérique déposé par un étudiant pour un document requis.
    """
    __tablename__ = 'document_submissions'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    defense_file_id = db.Column(db.Integer, db.ForeignKey('student_defense_files.id', ondelete='CASCADE'), nullable=False)
    required_document_id = db.Column(db.Integer, db.ForeignKey('required_documents.id', ondelete='CASCADE'), nullable=False)

    # Fichier
    filename = db.Column(db.String(255), nullable=False)
    storage_path = db.Column(db.String(512), nullable=False)
    file_size = db.Column(db.Integer, nullable=True)  # Taille en octets
    mime_type = db.Column(db.String(100), nullable=True)
    # Empreinte SHA-256 pour vérification d'intégrité du fichier stocké
    sha256_hash = db.Column(db.String(64), nullable=True)

    # Validation du nommage (pour les PDFs)
    naming_valid = db.Column(db.Boolean, nullable=True)
    naming_error = db.Column(db.String(255), nullable=True)

    # Lot de dépôt (identifie les fichiers issus d'un même ZIP)
    batch_id = db.Column(db.String(64), nullable=True)

    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relations
    required_document = db.relationship('RequiredDocument')
    verification = db.relationship('DocumentVerification', backref='submission', uselist=False, cascade='all, delete-orphan')

    def __repr__(self):
        return f"<DocumentSubmission {self.filename}>"


class DocumentVerification(db.Model):
    """
    Vérification d'un document par l'administration.
    Peut concerner un fichier numérique ou un document physique.
    """
    __tablename__ = 'document_verifications'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    defense_file_id = db.Column(db.Integer, db.ForeignKey('student_defense_files.id', ondelete='CASCADE'), nullable=False)
    submission_id = db.Column(db.Integer, db.ForeignKey('document_submissions.id', ondelete='CASCADE'), nullable=True)
    # Document requis concerné (utilisé notamment pour les vérifications de documents physiques sans soumission)
    required_document_id = db.Column(db.Integer, db.ForeignKey('required_documents.id', ondelete='SET NULL'), nullable=True)

    # Statut de vérification
    status = db.Column(
        db.Enum('pending', 'approved', 'rejected', 'needs_revision'),
        default='pending'
    )

    # Type de document vérifié
    document_type = db.Column(
        db.Enum('digital', 'physical'),
        nullable=False
    )

    # Commentaires de l'administrateur
    comment = db.Column(db.Text, nullable=True)

    # Qui a vérifié et quand
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)

    # Relations
    verifier = db.relationship('User', backref='document_verifications')

    def __repr__(self):
        return f"<DocumentVerification {self.status}>"


class DefenseNotification(db.Model):
    """
    Notifications envoyées aux étudiants concernant leur dossier de soutenance.
    """
    __tablename__ = 'defense_notifications'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # Nullable : les notifications peuvent concerner un dossier de soutenance
    # ou être des notifications générales (ex: annonces officielles)
    defense_file_id = db.Column(db.Integer, db.ForeignKey('student_defense_files.id', ondelete='CASCADE'), nullable=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)

    # Contenu
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(
        db.Enum('missing_document', 'document_rejected', 'file_validated', 'reminder', 'info'),
        default='info'
    )

    # Statut de lecture
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relations
    student = db.relationship('User', backref='defense_notifications')

    def __repr__(self):
        return f"<DefenseNotification {self.title}>"


class AsyncTask(db.Model):
    """
    Persistance des tâches asynchrones (CoPilot IA, analyses longues).
    Permet de retrouver le résultat même après un redémarrage du serveur.
    """
    __tablename__ = 'async_tasks'

    task_id = db.Column(db.String(32), primary_key=True)
    status = db.Column(db.String(20), default='pending')  # pending, processing, completed, error
    result_json = db.Column(db.Text, nullable=True)
    error = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    finished_at = db.Column(db.DateTime, nullable=True)


class AIConversation(db.Model):
    """
    Conversation de l'assistant IA unifié (style ChatGPT).
    Chaque utilisateur possède ses propres conversations, isolées les unes des autres.
    """
    __tablename__ = 'ai_conversations'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, default='Nouvelle conversation')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = db.relationship(
        'AIMessage', backref='conversation', lazy='dynamic',
        cascade='all, delete-orphan', order_by='AIMessage.created_at'
    )
    user = db.relationship('User', backref='ai_conversations')

    def __repr__(self):
        return f"<AIConversation {self.id} user={self.user_id}>"


class AIMessage(db.Model):
    """
    Message d'une conversation IA : role 'user' ou 'assistant'.
    """
    __tablename__ = 'ai_messages'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('ai_conversations.id', ondelete='CASCADE'), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)  # 'user' | 'assistant'
    content = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(50), nullable=True)  # 'llm', 'local', 'file_analysis', etc.
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
