from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from middleware.authorization import roles_required
from controllers.user_controller import (
    complete_profile_controller,
    update_my_nickname_controller,
    delete_my_account_controller,
    admin_get_users_controller,
    admin_get_user_controller,
    admin_deactivate_users_controller,
    admin_activate_users_controller,
    admin_update_nickname_controller,
    admin_update_role_controller,
    admin_delete_user_controller,
)

user_bp = Blueprint("user", __name__)

def _internal_error(e):
    print(str(e))
    return jsonify({"error": "Internal server error"}), 500

# ---------------------------------------------------------------------------
# USER
# ---------------------------------------------------------------------------

@user_bp.route("/users/complete-profile", methods=["PUT"])
@jwt_required()
def complete_profile():
    try:
        data = request.get_json()
        return complete_profile_controller(data)
    except Exception as e:
        return _internal_error(e)
        
@user_bp.route("/users/nickname", methods=["PUT"])
@jwt_required()
def update_my_nickname():
    try:
        data = request.get_json()
        return update_my_nickname_controller(data)
    except Exception as e:
        return _internal_error(e)


@user_bp.route("/users/me", methods=["DELETE"])
@jwt_required()
def delete_my_account():
    try:
        return delete_my_account_controller()
    except Exception as e:
        return _internal_error(e)

# ---------------------------------------------------------------------------
# ADMIN
# ---------------------------------------------------------------------------

@user_bp.route("/admin/users", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_get_users():
    try:
        return admin_get_users_controller()
    except Exception as e:
        return _internal_error(e)


@user_bp.route("/admin/users/<user_id>", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_get_user(user_id):
    try:
        return admin_get_user_controller(user_id)
    except Exception as e:
        return _internal_error(e)


# Body: {"ids": ["665f...", "665f..."]}
@user_bp.route("/admin/users/deactivate", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_deactivate_users():
    try:
        data = request.get_json()
        return admin_deactivate_users_controller(data)
    except Exception as e:
        return _internal_error(e)

# Body: {"ids": ["665f...", "665f..."]}
@user_bp.route("/admin/users/activate", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_activate_users():
    try:
        data = request.get_json()
        return admin_activate_users_controller(data)
    except Exception as e:
        return _internal_error(e)
        
# Body: {"nickname": "novo_nick"}
@user_bp.route("/admin/users/<user_id>/nickname", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_update_nickname(user_id):
    try:
        data = request.get_json()
        return admin_update_nickname_controller(user_id, data)
    except Exception as e:
        return _internal_error(e)

# Body: {"role": "astrologer"}  ou  {"role": "user"}
@user_bp.route("/admin/users/<user_id>/role", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_update_role(user_id):
    try:
        data = request.get_json()
        return admin_update_role_controller(user_id, data)
    except Exception as e:
        return _internal_error(e)

@user_bp.route("/admin/users/<user_id>", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def admin_delete_user(user_id):
    try:
        return admin_delete_user_controller(user_id)
    except Exception as e:
        return _internal_error(e)