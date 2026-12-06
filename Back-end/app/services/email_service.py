"""
Service d'envoi d'emails pour les notifications.
Utilise Flask-Mail pour envoyer des emails professionnels.
"""
from flask_mail import Message
from flask import current_app
import logging
import os
import time

logger = logging.getLogger(__name__)


def _recipient(email):
    """En test, MAIL_TEST_RECIPIENT redirige tous les emails vers une seule boîte."""
    return os.environ.get('MAIL_TEST_RECIPIENT') or email


def send_announcement_email(user, announcement):
    """
    Envoie un email de notification pour une annonce.

    Args:
        user: Objet User (destinataire)
        announcement: Objet Announcement (annonce à notifier)

    Returns:
        bool: True si l'email a été envoyé avec succès, False sinon
    """
    try:
        # Vérifier que les credentials SMTP sont configurés
        if not current_app.config.get('MAIL_USERNAME'):
            logger.warning("MAIL_USERNAME non configuré - email non envoyé")
            return False

        # Créer le message email
        subject = f"[ENSIASD] {announcement.title}"
        recipients = [_recipient(user.email)]

        # Template HTML professionnel
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Nouvelle Annonce ENSIASD</title>
        </head>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">

            <!-- Header -->
            <div style="background: linear-gradient(135deg, #2563EB 0%, #1E40AF 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                <h1 style="margin: 0; font-size: 24px; font-weight: 600;">🎓 ENSIASD</h1>
                <p style="margin: 5px 0 0 0; opacity: 0.9; font-size: 14px;">Gestion des Soutenances</p>
            </div>

            <!-- Content -->
            <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e5e7eb; border-top: none;">

                <h2 style="color: #1f2937; margin-top: 0; font-size: 20px;">📢 Nouvelle Annonce</h2>

                <div style="background: white; padding: 20px; border-radius: 8px; border-left: 4px solid #2563EB; margin: 20px 0;">
                    <h3 style="margin: 0 0 10px 0; color: #1f2937; font-size: 18px;">{announcement.title}</h3>
                    <p style="margin: 0; color: #4b5563; line-height: 1.8; white-space: pre-wrap;">{announcement.content}</p>
                </div>

                <div style="background: #fef3c7; padding: 15px; border-radius: 8px; border-left: 4px solid #f59e0b; margin: 20px 0;">
                    <p style="margin: 0; color: #92400e; font-size: 14px;">
                        <strong>⚠️ Important :</strong> Connectez-vous à l'application pour voir les détails complets et télécharger les pièces jointes.
                    </p>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="http://localhost:3039/student/dashboard" style="display: inline-block; background: #2563EB; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px;">
                        Accéder à l'application
                    </a>
                </div>

            </div>

            <!-- Footer -->
            <div style="text-align: center; padding: 20px; color: #6b7280; font-size: 12px;">
                <p style="margin: 5px 0;">
                    Bonjour <strong>{user.prenom} {user.name}</strong>,
                </p>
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
        msg = Message(
            subject=subject,
            recipients=recipients,
            html=html_body
        )

        # Envoyer l'email avec une tentative de retry sur erreur transitoire
        mail = current_app.mail
        last_error = None
        for attempt in range(2):  # 1 essai + 1 retry
            try:
                mail.send(msg)
                logger.info(f"Email envoyé avec succès à {user.email} pour l'annonce {getattr(announcement, 'id', '?')}")
                return True
            except Exception as send_err:
                last_error = send_err
                logger.warning(f"Tentative {attempt + 1}/2 échouée pour {user.email}: {send_err}")
                if attempt == 0:
                    time.sleep(2)  # Pause avant retry sur erreur transitoire

        logger.error(f"Erreur lors de l'envoi de l'email à {user.email} après retry: {last_error}")
        return False

    except Exception as e:
        logger.error(f"Erreur lors de l'envoi de l'email à {user.email}: {str(e)}")
        return False


def send_announcement_email_to_users(users, announcement):
    """
    Envoie des emails de notification pour une annonce à plusieurs utilisateurs.

    Args:
        users: Liste d'objets User (destinataires)
        announcement: Objet Announcement (annonce à notifier)

    Returns:
        dict: {'sent': int, 'failed': int, 'total': int}
    """
    results = {'sent': 0, 'failed': 0, 'total': len(users)}

    for user in users:
        if send_announcement_email(user, announcement):
            results['sent'] += 1
        else:
            results['failed'] += 1

    logger.info(f"Emails envoyés: {results['sent']}/{results['total']} réussis, {results['failed']} échoués")
    return results


def send_absence_email(user, soutenance):
    """
    Envoie un email de notification pour une absence à une soutenance.

    Args:
        user: Objet User (étudiant absent)
        soutenance: Objet Soutenance (soutenance manquée)

    Returns:
        bool: True si l'email a été envoyé avec succès, False sinon
    """
    try:
        # Vérifier que les credentials SMTP sont configurés
        if not current_app.config.get('MAIL_USERNAME'):
            logger.warning("MAIL_USERNAME non configuré - email non envoyé")
            return False

        # Créer le message email
        subject = f"[ENSIASD] Absence à votre soutenance - Action requise"
        recipients = [_recipient(user.email)]

        # Template HTML professionnel
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Absence à la Soutenance ENSIASD</title>
        </head>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">

            <!-- Header -->
            <div style="background: linear-gradient(135deg, #DC2626 0%, #991B1B 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                <h1 style="margin: 0; font-size: 24px; font-weight: 600;">⚠️ Absence Détectée</h1>
                <p style="margin: 5px 0 0 0; opacity: 0.9; font-size: 14px;">Soutenance ENSIASD</p>
            </div>

            <!-- Content -->
            <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; border: 1px solid #e5e7eb; border-top: none;">

                <h2 style="color: #1f2937; margin-top: 0; font-size: 20px;">📋 Notification d'Absence</h2>

                <div style="background: #fee2e2; padding: 20px; border-radius: 8px; border-left: 4px solid #dc2626; margin: 20px 0;">
                    <p style="margin: 0 0 10px 0; color: #7f1d1d; font-weight: 600;">
                        Bonjour <strong>{user.prenom} {user.name}</strong>,
                    </p>
                    <p style="margin: 0; color: #7f1d1d; line-height: 1.8;">
                        Nous vous informons que vous étiez <strong>absent</strong> à votre soutenance prévue le <strong>{soutenance.date_soutenance.strftime('%d/%m/%Y')}</strong> à <strong>{soutenance.heure_debut.strftime('%H:%M')}</strong>.
                    </p>
                </div>

                <div style="background: #fef3c7; padding: 15px; border-radius: 8px; border-left: 4px solid #f59e0b; margin: 20px 0;">
                    <p style="margin: 0; color: #92400e; font-size: 14px;">
                        <strong>⚠️ Action requise :</strong> Vous devez vous présenter à l'administration <strong>demain à 9h00</strong> pour justifier votre absence. Tout retard pourrait entraîner des sanctions académiques.
                    </p>
                </div>

                <div style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #e5e7eb; margin: 20px 0;">
                    <h3 style="margin: 0 0 10px 0; color: #1f2937; font-size: 16px;">📅 Détails de la soutenance</h3>
                    <ul style="margin: 0; padding-left: 20px; color: #4b5563;">
                        <li><strong>Date :</strong> {soutenance.date_soutenance.strftime('%d/%m/%Y')}</li>
                        <li><strong>Heure :</strong> {soutenance.heure_debut.strftime('%H:%M')}</li>
                        <li><strong>Salle :</strong> {soutenance.salle.name if soutenance.salle else 'Non assignée'}</li>
                        <li><strong>Durée :</strong> {soutenance.duree_minutes} minutes</li>
                    </ul>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="http://localhost:3039/student/dashboard" style="display: inline-block; background: #dc2626; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px;">
                        Accéder à l'application
                    </a>
                </div>

            </div>

            <!-- Footer -->
            <div style="text-align: center; padding: 20px; color: #6b7280; font-size: 12px;">
                <p style="margin: 5px 0;">
                    Bonjour <strong>{user.prenom} {user.name}</strong>,
                </p>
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
        msg = Message(
            subject=subject,
            recipients=recipients,
            html=html_body
        )

        # Envoyer l'email avec une tentative de retry sur erreur transitoire
        mail = current_app.mail
        last_error = None
        for attempt in range(2):  # 1 essai + 1 retry
            try:
                mail.send(msg)
                logger.info(f"Email d'absence envoyé avec succès à {user.email}")
                return True
            except Exception as send_err:
                last_error = send_err
                logger.warning(f"Tentative {attempt + 1}/2 échouée pour {user.email}: {send_err}")
                if attempt == 0:
                    time.sleep(2)  # Pause avant retry sur erreur transitoire

        logger.error(f"Erreur lors de l'envoi de l'email d'absence à {user.email} après retry: {last_error}")
        return False

    except Exception as e:
        logger.error(f"Erreur lors de l'envoi de l'email d'absence à {user.email}: {str(e)}")
        return False
