from flask import Blueprint
from flask_jwt_extended import jwt_required

from middleware.authorization import roles_required
from controllers.product_controller import (
    get_products_controller,
    get_all_products_controller,
    get_product_controller,
    create_product_controller,
    update_product_controller,
    delete_product_controller,
)

product_bp = Blueprint("product", __name__)


# Produtos visíveis ao usuário autenticado (ativos pelo período + grupos)
@product_bp.route("/product", methods=["GET"])
@jwt_required()
def get_products():
    return get_products_controller()


# ---------------------------- ADMIN ----------------------------

@product_bp.route("/admin/product", methods=["GET"])
@jwt_required()
@roles_required("admin")
def get_all_products():
    return get_all_products_controller()


@product_bp.route("/admin/product/<product_id>", methods=["GET"])
@jwt_required()
@roles_required("admin")
def get_product(product_id):
    return get_product_controller(product_id)


@product_bp.route("/admin/product", methods=["POST"])
@jwt_required()
@roles_required("admin")
def create_product():
    return create_product_controller()


@product_bp.route("/admin/product/<product_id>", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def update_product(product_id):
    return update_product_controller(product_id)


@product_bp.route("/admin/product/<product_id>", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def delete_product(product_id):
    return delete_product_controller(product_id)



    