from flask import jsonify
from flask_jwt_extended import get_jwt_identity

from models.post_view_model import (
    create_post_view,
    delete_post_view
)


def create_post_view_controller(post_id):
    user_id = get_jwt_identity()

    result = create_post_view(user_id, post_id)

    if result is None:
        return jsonify({"error": "Erro ao registrar visualização"}), 500

    return jsonify({
        "message": "Post marcado como visualizado"
    }), 200


def delete_post_view_controller(post_id):
    user_id = get_jwt_identity()

    delete_post_view(user_id, post_id)

    return jsonify({
        "message": "Visualização removida com sucesso"
    }), 200