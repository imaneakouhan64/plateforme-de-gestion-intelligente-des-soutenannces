# Seed de données réalistes pour démonstration / tests
# À exécuter : python seed_demo.py
import os
import hashlib
from datetime import date, time, datetime, timedelta
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app import create_app, db
from app.models import (
    User, Student, Salle, Soutenance, Rapport, Jury,
    DefenseCampaign, RequiredDocument, StudentDefenseFile,
    DocumentSubmission, DocumentVerification,
    EvaluationCriterion, Evaluation, EvaluationGrade,
)
from werkzeug.security import generate_password_hash

app = create_app()

STUDENTS = [
    # (prenom, name, email, cin, cne, tel, filiere, niveau, sujet)
    ("Salma", "Bennani", "salma.bennani@ensiasd.ac.ma", "AB123456", "2023001", "0600000001", "IA", "S5", "Détection de fraude par deep learning"),
    ("Yassine", "El Amrani", "yassine.elamrani@ensiasd.ac.ma", "CD234567", "2023002", "0600000002", "IA", "S5", "Système de recommandation e-learning"),
    ("Khadija", "Tazi", "khadija.tazi@ensiasd.ac.ma", "EF345678", "2023003", "0600000003", "SITCN", "M2", "Sécurisation des API REST"),
    ("Omar", "Chraibi", "omar.chraibi@ensiasd.ac.ma", "GH456789", "2023004", "0600000004", "SITCN", "M2", "Pipeline ETL pour données massives"),
    ("Imane", "El Fassi", "imane.elfassi@ensiasd.ac.ma", "IJ567890", "2023005", "0600000005", "Data Engineering", "M1", "Data warehouse décisionnel"),
    ("Rachid", "Moutawakil", "rachid.moutawakil@ensiasd.ac.ma", "KL678901", "2023006", "0600000006", "Master", "M2", "Optimisation de tournées logistiques"),
    ("Nadia", "Bouziane", "nadia.bouziane@ensiasd.ac.ma", "MN789012", "2023007", "0600000007", "IA", "S5", "Chatbot médical multilingue"),
    ("Mehdi", "Alaoui", "mehdi.alaoui@ensiasd.ac.ma", "OP890123", "2023008", "0600000008", "SITCN", "M2", "Monitoring IoT industriel"),
]

TEACHERS = [
    ("Amina", "El Kholy", "prof.elkholy@ensiasd.ac.ma", "IA, Machine Learning", "Doctorante en IA, 8 ans d'expérience en recherche"),
    ("Karim", "Benjelloun", "prof.benjelloun@ensiasd.ac.ma", "Réseaux, Sécurité", "Spécialiste cybersécurité, certifications CISSP"),
    ("Sara", "Idrissi", "prof.idrissi@ensiasd.ac.ma", "Bases de données, Cloud", "Experte cloud et architecture logicielle"),
]

def make_pdf(titre, auteur, contenu):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, 800, titre)
    c.setFont("Helvetica", 11)
    y = 770
    for para in contenu:
        for line in para.split("\n"):
            c.drawString(72, y, line[:95])
            y -= 14
        y -= 10
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(72, 60, f"Auteur: {auteur} - ENSIASD Taroudant")
    c.save()
    return buf.getvalue()

CONTENU_RAPPORT = [
    "Résumé : Ce mémoire présente la conception et la réalisation d'un système innovant "
    "dans le domaine de l'informatique. Le travail adopte une méthodologie rigoureuse "
    "comprenant l'analyse des besoins, la conception architecturale, l'implémentation "
    "et l'évaluation des performances.",
    "Introduction : La transformation numérique des organisations nécessite des solutions "
    "robustes, scalables et sécurisées. Ce projet s'inscrit dans cette dynamique en "
    "proposant une architecture moderne basée sur des technologies actuelles.",
    "Méthodologie : L'approche adoptée combine les méthodes agiles et le cycle en V. "
    "Les outils utilisés comprennent Python, Flask, React, des bases de données relationnelles "
    "et des API REST sécurisées par JWT.",
    "Réalisation et résultats : Le système implémenté permet de gérer l'ensemble du processus "
    "de bout en bout. Les tests montrent des performances satisfaisantes avec un temps de "
    "réponse moyen inférieur à 200ms et une couverture de tests de 85%.",
    "Conclusion et perspectives : Ce travail démontre la faisabilité de l'approche proposée. "
    "Les perspectives incluent l'intégration de l'intelligence artificielle, le déploiement "
    "en conteneurs et l'extension vers des architectures distribuées.",
    "Bibliographie : [1] Documentation officielle Flask. [2] RFC 7519 JWT. "
    "[3] Documentation React. [4] Ouvrages sur l'ingénierie logicielle.",
]

def upload_pdf(auteur_id, titre, filename, storage_dir):
    os.makedirs(storage_dir, exist_ok=True)
    path = os.path.join(storage_dir, filename)
    data = make_pdf(titre, "Etudiant ENSIASD", CONTENU_RAPPORT)
    with open(path, "wb") as f:
        f.write(data)
    h = hashlib.sha256(data).hexdigest()
    return path, h

with app.app_context():
    created = {"students": 0, "teachers": 0, "rapports": 0, "soutenances": 0,
               "campaign": 0, "files": 0, "criteria": 0, "evaluations": 0}

    # ---------- 1. Enseignants / jurys ----------
    teacher_ids = []
    for prenom, name, email, spec, bio in TEACHERS:
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(prenom=prenom, name=name, email=email,
                     password_hash=generate_password_hash("Teacher@123"),
                     role="teacher", specialite=spec, bio=bio)
            db.session.add(u)
            db.session.flush()
            created["teachers"] += 1
        else:
            u.specialite = spec
            u.bio = bio
        teacher_ids.append(u.id)

    # Jury supplémentaire (rôle jury dédié)
    jury_user = User.query.filter_by(email="jury@ensiasd.ac.ma").first()
    if jury_user:
        jury_user.specialite = "IA, Machine Learning"
        jury_user.bio = "Membre du jury ENSIASD, chercheur en intelligence artificielle"
        teacher_ids.append(jury_user.id)

    # ---------- 2. Étudiants + profils ----------
    storage_dir = os.path.join(os.getcwd(), "app", "uploads", "vault")
    student_user_ids = []
    for prenom, name, email, cin, cne, tel, filiere, niveau, sujet in STUDENTS:
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(prenom=prenom, name=name, email=email,
                     password_hash=generate_password_hash("Student@123"),
                     role="student")
            db.session.add(u)
            db.session.flush()
            created["students"] += 1
        prof = Student.query.get(u.id)
        if not prof:
            prof = Student(user_id=u.id, cin=cin, cne=cne, tel=tel,
                           filiere=filiere, niveau=niveau)
            db.session.add(prof)
        else:
            prof.cin, prof.cne, prof.tel, prof.filiere, prof.niveau = cin, cne, tel, filiere, niveau
        student_user_ids.append((u.id, sujet))

    # Compléter profils des étudiants existants sans filiere
    for u in User.query.filter_by(role="student").all():
        if u.student_profile and not u.student_profile.filiere:
            u.student_profile.filiere = "IA"
            u.student_profile.niveau = "S5"

    db.session.flush()

    # ---------- 3. Rapports (vrais PDF) ----------
    for uid, sujet in student_user_ids:
        if Rapport.query.filter_by(auteur_id=uid).first():
            continue
        fn = f"Rapport_{uid}_{sujet[:20].replace(' ', '_')}.pdf"
        path, h = upload_pdf(uid, sujet, fn, storage_dir)
        r = Rapport(auteur_id=uid, titre=sujet, filename=fn,
                    storage_path=path, status="approved",
                    sha256_hash=h, certified_at=datetime.utcnow())
        db.session.add(r)
        created["rapports"] += 1

    # ---------- 4. Salles (nettoyer les doublons "Salle Test") ----------
    test_salles = Salle.query.filter(Salle.name.like("Salle Test%")).all()
    for s in test_salles:
        db.session.delete(s)
    if not Salle.query.filter_by(name="Salle D - Master").first():
        db.session.add(Salle(name="Salle D - Master"))
    if not Salle.query.filter_by(name="Salle E - Data").first():
        db.session.add(Salle(name="Salle E - Data"))
    db.session.flush()
    salles = Salle.query.all()

    # ---------- 5. Soutenances + jurys ----------
    if Soutenance.query.count() == 0:
        slots = [
            (date.today() + timedelta(days=3), time(9, 0)),
            (date.today() + timedelta(days=3), time(9, 30)),
            (date.today() + timedelta(days=3), time(10, 0)),
            (date.today() + timedelta(days=4), time(9, 0)),
            (date.today() + timedelta(days=4), time(9, 30)),
            (date.today() + timedelta(days=4), time(10, 0)),
            (date.today() + timedelta(days=5), time(14, 0)),
            (date.today() + timedelta(days=5), time(14, 30)),
        ]
        rapports_by_author = {r.auteur_id: r for r in Rapport.query.all()}
        idx = 0
        for uid, sujet in student_user_ids:
            prof = Student.query.get(uid)
            if not prof:
                continue
            rapport = rapports_by_author.get(uid)
            d, h = slots[idx % len(slots)]
            s = Soutenance(student_id=uid, salle_id=salles[idx % len(salles)].id,
                           rapport_id=rapport.id if rapport else None,
                           date_soutenance=d, heure_debut=h, duree_minutes=20,
                           statut="planned")
            db.session.add(s)
            db.session.flush()
            # 3 jurys par soutenance
            db.session.add(Jury(soutenance_id=s.id, teacher_id=teacher_ids[0], role="president"))
            db.session.add(Jury(soutenance_id=s.id, teacher_id=teacher_ids[1], role="member"))
            db.session.add(Jury(soutenance_id=s.id, teacher_id=teacher_ids[2], role="member"))
            idx += 1
            created["soutenances"] += 1

    # ---------- 6. Critères d'évaluation ----------
    if EvaluationCriterion.query.count() == 0:
        for name, desc, maxs in [
            ("Qualité du rapport", "Structure, clarté, orthographe, bibliographie", 5),
            ("Présentation orale", "Aisance, clarté d'expression, respect du temps", 5),
            ("Maîtrise du sujet", "Profondeur technique, réponses aux questions", 5),
            ("Travail réalisé", "Pertinence, complexité, qualité des résultats", 5),
        ]:
            db.session.add(EvaluationCriterion(name=name, description=desc, max_score=maxs))
            created["criteria"] += 1

    # ---------- 7. Campagne Smart Defense File ----------
    camp = DefenseCampaign.query.filter_by(title="Soutenances PFE - Session Janvier 2026").first()
    if not camp:
        camp = DefenseCampaign(
            title="Soutenances PFE - Session Janvier 2026",
            description="Dépôt des dossiers de soutenance de stage/PFE pour la session de janvier 2026.",
            start_date=date.today() - timedelta(days=15),
            end_date=date.today() + timedelta(days=15),
            filieres=["IA", "SITCN", "Data Engineering", "Master"],
            semestres=["S5", "M1", "M2"],
            is_active=True,
            created_by=1,
        )
        db.session.add(camp)
        db.session.flush()
        created["campaign"] += 1

        required = [
            ("Attestation de stage (copie)", "Copie de l'attestation de stage délivrée par l'organisme d'accueil", "digital", 1),
            ("Convention de stage (original)", "Convention de stage originale signée par les trois parties", "physical", 2),
            ("Fiche d'appréciation de l'organisme", "Fiche d'évaluation remplie et signée par le maître de stage", "physical", 3),
            ("Rapport de stage PDF", "Version numérique du rapport, nommée Nom_Prenom_Filiere_Semestre.pdf", "digital", 4),
        ]
        req_docs = []
        for name, desc, dtype, order in required:
            rd = RequiredDocument(campaign_id=camp.id, name=name, description=desc,
                                  document_type=dtype, is_required=True, order=order)
            db.session.add(rd)
            req_docs.append(rd)
        db.session.flush()
    else:
        req_docs = RequiredDocument.query.filter_by(campaign_id=camp.id).order_by(RequiredDocument.order).all()

    # ---------- 8. Dossiers étudiants + soumissions ----------
    admin_id = User.query.filter_by(role="admin").first().id
    statuses_cycle = ["validated", "complete", "incomplete", "pending", "rejected"]
    for i, (uid, sujet) in enumerate(student_user_ids):
        if StudentDefenseFile.query.filter_by(campaign_id=camp.id, student_id=uid).first():
            continue
        sdf = StudentDefenseFile(campaign_id=camp.id, student_id=uid,
                                 status=statuses_cycle[i % len(statuses_cycle)])
        db.session.add(sdf)
        db.session.flush()
        created["files"] += 1

        prof = Student.query.get(uid)
        filiere = prof.filiere if prof else "IA"
        niveau = prof.niveau if prof else "S5"
        user = User.query.get(uid)

        # Documents digitaux : attestation + rapport PDF
        for rd in req_docs:
            if rd.document_type in ("digital", "both") and "PDF" in rd.name or "Attestation" in rd.name:
                fn = f"{user.name}_{user.prenom}_{filiere}_{niveau.replace(' ', '')}.pdf"
                path, h = upload_pdf(uid, rd.name, f"doc_{sdf.id}_{rd.id}.pdf", storage_dir)
                sub = DocumentSubmission(
                    defense_file_id=sdf.id, required_document_id=rd.id,
                    filename=fn, storage_path=path,
                    file_size=os.path.getsize(path), mime_type="application/pdf",
                    sha256_hash=h, naming_valid=True, uploaded_at=datetime.utcnow())
                db.session.add(sub)
                db.session.flush()
                # Vérification admin
                st = "approved" if i % 3 != 2 else ("needs_revision" if i % 3 == 2 else "pending")
                if i == 4:
                    st = "rejected"
                ver = DocumentVerification(
                    defense_file_id=sdf.id, submission_id=sub.id,
                    status=st, document_type="digital",
                    comment="Document conforme" if st == "approved" else ("Nom de fichier non conforme" if st == "needs_revision" else "Document illisible, merci de resoumettre" if st == "rejected" else None),
                    verified_by=admin_id if st != "pending" else None,
                    verified_at=datetime.utcnow() if st != "pending" else None)
                db.session.add(ver)

        # Documents physiques : marquer reçus pour les dossiers avancés
        for rd in req_docs:
            if rd.document_type in ("physical", "both"):
                st = "approved" if sdf.status in ("validated", "complete") else ("pending" if sdf.status == "pending" else None)
                if st:
                    db.session.add(DocumentVerification(
                        defense_file_id=sdf.id, submission_id=None,
                        status=st, document_type="physical",
                        comment="Document physique reçu au secrétariat" if st == "approved" else None,
                        verified_by=admin_id if st == "approved" else None,
                        verified_at=datetime.utcnow() if st == "approved" else None))

        # Statut cohérent
        if sdf.status == "validated":
            sdf.submitted_at = datetime.utcnow() - timedelta(days=10)
            sdf.validated_at = datetime.utcnow() - timedelta(days=2)
            sdf.validated_by = admin_id
        elif sdf.status == "complete":
            sdf.submitted_at = datetime.utcnow() - timedelta(days=5)
        elif sdf.status == "incomplete":
            sdf.submitted_at = datetime.utcnow() - timedelta(days=3)
        elif sdf.status == "rejected":
            sdf.submitted_at = datetime.utcnow() - timedelta(days=8)

    # ---------- 9. Évaluations jury ----------
    soutenances = Soutenance.query.filter(Soutenance.statut == "planned").all()
    jury_members = User.query.filter(User.role.in_(["jury", "teacher"])).all()
    criteria = EvaluationCriterion.query.all()
    for s in soutenances[:6]:
        if Evaluation.query.filter_by(soutenance_id=s.id).count() >= 2:
            continue
        for jm in jury_members[:2]:
            ev = Evaluation(soutenance_id=s.id, jury_id=jm.id, statut="completed",
                            final_note=0, global_comment="Soutenance globale satisfaisante, bonne maîtrise technique.")
            db.session.add(ev)
            db.session.flush()
            for cr in criteria:
                db.session.add(EvaluationGrade(
                    evaluation_id=ev.id, criterion_id=cr.id,
                    score=4.0 if cr.name != "Présentation orale" else 3.5,
                    comment="Bon niveau" if cr.name == "Présentation orale" else ""))
            ev.final_note = sum(g.score for g in ev.grades)
            created["evaluations"] += 1

    db.session.commit()
    print("SEED TERMINE :", created)
    print("Totaux -> students:", User.query.filter_by(role="student").count(),
          "| rapports:", Rapport.query.count(),
          "| soutenances:", Soutenance.query.count(),
          "| campagnes:", DefenseCampaign.query.count(),
          "| dossiers:", StudentDefenseFile.query.count(),
          "| evaluations:", Evaluation.query.count())
