from flask import Blueprint
from flask_jwt_extended import jwt_required

from middleware.authorization import roles_required
from controllers.group_controller import (
    get_available_users_controller,
    get_group_options_controller,
    get_groups_controller,
    get_group_controller,
    create_group_controller,
    update_group_controller,
    delete_group_controller,
)

group_bp = Blueprint("group", __name__)


# Lista enxuta (id + title) para astrólogo e admin escolherem grupos
@group_bp.route("/group", methods=["GET"])
@jwt_required()
@roles_required("admin", "astrologer")
def get_group_options():
    return get_group_options_controller()


@group_bp.route("/admin/group", methods=["GET"])
@jwt_required()
@roles_required("admin")
def get_groups():
    return get_groups_controller()


# Usuários que ainda não estão no grupo (?search=&limit=)
@group_bp.route("/admin/group/<group_id>/available-users", methods=["GET"])
@jwt_required()
@roles_required("admin")
def get_available_users(group_id):
    return get_available_users_controller(group_id)


@group_bp.route("/admin/group/<group_id>", methods=["GET"])
@jwt_required()
@roles_required("admin")
def get_group(group_id):
    return get_group_controller(group_id)


@group_bp.route("/admin/group", methods=["POST"])
@jwt_required()
@roles_required("admin")
def create_group():
    return create_group_controller()


@group_bp.route("/admin/group/<group_id>", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def update_group(group_id):
    return update_group_controller(group_id)


@group_bp.route("/admin/group/<group_id>", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def delete_group(group_id):
    return delete_group_controller(group_id)