from flask import request
from flask_jwt_extended import get_jwt_identity

from controllers.helpers import run
from services import product_service


# ---- usuário autenticado --------------------------------------------------

def get_products_controller():
    user_id = get_jwt_identity()
    return run(lambda: product_service.get_visible_products(user_id))


# ---- admin ----------------------------------------------------------------

def get_all_products_controller():
    return run(product_service.get_all_products)


def get_product_controller(product_id):
    return run(lambda: product_service.get_product(product_id))


def create_product_controller():
    data = request.get_json(silent=True)
    return run(lambda: product_service.create_product(data), 201)


def update_product_controller(product_id):
    data = request.get_json(silent=True)
    return run(lambda: product_service.update_product(product_id, data))


def delete_product_controller(product_id):
    return run(lambda: product_service.delete_product(product_id))