from flask import Blueprint
from flask_jwt_extended import jwt_required

from controllers.notification_controller import (
    get_notifications_controller,
    mark_notifications_as_read_controller
)

notification_bp = Blueprint("notification", __name__)

# Listar as notificações do usuário logado
@notification_bp.route("/notifications", methods=["GET"])
@jwt_required()
def get_notifications():
    return get_notifications_controller()


# Marcar uma ou várias notificações como lidas
# body: { "ids": ["id1", "id2", ...] }
@notification_bp.route("/notifications/read", methods=["PATCH"])
@jwt_required()
def mark_notifications_as_read():
    return mark_notifications_as_read_controller()
