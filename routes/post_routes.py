from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from middleware.authorization import roles_required
from controllers.post_controller import (
    create_post_controller,
    get_user_posts_controller,
    get_user_post_by_id_controller,
    get_admin_all_posts_controller,
    get_admin_post_by_id_controller,
    get_admin_posts_for_user_controller,
    update_post_controller,
    delete_post_controller,
)

post_bp = Blueprint("post", __name__)


def _internal_error(e):
    print(str(e))
    return jsonify({"error": "Internal server error"}), 500


# ===========================================================================
# CREATE (astrologer / admin)
# ===========================================================================

@post_bp.route("/posts", methods=["POST"])
@jwt_required()
@roles_required("astrologer", "admin")
def create_post_route():
    try:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({"error": "Body inválido"}), 400

        data["created_by"] = get_jwt_identity()

        result, status = create_post_controller(data)
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


# ===========================================================================
# USUÁRIO (qualquer usuário logado, sem roles_required)
# ===========================================================================

# todos os posts que o usuário pode ver
@post_bp.route("/posts", methods=["GET"])
@jwt_required()
def get_posts_route():
    try:
        result, status = get_user_posts_controller(get_jwt_identity())
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


@post_bp.route("/posts/<post_id>", methods=["GET"])
@jwt_required()
def get_post_by_id_route(post_id):
    try:
        result, status = get_user_post_by_id_controller(get_jwt_identity(), post_id)
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


# ===========================================================================
# ADMIN
# ===========================================================================

# todos os posts, sem limitação
@post_bp.route("/admin/posts", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_get_all_posts_route():
    try:
        result, status = get_admin_all_posts_controller()
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


@post_bp.route("/admin/posts/<post_id>", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_get_post_by_id_route(post_id):
    try:
        result, status = get_admin_post_by_id_controller(post_id)
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


# tudo que um usuário específico pode ver
@post_bp.route("/admin/users/<user_id>/posts", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_get_posts_for_user_route(user_id):
    try:
        result, status = get_admin_posts_for_user_controller(user_id)
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


@post_bp.route("/admin/posts/<post_id>", methods=["PATCH"])
@jwt_required()
@roles_required("admin")
def admin_update_post_route(post_id):
    try:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({"error": "Body inválido"}), 400

        result, status = update_post_controller(post_id, data, get_jwt_identity())
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)


@post_bp.route("/admin/posts/<post_id>", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def admin_delete_post_route(post_id):
    try:
        result, status = delete_post_controller(post_id)
        return jsonify(result), status

    except Exception as e:
        return _internal_error(e)
