from flask import request

from controllers.helpers import run
from services import group_service


def get_group_options_controller():
    return run(group_service.list_group_options)


def get_groups_controller():
    return run(group_service.list_groups)


def get_available_users_controller(group_id):
    search = request.args.get("search", "")
    limit = request.args.get("limit", 50)
    return run(lambda: group_service.list_available_users(group_id, search, limit))


def get_group_controller(group_id):
    return run(lambda: group_service.get_group(group_id))


def create_group_controller():
    data = request.get_json(silent=True)
    return run(lambda: group_service.create_group(data), 201)


def update_group_controller(group_id):
    data = request.get_json(silent=True)
    return run(lambda: group_service.update_group(group_id, data))


def delete_group_controller(group_id):
    return run(lambda: group_service.delete_group(group_id))