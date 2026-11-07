from flask import Blueprint
from flask_jwt_extended import jwt_required
from middleware.authorization import roles_required

from controllers.course_controller import (
    list_courses_controller,
    get_course_controller,
    add_course_to_user_controller,
    remove_course_from_user_controller,
    admin_list_courses_controller,
    admin_get_course_controller,
    admin_create_course_controller,
    admin_update_course_controller,
    admin_delete_course_controller,
    admin_add_posts_controller,
    admin_remove_post_controller,
    admin_clear_posts_controller,
    admin_reorder_posts_controller,
    admin_available_posts_controller,
    admin_set_posts_controller,
)

course_bp = Blueprint("course", __name__)


# ------------------------------------------------------------------
# Usuário
# ------------------------------------------------------------------

# Lista todos os cursos (com progresso, se adicionado e se pode adicionar)
@course_bp.route("/courses", methods=["GET"])
@jwt_required()
def list_courses():
    return list_courses_controller()
 
 
# Detalhes do curso (posts com title, type e viewed)
@course_bp.route("/courses/<course_id>", methods=["GET"])
@jwt_required()
def get_course(course_id):
    return get_course_controller(course_id)
 
 
# Adicionar curso ao usuário
@course_bp.route("/courses/<course_id>/add", methods=["POST"])
@jwt_required()
def add_course_to_user(course_id):
    return add_course_to_user_controller(course_id)
 
 
# Remover curso do usuário
@course_bp.route("/courses/<course_id>/add", methods=["DELETE"])
@jwt_required()
def remove_course_from_user(course_id):
    return remove_course_from_user_controller(course_id)


# ------------------------------------------------------------------
# Admin
# ------------------------------------------------------------------

@course_bp.route("/admin/courses", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_list_courses():
    return admin_list_courses_controller()
 
 
@course_bp.route("/admin/courses", methods=["POST"])
@jwt_required()
@roles_required("admin")
def admin_create_course():
    return admin_create_course_controller()
 
 
@course_bp.route("/admin/courses/<course_id>", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_get_course(course_id):
    return admin_get_course_controller(course_id)
 
 
@course_bp.route("/admin/courses/<course_id>", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_update_course(course_id):
    return admin_update_course_controller(course_id)
 
 
@course_bp.route("/admin/courses/<course_id>", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def admin_delete_course(course_id):
    return admin_delete_course_controller(course_id)
 
 
# Incluir posts no curso (body: {"post_ids": [...]})
@course_bp.route("/admin/courses/<course_id>/posts", methods=["POST"])
@jwt_required()
@roles_required("admin")
def admin_add_posts(course_id):
    return admin_add_posts_controller(course_id)
 
 
# Remover TODOS os posts do curso
@course_bp.route("/admin/courses/<course_id>/posts", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def admin_clear_posts(course_id):
    return admin_clear_posts_controller(course_id)
 
 
# Reordenar posts (body: {"post_ids": [...]} na nova ordem)
@course_bp.route("/admin/courses/<course_id>/posts/order", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_reorder_posts(course_id):
    return admin_reorder_posts_controller(course_id)
 
 
# Remover UM post do curso
@course_bp.route("/admin/courses/<course_id>/posts/<post_id>", methods=["DELETE"])
@jwt_required()
@roles_required("admin")
def admin_remove_post(course_id, post_id):
    return admin_remove_post_controller(course_id, post_id)
 
 
# Posts que ainda não estão no curso (modal de adicionar)
@course_bp.route("/admin/courses/<course_id>/available-posts", methods=["GET"])
@jwt_required()
@roles_required("admin")
def admin_available_posts(course_id):
    return admin_available_posts_controller(course_id)
 
 
# Substitui TODOS os posts do curso de uma vez (body: {"post_ids": [...]})
# Usado pelo botão "Salvar" da tela de gerenciar posts do curso.
@course_bp.route("/admin/courses/<course_id>/posts", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_set_posts(course_id):
    return admin_set_posts_controller(course_id)