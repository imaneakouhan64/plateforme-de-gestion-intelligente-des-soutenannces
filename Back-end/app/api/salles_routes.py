from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..utils.security import staff_only, admin_staff_only
from ..services.salles_service import (
    lister_salles, creer_salle, supprimer_salle,
    lister_salles_disponibilite, declarer_indisponibilite, supprimer_indisponibilite,
)

salles_bp = Blueprint('salles_bp', __name__, url_prefix='/api/salles')

@salles_bp.route('/', methods=['GET'])
@jwt_required()
@staff_only
def get_salles():
    """
    Liste des salles. Avec ?date=YYYY-MM-DD (ou ?disponibilite=1),
    chaque salle inclut son statut : available / occupied / unavailable
    ainsi que les dates occupées et les indisponibilités déclarées.
    """
    date_str = request.args.get('date')
    with_availability = request.args.get('disponibilite') == '1' or date_str is not None

    if with_availability:
        salles = lister_salles_disponibilite(date_str)
        if salles is None:
            return jsonify({'error': 'Format de date invalide (YYYY-MM-DD)'}), 400
        return jsonify(salles), 200

    salles = lister_salles()
    return jsonify([
        {
            'id': s.id,
            'name': s.name
        } for s in salles
    ]), 200


@salles_bp.route('/<int:salle_id>/indisponibilites', methods=['POST'])
@jwt_required()
@admin_staff_only
def declare_salle_indisponibilite(salle_id):
    """
    Declare une salle indisponible.
    Body JSON: { "date": "YYYY-MM-DD" (optionnel, absent = permanent), "motif": "..." }
    """
    data = request.get_json(silent=True) or {}
    date_str = data.get('date') or None
    motif = (data.get('motif') or '').strip() or None

    result = declarer_indisponibilite(salle_id, date_str, motif, created_by=int(get_jwt_identity()))
    if result['success']:
        return jsonify(result), 201
    return jsonify({'error': result['message']}), 400


@salles_bp.route('/indisponibilites/<int:blockage_id>', methods=['DELETE'])
@jwt_required()
@admin_staff_only
def remove_salle_indisponibilite(blockage_id):
    """Supprime une indisponibilité (blocage) d'une salle."""
    result = supprimer_indisponibilite(blockage_id)
    if result['success']:
        return jsonify(result), 200
    return jsonify({'error': result['message']}), 404


@salles_bp.route('/', methods=['POST'])
@jwt_required()
@admin_staff_only
def add_new_salle():
    """Crée une nouvelle salle avec ses caractéristiques."""
    data = request.get_json()
    name = data.get('name')
    available = data.get('available', True)

    if not name:
        return jsonify({'error': 'Le nom de la salle est requis'}), 400

    salle = creer_salle(name)

    # Si la salle est déclarée indisponible, créer un blocage permanent
    if available is False:
        from ..dao.salles_dao import add_salle_blockage
        add_salle_blockage(salle.id, None, 'Salle créée comme indisponible', created_by=int(get_jwt_identity()))

    return jsonify({
        'id': salle.id,
        'name': salle.name,
        'available': available
    }), 201


@salles_bp.route('/<int:salle_id>', methods=['DELETE'])
@jwt_required()
@admin_staff_only
def delete_salle_route(salle_id):
    """Supprime une salle"""
    result = supprimer_salle(salle_id)

    if result["success"]:
        return jsonify({"message": result["message"]}), 200
    else:
        return jsonify({"error": result["message"]}), 400
