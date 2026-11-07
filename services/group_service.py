from datetime import datetime

from models import group_model, product_model
from services.common import ServiceError, to_object_id

TITLE_MAX = 60
DESCRIPTION_MAX = 500


# ---- serialização ---------------------------------------------------------

def _serialize_summary(group, users_count):
    return {
        "id": str(group["_id"]),
        "title": group["title"],
        "description": group.get("description", ""),
        "users_count": users_count,
    }


def _serialize_detail(group):
    users = group_model.find_users_of_group(str(group["_id"]))
    return {
        "id": str(group["_id"]),
        "title": group["title"],
        "description": group.get("description", ""),
        "user_ids": [str(u["_id"]) for u in users],
        "users": [
            {"id": str(u["_id"]), "nickname": u.get("nickname", "")} for u in users
        ],
    }


# ---- validação ------------------------------------------------------------

def _validate_title(value, exclude_oid=None):
    if not isinstance(value, str) or not value.strip():
        raise ServiceError("Informe o título do grupo.", 400)

    title = value.strip()

    if len(title) > TITLE_MAX:
        raise ServiceError(f"O título pode ter no máximo {TITLE_MAX} caracteres.", 400)

    if group_model.find_by_title(title, exclude_oid):
        raise ServiceError("Já existe um grupo com este título.", 409)

    return title


def _validate_description(value):
    if value is None:
        return ""

    if not isinstance(value, str):
        raise ServiceError("Descrição inválida.", 400)

    description = value.strip()

    if len(description) > DESCRIPTION_MAX:
        raise ServiceError(
            f"A descrição pode ter no máximo {DESCRIPTION_MAX} caracteres.", 400
        )

    return description


def _parse_user_ids(value, field):
    if value is None:
        return []

    if not isinstance(value, list):
        raise ServiceError(f"'{field}' deve ser uma lista de IDs.", 400)

    return list(dict.fromkeys(to_object_id(v, "usuário") for v in value))


# ---- casos de uso ---------------------------------------------------------

def list_groups():
    groups, counts = group_model.find_all_with_counts()
    return [_serialize_summary(g, counts.get(str(g["_id"]), 0)) for g in groups]


def list_group_options():
    return [
        {"id": str(g["_id"]), "title": g["title"]}
        for g in group_model.find_options()
    ]


def get_group(group_id):
    group = group_model.find_by_id(to_object_id(group_id, "grupo"))
    if not group:
        raise ServiceError("Grupo não encontrado.", 404)
    return _serialize_detail(group)


def list_available_users(group_id, search=None, limit=50):
    group_oid = to_object_id(group_id, "grupo")

    if not group_model.find_by_id(group_oid):
        raise ServiceError("Grupo não encontrado.", 404)

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 50
    limit = max(1, min(limit, 100))

    term = (search or "").strip()[:50]

    users = group_model.find_users_not_in_group(str(group_oid), term, limit)
    return [{"id": str(u["_id"]), "nickname": u.get("nickname", "")} for u in users]


def create_group(data):
    if not isinstance(data, dict):
        raise ServiceError("Corpo da requisição inválido.", 400)

    title = _validate_title(data.get("title"))
    description = _validate_description(data.get("description"))

    now = datetime.utcnow()
    document = {
        "title": title,
        "description": description,
        "created_at": now,
        "updated_at": now,
    }
    document["_id"] = group_model.insert(document)

    return _serialize_summary(document, 0)


def update_group(group_id, data):
    """
    Corpo (tudo opcional, mas ao menos um campo):
      title, description,
      add_user_ids:    [ObjectId, ...]  -> adiciona o grupo a cada usuário
      remove_user_ids: [ObjectId, ...]  -> remove o grupo de cada usuário
    """
    if not isinstance(data, dict):
        raise ServiceError("Corpo da requisição inválido.", 400)

    group_oid = to_object_id(group_id, "grupo")
    group = group_model.find_by_id(group_oid)
    if not group:
        raise ServiceError("Grupo não encontrado.", 404)

    # valida tudo antes de gravar qualquer coisa
    fields = {}
    if "title" in data:
        fields["title"] = _validate_title(data["title"], exclude_oid=group_oid)
    if "description" in data:
        fields["description"] = _validate_description(data["description"])

    add_ids = _parse_user_ids(data.get("add_user_ids"), "add_user_ids")
    remove_ids = _parse_user_ids(data.get("remove_user_ids"), "remove_user_ids")

    if set(add_ids) & set(remove_ids):
        raise ServiceError(
            "Um usuário não pode estar em adicionar e remover ao mesmo tempo.", 400
        )

    if not fields and not add_ids and not remove_ids:
        raise ServiceError("Nenhuma alteração informada.", 400)

    # aplica
    gid = str(group_oid)

    if fields:
        fields["updated_at"] = datetime.utcnow()
        group_model.update(group_oid, fields)
    if add_ids:
        group_model.add_users(gid, add_ids)
    if remove_ids:
        group_model.remove_users(gid, remove_ids)

    return get_group(group_id)


def delete_group(group_id):
    group_oid = to_object_id(group_id, "grupo")

    if not group_model.find_by_id(group_oid):
        raise ServiceError("Grupo não encontrado.", 404)

    gid = str(group_oid)

    # Segurança: tirar o grupo de um produto deixaria o produto sem grupos,
    # e produto sem grupos é PÚBLICO. Por isso bloqueamos a exclusão.
    in_use = product_model.count_by_group(gid)
    if in_use:
        plural = "produtos" if in_use > 1 else "produto"
        raise ServiceError(
            f"Este grupo está em uso por {in_use} {plural}. "
            "Remova-o dos produtos antes de excluir.",
            409,
        )

    group_model.remove_users(gid, [u["_id"] for u in group_model.find_users_of_group(gid)])
    group_model.delete(group_oid)

    return {"message": "Grupo removido com sucesso."}