from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from middleware.authorization import roles_required
from controllers.location_controller import (
    get_places_controller,
    generate_location_controller,
    generate_multiple_locations_controller
)

location_bp = Blueprint("location", __name__)


# Lista de cidades salvas no banco (o app guarda em cache local)
@location_bp.route("/places", methods=["GET"])
@jwt_required()
def get_places():
    return get_places_controller()


# Busca uma localização no Nominatim (usada na busca do SelectPlace)
@location_bp.route("/place_report", methods=["POST"])
@jwt_required()
def generate_location():
    return generate_location_controller(request.get_json(silent=True))


# Busca várias localizações e salva no banco (carga das cidades)
@location_bp.route("/place_report/bulk", methods=["POST"])
@jwt_required()
@roles_required("admin")
def generate_multiple_locations():
    return generate_multiple_locations_controller(request.get_json(silent=True))
