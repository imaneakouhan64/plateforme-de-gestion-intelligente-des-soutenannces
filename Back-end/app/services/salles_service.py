from ..dao.salles_dao import (
    get_all_salles, add_salle, delete_salle,
    get_salles_with_availability, add_salle_blockage, delete_salle_blockage,
)
from flask import current_app
from datetime import date as date_type


def lister_salles():
    """Retourne la liste des salles avec disponibilités."""
    return get_all_salles()


def lister_salles_disponibilite(date_str=None):
    """Liste les salles avec statut de disponibilité pour une date donnée."""
    date_filter = None
    if date_str:
        try:
            date_filter = date_type.fromisoformat(date_str)
        except ValueError:
            return None
    return get_salles_with_availability(date_filter)


def creer_salle(name):
    """Crée une nouvelle salle."""
    return add_salle(name)


def declarer_indisponibilite(salle_id, date_str, motif, created_by=None):
    """Declare une salle indisponible. date_str=None => indisponible permanente."""
    blockage_date = None
    if date_str:
        try:
            blockage_date = date_type.fromisoformat(date_str)
        except ValueError:
            return {"success": False, "message": "Format de date invalide (YYYY-MM-DD)"}
    blockage = add_salle_blockage(salle_id, blockage_date, motif, created_by)
    if not blockage:
        return {"success": False, "message": "Salle non trouvée"}
    return {
        "success": True,
        "message": "Indisponibilité déclarée",
        "blockage": {
            "id": blockage.id,
            "date": blockage.date.isoformat() if blockage.date else None,
            "motif": blockage.motif,
        },
    }


def supprimer_indisponibilite(blockage_id):
    """Supprime une indisponibilité de salle."""
    blockage = delete_salle_blockage(blockage_id)
    if not blockage:
        return {"success": False, "message": "Indisponibilité non trouvée"}
    return {"success": True, "message": "Indisponibilité supprimée"}


def supprimer_salle(salle_id):
    """Supprime une salle avec vérification des contraintes"""
    current_app.logger.info(f"Service: suppression de la salle ID: {salle_id}")

    try:
        salle = delete_salle(salle_id)
        if not salle:
            current_app.logger.warning(f"Service: salle ID {salle_id} non trouvée")
            return {"success": False, "message": "Salle non trouvée"}

        current_app.logger.info(f"Service: salle ID {salle_id} supprimée avec succès")
        return {"success": True, "message": "Salle supprimée avec succès"}

    except ValueError as e:
        current_app.logger.error(f"Service: erreur de validation - {str(e)}")
        return {"success": False, "message": str(e)}

    except Exception as e:
        current_app.logger.error(f"Service: erreur inattendue - {str(e)}")
        return {"success": False, "message": f"Erreur lors de la suppression: {str(e)}"}