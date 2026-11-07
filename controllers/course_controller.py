from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity

from models.course_model import (
    is_valid_id,
    find_course,
    create_course,
    update_course,
    delete_course,
    list_courses_admin,
    get_course_admin_details,
    add_posts_to_course,
    list_available_posts,
    set_course_posts,
    remove_post_from_course,
    clear_course_posts,
    reorder_course_posts,
    list_courses_for_user,
    get_course_for_user,
    user_can_add_course,
    add_course_to_user,
    remove_course_from_user,
)
from bson import ObjectId

TITLE_MAX = 120
DESCRIPTION_MAX = 2000


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _invalid_course():
    return jsonify({"error": "Curso inválido"}), 400


def _course_not_found():
    return jsonify({"error": "Curso não encontrado"}), 404


def _parse_course_payload(data, partial=False):
    """Valida title/description/groups. Retorna (fields, error_response)."""
    fields = {}

    if not partial or "title" in data:
        title = data.get("title")
        if not isinstance(title, str) or not title.strip():
            return None, (jsonify({"error": "Informe o título do curso"}), 400)
        title = title.strip()
        if len(title) > TITLE_MAX:
            return None, (jsonify({
                "error": f"O título pode ter no máximo {TITLE_MAX} caracteres"
            }), 400)
        fields["title"] = title

    if "description" in data or not partial:
        description = data.get("description", "")
        if description is None:
            description = ""
        if not isinstance(description, str):
            return None, (jsonify({"error": "Descrição inválida"}), 400)
        description = description.strip()
        if len(description) > DESCRIPTION_MAX:
            return None, (jsonify({
                "error": f"A descrição pode ter no máximo {DESCRIPTION_MAX} caracteres"
            }), 400)
        fields["description"] = description

    if "groups" in data or not partial:
        groups = data.get("groups", [])
        if not isinstance(groups, list) or not all(is_valid_id(g) for g in groups):
            return None, (jsonify({"error": "Grupos inválidos"}), 400)
        fields["groups"] = [ObjectId(g) for g in dict.fromkeys(groups)]

    return fields, None


def _parse_post_ids(data, key="post_ids"):
    ids = data.get(key)
    if not isinstance(ids, list) or not ids or not all(is_valid_id(i) for i in ids):
        return None
    return ids


# ------------------------------------------------------------------
# Usuário
# ------------------------------------------------------------------

def list_courses_controller():
    user_id = get_jwt_identity()
    return jsonify({"courses": list_courses_for_user(user_id)}), 200


def get_course_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    user_id = get_jwt_identity()
    course = get_course_for_user(user_id, course_id)

    if course is None:
        return _course_not_found()

    return jsonify(course), 200


def add_course_to_user_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    user_id = get_jwt_identity()
    course = find_course(course_id)

    if course is None:
        return _course_not_found()

    if not user_can_add_course(user_id, course):
        return jsonify({
            "error": "Este curso é privado. Para ter acesso, é preciso adquiri-lo externamente."
        }), 403

    add_course_to_user(user_id, course_id)

    return jsonify({"message": "Curso adicionado com sucesso"}), 200


def remove_course_from_user_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    user_id = get_jwt_identity()
    remove_course_from_user(user_id, course_id)

    return jsonify({"message": "Curso removido com sucesso"}), 200


# ------------------------------------------------------------------
# Admin
# ------------------------------------------------------------------

def admin_list_courses_controller():
    return jsonify({"courses": list_courses_admin()}), 200


def admin_get_course_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    course = get_course_admin_details(course_id)
    if course is None:
        return _course_not_found()

    return jsonify(course), 200


def admin_create_course_controller():
    data = request.get_json(silent=True) or {}
    fields, error = _parse_course_payload(data)
    if error:
        return error

    new_id = create_course(
        fields["title"], fields["description"], fields["groups"]
    )

    return jsonify({
        "message": "Curso criado com sucesso",
        "_id": new_id
    }), 200


def admin_update_course_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    data = request.get_json(silent=True) or {}
    fields, error = _parse_course_payload(data, partial=True)
    if error:
        return error

    if not fields:
        return jsonify({"error": "Nenhum dado para atualizar"}), 400

    result = update_course(course_id, fields)
    if result.matched_count == 0:
        return _course_not_found()

    return jsonify({"message": "Curso atualizado com sucesso"}), 200


def admin_delete_course_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    result = delete_course(course_id)
    if result.deleted_count == 0:
        return _course_not_found()

    return jsonify({"message": "Curso excluído com sucesso"}), 200


def admin_add_posts_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    if find_course(course_id) is None:
        return _course_not_found()

    data = request.get_json(silent=True) or {}
    post_ids = _parse_post_ids(data)
    if post_ids is None:
        return jsonify({"error": "Informe ao menos um post válido"}), 400

    added = add_posts_to_course(course_id, post_ids)

    return jsonify({
        "message": "Posts adicionados ao curso",
        "added": added
    }), 200


def admin_remove_post_controller(course_id, post_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    if not is_valid_id(post_id):
        return jsonify({"error": "Post inválido"}), 400

    result = remove_post_from_course(course_id, post_id)
    if result.matched_count == 0:
        return _course_not_found()

    return jsonify({"message": "Post removido do curso"}), 200


def admin_clear_posts_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    result = clear_course_posts(course_id)
    if result.matched_count == 0:
        return _course_not_found()

    return jsonify({"message": "Todos os posts foram removidos do curso"}), 200


def admin_reorder_posts_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    if find_course(course_id) is None:
        return _course_not_found()

    data = request.get_json(silent=True) or {}
    post_ids = _parse_post_ids(data)
    if post_ids is None:
        return jsonify({"error": "Ordem de posts inválida"}), 400

    if len(set(post_ids)) != len(post_ids):
        return jsonify({"error": "A ordem contém posts repetidos"}), 400

    if not reorder_course_posts(course_id, post_ids):
        return jsonify({
            "error": "A ordem contém posts que não pertencem ao curso"
        }), 400

    return jsonify({"message": "Ordem atualizada com sucesso"}), 200


def admin_available_posts_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    posts = list_available_posts(course_id)
    if posts is None:
        return _course_not_found()

    return jsonify({"posts": posts}), 200


def admin_set_posts_controller(course_id):
    if not is_valid_id(course_id):
        return _invalid_course()

    if find_course(course_id) is None:
        return _course_not_found()

    data = request.get_json(silent=True) or {}
    post_ids = data.get("post_ids")

    # aqui lista vazia é permitida (equivale a remover todos)
    if not isinstance(post_ids, list) or not all(is_valid_id(i) for i in post_ids):
        return jsonify({"error": "Lista de posts inválida"}), 400

    total = set_course_posts(course_id, post_ids)

    return jsonify({
        "message": "Posts do curso atualizados com sucesso",
        "posts_count": total
    }), 200