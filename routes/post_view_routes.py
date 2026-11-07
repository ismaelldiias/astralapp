from flask import Blueprint
from flask_jwt_extended import jwt_required

from controllers.post_view_controller import (
    create_post_view_controller,
    delete_post_view_controller
)

post_view_bp = Blueprint("post_view", __name__)


# Marcar post como visualizado
@post_view_bp.route("/posts/<post_id>/view", methods=["POST"])
@jwt_required()
def create_post_view(post_id):
    return create_post_view_controller(post_id)


# Desmarcar post como visualizado
@post_view_bp.route("/posts/<post_id>/view", methods=["DELETE"])
@jwt_required()
def delete_post_view(post_id):
    return delete_post_view_controller(post_id)