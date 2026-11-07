from flask import jsonify

from models.location_model import get_all_locations
from services.location_service import get_location, process_locations


def get_places_controller():
    locations = get_all_locations()

    return jsonify({
        "total": len(locations),
        "locations": locations
    }), 200


def generate_location_controller(data):
    if not data or not isinstance(data.get("place"), str) or not data["place"].strip():
        return jsonify({"error": "'place' é obrigatório"}), 400

    try:
        places = get_location({"place": data["place"].strip()})
    except Exception:
        # Nominatim fora do ar / timeout
        return jsonify({"error": "Serviço de localização indisponível"}), 503

    return jsonify(places), 200


def generate_multiple_locations_controller(data):
    places = (data or {}).get("places")

    if not isinstance(places, list) or not places:
        return jsonify({"error": "'places' precisa ser um array não vazio"}), 400

    if not all(isinstance(place, str) and place.strip() for place in places):
        return jsonify({"error": "Todos os elementos precisam ser strings não vazias"}), 400

    results = process_locations([place.strip() for place in places])

    return jsonify({
        "total": len(places),
        "processed": len(results),
        "results": results
    }), 200
