from ..models import db, Salle, SalleBlockage, Soutenance
from flask import current_app
from datetime import date as date_type


def get_all_salles():
    """Retourne toutes les salles avec leurs indisponibilités."""
    return Salle.query.all()


def get_salles_with_availability(date_filter=None):
    """
    Retourne chaque salle avec :
    - ses dates occupées par des soutenances (statut != cancelled)
    - ses indisponibilités déclarées (blocages admin)
    - un statut pour la date demandée : available / occupied / unavailable
    """
    salles = Salle.query.order_by(Salle.name).all()
    result = []

    for salle in salles:
        soutenances = (
            Soutenance.query
            .filter(Soutenance.salle_id == salle.id, Soutenance.statut != 'cancelled')
            .order_by(Soutenance.date_soutenance, Soutenance.heure_debut)
            .all()
        )
        blockages = SalleBlockage.query.filter_by(salle_id=salle.id).order_by(SalleBlockage.date).all()

        occupied_dates = [
            {
                'date': s.date_soutenance.isoformat() if s.date_soutenance else None,
                'heure_debut': s.heure_debut.strftime('%H:%M') if s.heure_debut else None,
                'duree_minutes': s.duree_minutes,
                'statut': s.statut,
                'etudiant': (
                    f"{s.etudiant.prenom} {s.etudiant.name}" if s.etudiant else None
                ),
                'filiere': s.student.filiere if s.student else None,
                'niveau': s.student.niveau if s.student else None,
            }
            for s in soutenances
        ]

        unavailable_dates = [
            {
                'id': b.id,
                'date': b.date.isoformat() if b.date else None,
                'motif': b.motif,
            }
            for b in blockages
        ]

        # Statut pour la date demandée (ou aujourd'hui par défaut)
        target = date_filter or date_type.today()
        status = 'available'
        status_reason = None

        if any(b.date is None for b in blockages):
            status = 'unavailable'
            status_reason = 'Salle déclarée indisponible en permanence'
        elif any(b.date == target for b in blockages):
            status = 'unavailable'
            motif = next((b.motif for b in blockages if b.date == target), None)
            status_reason = motif or 'Salle indisponible ce jour'
        elif any(s.date_soutenance == target for s in soutenances):
            status = 'occupied'
            s = next(s for s in soutenances if s.date_soutenance == target)
            who = f"{s.etudiant.prenom} {s.etudiant.name}" if s.etudiant else "Étudiant"
            filiere = s.student.filiere if s.student else None
            niveau = s.student.niveau if s.student else None
            details = " — ".join(part for part in [who, filiere, niveau] if part)
            status_reason = (
                f"Occupée le {s.date_soutenance.strftime('%d/%m/%Y')} "
                f"à {s.heure_debut.strftime('%H:%M') if s.heure_debut else '?'} — {details}"
            )

        result.append({
            'id': salle.id,
            'name': salle.name,
            'status': status,
            'status_reason': status_reason,
            'checked_date': target.isoformat(),
            'occupied_dates': occupied_dates,
            'unavailable_dates': unavailable_dates,
            'is_permanently_unavailable': any(b.date is None for b in blockages),
        })

    return result


def add_salle_blockage(salle_id, blockage_date, motif, created_by=None):
    """Declare une salle indisponible (date optionnelle : None = permanent)."""
    salle = Salle.query.get(salle_id)
    if not salle:
        return None
    blockage = SalleBlockage(
        salle_id=salle_id,
        date=blockage_date,
        motif=motif,
        created_by=created_by,
    )
    db.session.add(blockage)
    db.session.commit()
    return blockage


def delete_salle_blockage(blockage_id):
    """Supprime un blocage d'indisponibilité d'une salle."""
    blockage = SalleBlockage.query.get(blockage_id)
    if not blockage:
        return None
    db.session.delete(blockage)
    db.session.commit()
    return blockage


def add_salle(name):
    """Crée une nouvelle salle en base."""
    salle = Salle(name=name)
    db.session.add(salle)
    db.session.commit()
    return salle


def delete_salle(salle_id):
    """Supprime une salle par son ID"""
    current_app.logger.info(f"Tentative de suppression de la salle ID: {salle_id}")

    salle = Salle.query.get(salle_id)
    if not salle:
        current_app.logger.warning(f"Salle ID {salle_id} non trouvée")
        return None

    current_app.logger.info(f"Salle trouvée: {salle.name} (ID: {salle.id})")

    # Vérifier si la salle est utilisée dans des soutenances
    from ..models import Soutenance
    has_soutenances = Soutenance.query.filter_by(salle_id=salle_id).first()

    if has_soutenances:
        current_app.logger.warning(f"Salle ID {salle_id} utilisée dans des soutenances - suppression impossible")
        raise ValueError("Cette salle est utilisée dans des soutenances et ne peut pas être supprimée")

    try:
        db.session.delete(salle)
        db.session.commit()
        current_app.logger.info(f"Salle ID {salle_id} supprimée avec succès")
        return salle
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Erreur lors de la suppression de la salle ID {salle_id}: {str(e)}")
        raise