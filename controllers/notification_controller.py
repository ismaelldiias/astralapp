from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity

from models.notification_model import (
    get_user_notifications,
    mark_notifications_as_read
)

MAX_IDS_PER_REQUEST = 200


def get_notifications_controller():
    user_id = get_jwt_identity()

    notifications = get_user_notifications(user_id)

    if notifications is None:
        return jsonify({"error": "Usuário não encontrado"}), 404

    return jsonify({"notifications": notifications}), 200


def mark_notifications_as_read_controller():
    user_id = get_jwt_identity()

    body = request.get_json(silent=True) or {}
    ids = body.get("ids")

    if not isinstance(ids, list) or len(ids) == 0:
        return jsonify({"error": "Informe ao menos uma notificação"}), 400

    if len(ids) > MAX_IDS_PER_REQUEST:
        return jsonify({"error": "Notificações demais em uma única requisição"}), 400

    if not all(isinstance(i, str) for i in ids):
        return jsonify({"error": "Lista de notificações inválida"}), 400

    result = mark_notifications_as_read(user_id, ids)

    if result is None:
        return jsonify({"error": "Erro ao atualizar notificações"}), 500

    return jsonify({
        "message": "Notificações marcadas como lidas",
        "modified": result.modified_count
    }), 200
