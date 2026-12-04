# routes/statistics_routes.py
from flask import Blueprint
from flask_jwt_extended import jwt_required

from middleware.authorization import roles_required
from controllers.statistics_controller import (
    search_statistics_controller,
    users_statistics_controller,
    posts_statistics_controller,
)

statistics_bp = Blueprint("statistics", __name__)


# Aba "Usuários": contagens + signo predominante por posicionamento
@statistics_bp.route("/admin/statistics/users", methods=["GET"])
@jwt_required()
@roles_required("astrologer","admin")
def users_statistics():
    return users_statistics_controller()


# Aba "Posts": contagens + top 10 mais vistos
@statistics_bp.route("/admin/statistics/posts", methods=["GET"])
@jwt_required()
@roles_required("astrologer","admin")
def posts_statistics():
    return posts_statistics_controller()


# Aba "Busca": recebe lista de códigos, devolve ocorrências de cada um
@statistics_bp.route("/admin/statistics/search", methods=["POST"])
@jwt_required()
@roles_required("astrologer","admin")
def search_statistics():
    return search_statistics_controller()
