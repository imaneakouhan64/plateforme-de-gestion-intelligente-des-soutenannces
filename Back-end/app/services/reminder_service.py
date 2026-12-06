"""
Service de rappels automatiques pour les étudiants.
Envoie des emails automatiques avant la date limite de dépôt de dossier.
"""
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta, date
from flask import current_app
from ..models import db, User, Student, Soutenance, Rapport, DefenseCampaign, StudentDefenseFile, RequiredDocument, DocumentSubmission, DocumentVerification, DefenseNotification
from .email_service import send_announcement_email, _recipient
import logging

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def check_and_send_reminders(app):
    """
    Vérifie tous les étudiants et envoie des rappels automatiques.
    S'exécute quotidiennement via APScheduler.
    """
    with app.app_context():
        today = datetime.utcnow().date()

        # Récupérer tous les étudiants avec une soutenance planifiée
        soutenances = Soutenance.query.filter_by(statut='planned').all()

        for soutenance in soutenances:
            student = soutenance.student
            if not student or not student.user:
                continue

            # Calculer le nombre de jours avant la soutenance
            days_until_soutenance = (soutenance.date_soutenance - today).days

            # Vérifier si l'étudiant a déjà déposé son rapport
            has_rapport = Rapport.query.filter_by(auteur_id=student.user_id).first() is not None

            # Envoyer rappel 3 jours avant
            if days_until_soutenance == 3 and not has_rapport:
                send_reminder_email(student.user, soutenance, 3)

            # Envoyer rappel 1 jour avant
            if days_until_soutenance == 1 and not has_rapport:
                send_reminder_email(student.user, soutenance, 1)

            # Envoyer rappel le jour J
            if days_until_soutenance == 0 and not has_rapport:
                send_reminder_email(student.user, soutenance, 0)

        # Vérifier les dossiers de défense incomplets avant la date limite
        check_incomplete_defense_files(app, today)


def send_reminder_email(user, soutenance, days_remaining):
    """
    Envoie un email de rappel à un étudiant.

    Args:
        user: Objet User (étudiant)
        soutenance: Objet Soutenance
        days_remaining: Nombre de jours restants (0 = jour J)
    """
    try:
        # Vérifier que les credentials SMTP sont configurés
        if not current_app.config.get('MAIL_USERNAME'):
            logger.warning("MAIL_USERNAME non configuré - email de rappel non envoyé")
            return False

        # Déterminer le sujet et le message selon le nombre de jours
        if days_remaining == 0:
            subject = f"[ENSIASD] URGENT : Dépôt de dossier PFE aujourd'hui"
            urgency = "URGENT"
            message = f"Ceci est un rappel URGENT. Votre soutenance est prévue AUJOURD'HUI."
        elif days_remaining == 1:
            subject = f"[ENSIASD] Rappel : Dépôt de dossier PFE demain"
            urgency = "IMPORTANT"
            message = f"Il vous reste 1 jour pour déposer votre dossier PFE."
        else:
            subject = f"[ENSIASD] Rappel : Dépôt de dossier PFE dans {days_remaining} jours"
            urgency = "RAPPEL"
            message = f"Il vous reste {days_remaining} jours pour déposer votre dossier PFE."

        # Template HTML professionnel
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Rappel Dépôt PFE ENSIASD</title>
        </head>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">

            <!-- Header -->
            <div style="background: linear-gradient(135deg, #DC2626 0%, #991B1B 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                <h1 style="margin: 0; font-size: 24px; font-weight: 600;">🎓 ENSIASD</h1>
                <p style="margin: 5px 0 0 0; opacity: 0.9; font-size: 14px;">Gestion des Soutenances</p>
            </div>

            <!-- Content -->
            <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e5e7eb; border-top: none;">

                <h2 style="color: #1f2937; margin-top: 0; font-size: 20px;">⚠️ {urgency} : Rappel de dépôt</h2>

                <div style="background: white; padding: 20px; border-radius: 8px; border-left: 4px solid #DC2626; margin: 20px 0;">
                    <p style="margin: 0 0 10px 0; color: #4b5563;">Bonjour <strong>{user.prenom} {user.name}</strong>,</p>
                    <p style="margin: 0 0 15px 0; color: #4b5563; line-height: 1.8;">{message}</p>

                    <div style="background: #fef3c7; padding: 15px; border-radius: 8px; border-left: 4px solid #f59e0b; margin: 15px 0;">
                        <p style="margin: 0; color: #92400e; font-size: 14px;">
                            <strong>📅 Date de soutenance :</strong> {soutenance.date_soutenance.strftime('%d/%m/%Y')}<br>
                            <strong>⏰ Heure :</strong> {soutenance.heure_debut.strftime('%H:%M')}<br>
                            <strong>📍 Salle :</strong> {soutenance.salle.name if soutenance.salle else 'À confirmer'}
                        </p>
                    </div>

                    <p style="margin: 15px 0 0 0; color: #4b5563;">
                        <strong>Action requise :</strong> Déposez votre dossier complet (rapport PDF, présentation, etc.) sur la plateforme avant la date limite.
                    </p>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="http://localhost:3039/student/upload" style="display: inline-block; background: #DC2626; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px;">
                        Déposer mon dossier maintenant
                    </a>
                </div>

            </div>

            <!-- Footer -->
            <div style="text-align: center; padding: 20px; color: #6b7280; font-size: 12px;">
                <p style="margin: 5px 0;">
                    Cet email a été envoyé automatiquement par le système ENSIASD.
                </p>
                <p style="margin: 5px 0;">
                    © 2026 ENSIASD - Université Ibn Zohr Agadir
                </p>
            </div>

        </body>
        </html>
        """

        # Créer le message
        from flask_mail import Message
        msg = Message(
            subject=subject,
            recipients=[_recipient(user.email)],
            html=html_body
        )

        # Envoyer l'email
        mail = current_app.mail
        mail.send(msg)

        logger.info(f"Email de rappel envoyé à {user.email} pour soutenance {soutenance.id} ({days_remaining} jours restants)")
        return True

    except Exception as e:
        logger.error(f"Erreur lors de l'envoi de l'email de rappel à {user.email}: {str(e)}")
        return False


def init_scheduler(app):
    """
    Initialise et démarre le scheduler APScheduler.
    À appeler dans create_app().
    """
    # Ajouter la tâche planifiée - vérification quotidienne à 8h du matin
    scheduler.add_job(
        func=lambda: check_and_send_reminders(app),
        trigger='cron',
        hour=8,
        minute=0,
        id='daily_reminder_check',
        name='Vérification quotidienne des rappels de dépôt',
        replace_existing=True
    )

    # Démarrer le scheduler si pas déjà démarré
    if not scheduler.running:
        scheduler.start()
        app.logger.info("Scheduler APScheduler démarré - Rappels automatiques activés")

    return scheduler


def get_missing_documents(defense_file):
    """
    Retourne la liste des documents manquants pour un dossier de défense.
    """
    required_docs = RequiredDocument.query.filter_by(campaign_id=defense_file.campaign_id).all()
    missing_docs = []

    for req_doc in required_docs:
        # Vérifier si le document a été déposé (numérique ou physique)
        submission = DocumentSubmission.query.filter_by(
            defense_file_id=defense_file.id,
            required_document_id=req_doc.id
        ).first()

        if not submission:
            # Vérifier si document physique a été traité
            physical_verification = DocumentVerification.query.filter_by(
                defense_file_id=defense_file.id,
                required_document_id=req_doc.id,
                submission_id=None
            ).first()

            if not physical_verification or physical_verification.status != 'approved':
                missing_docs.append({
                    'id': req_doc.id,
                    'name': req_doc.name,
                    'type': req_doc.document_type,
                    'description': req_doc.description
                })
        else:
            # Vérifier si la soumission a été approuvée
            verification = DocumentVerification.query.filter_by(submission_id=submission.id).first()
            if not verification or verification.status != 'approved':
                missing_docs.append({
                    'id': req_doc.id,
                    'name': req_doc.name,
                    'type': req_doc.document_type,
                    'description': req_doc.description,
                    'status': verification.status if verification else 'pending'
                })

    return missing_docs


def send_missing_documents_email(user, defense_file, campaign, missing_docs, days_remaining):
    """
    Envoie un email pour notifier les documents manquants.
    """
    try:
        if not current_app.config.get('MAIL_USERNAME'):
            logger.warning("MAIL_USERNAME non configuré - email non envoyé")
            return False

        # Déterminer le sujet et le message selon le nombre de jours
        if days_remaining == 0:
            subject = f"[ENSIASD] URGENT : Documents manquants - Date limite aujourd'hui"
            urgency = "URGENT"
        elif days_remaining == 1:
            subject = f"[ENSIASD] Rappel : Documents manquants - Date limite demain"
            urgency = "IMPORTANT"
        else:
            subject = f"[ENSIASD] Rappel : Documents manquants - Date limite dans {days_remaining} jours"
            urgency = "RAPPEL"

        # Créer la liste des documents manquants
        docs_list_html = ""
        for doc in missing_docs:
            status_text = ""
            if doc.get('status') == 'rejected':
                status_text = " <span style='color: #dc2626; font-size: 12px;'>(Rejeté - à corriger)</span>"
            elif doc.get('status') == 'pending':
                status_text = " <span style='color: #f59e0b; font-size: 12px;'>(En attente de validation)</span>"

            docs_list_html += f"""
            <li style="margin: 8px 0; padding: 10px; background: #fef3c7; border-radius: 6px; border-left: 3px solid #f59e0b;">
                <strong>{doc['name']}</strong>{status_text}
                <br>
                <span style="color: #6b7280; font-size: 13px;">{doc.get('description', '')}</span>
            </li>
            """

        # Template HTML professionnel
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Documents Manquants ENSIASD</title>
        </head>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">

            <!-- Header -->
            <div style="background: linear-gradient(135deg, #DC2626 0%, #991B1B 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                <h1 style="margin: 0; font-size: 24px; font-weight: 600;">🎓 ENSIASD</h1>
                <p style="margin: 5px 0 0 0; opacity: 0.9; font-size: 14px;">Gestion des Soutenances</p>
            </div>

            <!-- Content -->
            <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e5e7eb; border-top: none;">

                <h2 style="color: #1f2937; margin-top: 0; font-size: 20px;">⚠️ {urgency} : Documents manquants</h2>

                <div style="background: white; padding: 20px; border-radius: 8px; border-left: 4px solid #DC2626; margin: 20px 0;">
                    <p style="margin: 0 0 10px 0; color: #4b5563;">Bonjour <strong>{user.prenom} {user.name}</strong>,</p>
                    <p style="margin: 0 0 15px 0; color: #4b5563; line-height: 1.8;">
                        Votre dossier de soutenance pour la campagne <strong>{campaign.title}</strong> est incomplet.
                        {f'Il vous reste {days_remaining} jour(s) avant la date limite.' if days_remaining > 0 else 'La date limite est aujourd\'hui !'}
                    </p>

                    <div style="background: #fee2e2; padding: 15px; border-radius: 8px; border-left: 4px solid #dc2626; margin: 15px 0;">
                        <p style="margin: 0; color: #7f1d1d; font-weight: 600;">
                            📅 Date limite de dépôt : {campaign.end_date.strftime('%d/%m/%Y')}
                        </p>
                    </div>
                </div>

                <div style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #e5e7eb; margin: 20px 0;">
                    <h3 style="margin: 0 0 15px 0; color: #1f2937; font-size: 16px;">📋 Documents manquants ou à corriger :</h3>
                    <ul style="margin: 0; padding-left: 20px; color: #4b5563;">
                        {docs_list_html}
                    </ul>
                </div>

                <div style="background: #fef3c7; padding: 15px; border-radius: 8px; border-left: 4px solid #f59e0b; margin: 20px 0;">
                    <p style="margin: 0; color: #92400e; font-size: 14px;">
                        <strong>⚠️ Action requise :</strong> Déposez ou corrigez les documents manquants sur la plateforme avant la date limite. Tout dossier incomplet ne sera pas accepté pour la soutenance.
                    </p>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="http://localhost:3039/student/defense-file" style="display: inline-block; background: #DC2626; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px;">
                        Compléter mon dossier maintenant
                    </a>
                </div>

            </div>

            <!-- Footer -->
            <div style="text-align: center; padding: 20px; color: #6b7280; font-size: 12px;">
                <p style="margin: 5px 0;">
                    Cet email a été envoyé automatiquement par le système ENSIASD.
                </p>
                <p style="margin: 5px 0;">
                    © 2026 ENSIASD - Université Ibn Zohr Agadir
                </p>
            </div>

        </body>
        </html>
        """

        # Créer le message
        from flask_mail import Message
        msg = Message(
            subject=subject,
            recipients=[_recipient(user.email)],
            html=html_body
        )

        # Envoyer l'email
        mail = current_app.mail
        mail.send(msg)

        logger.info(f"Email documents manquants envoyé à {user.email} pour campagne {campaign.id} ({days_remaining} jours restants)")
        return True

    except Exception as e:
        logger.error(f"Erreur lors de l'envoi de l'email documents manquants à {user.email}: {str(e)}")
        return False


def check_incomplete_defense_files(app, today):
    """
    Vérifie les dossiers de défense incomplets et envoie des rappels
    avant la date limite de dépôt.
    """
    try:
        # Récupérer toutes les campagnes actives
        campaigns = DefenseCampaign.query.filter_by(is_active=True).all()

        for campaign in campaigns:
            # Calculer le nombre de jours avant la date limite
            days_until_deadline = (campaign.end_date - today).days

            # Envoyer rappels 3 jours, 1 jour et jour J avant la date limite
            if days_until_deadline in [3, 1, 0]:
                # Récupérer tous les dossiers pour cette campagne
                defense_files = StudentDefenseFile.query.filter_by(campaign_id=campaign.id).all()

                for defense_file in defense_files:
                    # Ignorer les dossiers déjà validés ou rejetés
                    if defense_file.status in ['validated', 'rejected']:
                        continue

                    # Vérifier les documents manquants
                    missing_docs = get_missing_documents(defense_file)

                    # Si des documents sont manquants, envoyer un rappel
                    if missing_docs:
                        student = defense_file.student
                        if student and student.email:
                            # Envoyer email
                            send_missing_documents_email(student, defense_file, campaign, missing_docs, days_until_deadline)

                            # Créer notification in-app
                            try:
                                docs_names = ", ".join([doc['name'] for doc in missing_docs[:3]])
                                if len(missing_docs) > 3:
                                    docs_names += f" et {len(missing_docs) - 3} autre(s)"

                                notification = DefenseNotification(
                                    defense_file_id=defense_file.id,
                                    student_id=student.id,
                                    title=f"Documents manquants - {days_until_deadline} jour(s) restant(s)",
                                    message=f"Votre dossier pour '{campaign.title}' est incomplet. Documents manquants : {docs_names}. Date limite : {campaign.end_date.strftime('%d/%m/%Y')}",
                                    notification_type='missing_document',
                                    is_read=False
                                )
                                db.session.add(notification)
                                db.session.commit()
                            except Exception as notif_err:
                                logger.error(f"Erreur création notification documents manquants: {notif_err}")
                                db.session.rollback()

        logger.info(f"Vérification dossiers incomplets terminée pour {len(campaigns)} campagne(s)")

    except Exception as e:
        logger.error(f"Erreur lors de la vérification des dossiers incomplets: {str(e)}")
