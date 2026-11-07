from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from database.db import db
from models.post_model import get_posts_for_user  # já existe, reaproveitada

from datetime import datetime, timezone
from bson import ObjectId

from controllers.storage_controller import delete_images_controller  # ajuste o caminho se necessário
from models.post_model import (
    create_post,
    get_all_posts,
    get_post_by_id,
    get_posts_for_user,
    update_post,
    delete_post,
)
from models.user_model import get_user_by_id, get_user_groups_by_id

from models.chart_model import get_active_users_by_categories
from models.notification_model import notify_new_post


POST_TYPES = ["ARTICLE", "YOUTUBE_VIDEO"]

_COMMON_FIELDS = {
    "title", "description", "link_thumbnail",
    "categories", "groups", "start_date", "end_date",
}
# campos editáveis por type
TYPE_FIELDS = {
    "ARTICLE": _COMMON_FIELDS | {"content", "link_attachments"},
    "YOUTUBE_VIDEO": _COMMON_FIELDS | {"link_youtube_video"},
}
ALL_POST_FIELDS = set().union(*TYPE_FIELDS.values())

# campos que o USUÁRIO enxerga, por type
USER_FIELDS = {
    "ARTICLE": [
        "type", "title", "description", "content",
        "link_thumbnail", "link_attachments", "categories",
    ],
    "YOUTUBE_VIDEO": [
        "type", "title", "description",
        "link_thumbnail", "link_youtube_video", "categories",
    ],
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _clean_str(value):
    return value.strip() if isinstance(value, str) else ""


def _clean_str_list(value):
    """Retorna lista de strings não vazias (ou [] se inválido)."""
    if not isinstance(value, list):
        return []
    return [v.strip() for v in value if isinstance(v, str) and v.strip()]


def _parse_date_only(value, end_of_day=False):
    """
    "2026-10-27T03:00:00.000Z" -> 2026-10-27T00:00:00.000Z (início do dia)
    com end_of_day=True        -> 2026-10-27T23:59:59.999Z (fim do dia)
    Usa só a parte YYYY-MM-DD, ignorando hora e timezone.
    """
    if not isinstance(value, str) or len(value) < 10:
        raise ValueError("data inválida")

    parsed = datetime.strptime(value[:10], "%Y-%m-%d")

    if end_of_day:
        parsed = parsed.replace(hour=23, minute=59, second=59, microsecond=999000)

    return parsed.replace(tzinfo=timezone.utc)


def _as_utc(dt):
    """O pymongo costuma devolver datetime naive (UTC). Normaliza para aware."""
    if not isinstance(dt, datetime):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _iso(dt):
    dt = _as_utc(dt)
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def _now():
    return datetime.now(timezone.utc)


def _to_object_ids(values):
    """Converte lista de str/ObjectId em lista de ObjectId (ignora inválidos)."""
    if not isinstance(values, (list, tuple, set)):
        return []

    ids = []
    for v in values:
        if isinstance(v, ObjectId):
            ids.append(v)
        elif isinstance(v, str) and ObjectId.is_valid(v):
            ids.append(ObjectId(v))
    return ids


def _get_user_group_ids(user_id):
    """Grupos do usuário como ObjectId (groups vazio no post = público)."""
    return _to_object_ids(get_user_groups_by_id(user_id))


def _parse_group_ids(value):
    """
    Valida groups vindos do front. Retorna (lista_de_ObjectId, erro).
    Vazio/None => [] (post público).
    """
    if value in (None, ""):
        return [], None

    if not isinstance(value, list):
        return None, "groups deve ser uma lista"

    ids = []
    for v in value:
        if isinstance(v, str) and ObjectId.is_valid(v.strip()):
            oid = ObjectId(v.strip())
            if oid not in ids:
                ids.append(oid)
        else:
            return None, "groups contém id inválido"

    return ids, None


def _validate_user_id(user_id, label="user_id"):
    """Retorna (erro, status) ou None se estiver ok."""
    if not user_id or not ObjectId.is_valid(user_id):
        return {"error": f"{label} inválido"}, 400
    if not get_user_by_id(user_id):
        return {"error": "Usuário não encontrado"}, 404
    return None


# ---------------------------------------------------------------------------
# serialização
# ---------------------------------------------------------------------------

def serialize_post_admin(post):
    """Admin recebe todos os campos."""
    if not post:
        return None

    serialized = dict(post)
    serialized["_id"] = str(serialized["_id"])

    for field in ("created_by", "updated_by"):
        if serialized.get(field):
            serialized[field] = str(serialized[field])

    serialized["groups"] = [str(g) for g in (serialized.get("groups") or [])]

    for field in ("created_at", "updated_at", "start_date", "end_date"):
        if serialized.get(field):
            serialized[field] = _iso(serialized[field])

    return serialized


def serialize_post_user(post):
    """Usuário recebe só os campos permitidos para o type do post."""
    if not post:
        return None

    allowed = USER_FIELDS.get(post.get("type"), [])
    serialized = {"_id": str(post["_id"])}

    for field in allowed:
        if field in post:
            serialized[field] = post[field]

    return serialized


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------

def create_post_controller(post_data):
    try:
        # ---------- created_by ----------
        user_id = post_data.get("created_by")

        if not user_id or not ObjectId.is_valid(user_id):
            return {"error": "created_by inválido"}, 400

        user = get_user_by_id(user_id)
        if not user:
            return {"error": "Usuário não encontrado"}, 404

        # ---------- type ----------
        post_type = post_data.get("type")

        if not post_type:
            return {"error": "type é obrigatório"}, 400

        if post_type not in POST_TYPES:
            return {"error": "type inválido"}, 400

        # ---------- campos comuns ----------
        title = _clean_str(post_data.get("title"))
        if not title:
            return {"error": "title é obrigatório"}, 400

        description = _clean_str(post_data.get("description"))
        if not description:
            return {"error": "description é obrigatório"}, 400
        if len(description) > 500:
            return {"error": "description deve ter no máximo 500 caracteres"}, 400

        clean = {
            "type": post_type,
            "title": title,
            "description": description,
        }

        # ---------- específicos por tipo ----------
        link_thumbnail = _clean_str(post_data.get("link_thumbnail"))

        if post_type == "ARTICLE":
            content = _clean_str(post_data.get("content"))
            if not content:
                return {"error": "content é obrigatório"}, 400
            clean["content"] = content

            if link_thumbnail:
                clean["link_thumbnail"] = link_thumbnail

            link_attachments = _clean_str_list(post_data.get("link_attachments"))
            if link_attachments:
                clean["link_attachments"] = link_attachments

        else:  # YOUTUBE_VIDEO
            link_youtube_video = _clean_str(post_data.get("link_youtube_video"))

            if not link_thumbnail:
                return {"error": "link_thumbnail é obrigatório"}, 400
            if not link_youtube_video:
                return {"error": "link_youtube_video é obrigatório"}, 400

            clean["link_thumbnail"] = link_thumbnail
            clean["link_youtube_video"] = link_youtube_video

        # ---------- categories (opcional) ----------
        categories = _clean_str_list(post_data.get("categories"))
        if categories:
            clean["categories"] = categories

        # ---------- groups (ObjectId; vazio => [] => público) ----------
        groups, groups_error = _parse_group_ids(post_data.get("groups"))
        if groups_error:
            return {"error": groups_error}, 400
        clean["groups"] = groups

        # ---------- datas (opcionais) ----------
        start_raw = post_data.get("start_date")
        end_raw = post_data.get("end_date")

        try:
            if start_raw:
                clean["start_date"] = _parse_date_only(start_raw)
            if end_raw:
                clean["end_date"] = _parse_date_only(end_raw, end_of_day=True)
        except ValueError:
            return {"error": "start_date/end_date inválidas"}, 400

        if (
            "start_date" in clean
            and "end_date" in clean
            and clean["start_date"] > clean["end_date"]
        ):
            return {"error": "start_date não pode ser maior que end_date"}, 400

        # ---------- cria ----------
        post = create_post(clean, user_id)

        user_ids = get_active_users_by_categories(
            categories=categories,
            post_id=post["post_id"],
            id_groups=clean["groups"]
        )

        if user_ids:
            notify_new_post(
                post_id=post["post_id"],
                title="Novo conteúdo para você!",
                message="Um novo conteúdo foi publicado tratando de um posicionamento astrológico que está associado ao seu mapa natal!",
                user_ids=user_ids
            )

        return post, 201

    except Exception as e:
        print(f"Erro ao criar post: {e}")
        return {"error": "Erro interno"}, 500


# ---------------------------------------------------------------------------
# READ - USUÁRIO (user_id vem do JWT)
# ---------------------------------------------------------------------------

def get_user_posts_controller(user_id):
    """Todos os posts que o usuário pode ver (categorias já filtradas)."""
    try:
        error = _validate_user_id(user_id)
        if error:
            return error

        groups = _get_user_group_ids(user_id)
        posts = get_posts_for_user(user_id, groups, _now())
        
        serialized_posts = []

        for post in posts:
            serialized = serialize_post_user(post)
            serialized["isViewed"] = post.get("isViewed")
            serialized["matchCategories"] = post.get(
                "matchCategories", []
            )

            serialized_posts.append(serialized)

        return serialized_posts, 200

    except Exception as e:
        print(f"Erro ao buscar posts do usuário: {e}")
        return {"error": "Erro interno"}, 500


def get_user_post_by_id_controller(user_id, post_id):
    """Post por id, respeitando grupos e janela de datas do usuário."""
    try:
        if not ObjectId.is_valid(post_id):
            return {"error": "ID inválido"}, 400

        error = _validate_user_id(user_id)
        if error:
            return error

        groups = _get_user_group_ids(user_id)
        posts = get_posts_for_user(user_id, groups, _now(), post_id)
        post = posts[0] if posts else None

        # 404 tanto para "não existe" quanto para "sem permissão" (não vaza existência)
        if not post:
            return {"error": "Post não encontrado"}, 404

        return serialize_post_user(post), 200

    except Exception as e:
        print(f"Erro ao buscar post por id: {e}")
        return {"error": "Erro interno"}, 500


# ---------------------------------------------------------------------------
# READ - ADMIN
# ---------------------------------------------------------------------------

def get_admin_all_posts_controller():
    """Todos os posts, sem limitação, com todos os campos."""
    try:
        posts = get_all_posts()
        return [serialize_post_admin(p) for p in posts], 200

    except Exception as e:
        print(f"Erro ao buscar todos os posts: {e}")
        return {"error": "Erro interno"}, 500


def get_admin_post_by_id_controller(post_id):
    try:
        if not ObjectId.is_valid(post_id):
            return {"error": "ID inválido"}, 400

        post = get_post_by_id(post_id)
        if not post:
            return {"error": "Post não encontrado"}, 404

        return serialize_post_admin(post), 200

    except Exception as e:
        print(f"Erro ao buscar post por id (admin): {e}")
        return {"error": "Erro interno"}, 500


def get_admin_posts_for_user_controller(target_user_id):
    """Admin vê o que OUTRO usuário pode ver (todos os campos)."""
    try:
        error = _validate_user_id(target_user_id)
        if error:
            return error

        groups = _get_user_group_ids(target_user_id)
        posts = get_posts_for_user(target_user_id, groups, _now())

        return [serialize_post_admin(p) for p in posts], 200

    except Exception as e:
        print(f"Erro ao buscar posts do usuário (admin): {e}")
        return {"error": "Erro interno"}, 500


# ---------------------------------------------------------------------------
# UPDATE (ADMIN)
# ---------------------------------------------------------------------------

def _delete_storage_images(public_ids):
    """Chama o controller de storage. Nunca levanta: devolve True/False."""
    try:
        result = delete_images_controller(public_ids)

        # se o controller devolve (dict, status), considera falha status >= 400
        if (
            isinstance(result, tuple)
            and len(result) == 2
            and isinstance(result[1], int)
            and result[1] >= 400
        ):
            return False

        return True

    except Exception as e:
        print(f"Erro ao apagar imagens do storage: {e}")
        return False


def update_post_controller(post_id, data, admin_id):
    """
    PATCH parcial. Só atualiza o que veio no body.
    - type não pode ser alterado
    - campos que não pertencem ao type do post => 400
    - attachments_deleted: lista de public_ids a apagar no Cloudinary
    """
    try:
        if not ObjectId.is_valid(post_id):
            return {"error": "ID inválido"}, 400

        if not isinstance(data, dict):
            return {"error": "Body inválido"}, 400

        error = _validate_user_id(admin_id, label="updated_by")
        if error:
            return error

        current = get_post_by_id(post_id)
        if not current:
            return {"error": "Post não encontrado"}, 404

        post_type = current.get("type")
        if post_type not in TYPE_FIELDS:
            return {"error": "Post com type inválido no banco"}, 500

        # ---------- type é imutável ----------
        sent_type = data.get("type")
        if sent_type is not None and sent_type != post_type:
            return {"error": "type não pode ser alterado"}, 400

        # ---------- campos que não existem nesse type ----------
        forbidden = [
            f for f in ALL_POST_FIELDS
            if f not in TYPE_FIELDS[post_type]
            and data.get(f) not in (None, "", [])
        ]
        if forbidden:
            return {
                "error": f"Campos não permitidos para {post_type}: {', '.join(sorted(forbidden))}"
            }, 400

        # ---------- attachments_deleted ----------
        raw_deleted = data.get("attachments_deleted")
        if raw_deleted is not None and not isinstance(raw_deleted, list):
            return {"error": "attachments_deleted deve ser uma lista"}, 400
        public_ids = _clean_str_list(raw_deleted)

        set_fields = {}
        unset_fields = []

        # ---------- campos comuns ----------
        if "title" in data:
            title = _clean_str(data["title"])
            if not title:
                return {"error": "title é obrigatório"}, 400
            set_fields["title"] = title

        if "description" in data:
            description = _clean_str(data["description"])
            if not description:
                return {"error": "description é obrigatório"}, 400
            if len(description) > 500:
                return {"error": "description deve ter no máximo 500 caracteres"}, 400
            set_fields["description"] = description

        if "categories" in data:
            categories = _clean_str_list(data["categories"])
            if categories:
                set_fields["categories"] = categories
            else:
                unset_fields.append("categories")

        if "groups" in data:
            groups, groups_error = _parse_group_ids(data["groups"])
            if groups_error:
                return {"error": groups_error}, 400
            set_fields["groups"] = groups  # [] => público

        if "link_thumbnail" in data:
            thumb = _clean_str(data["link_thumbnail"])
            if thumb:
                set_fields["link_thumbnail"] = thumb
            elif post_type == "ARTICLE":
                unset_fields.append("link_thumbnail")  # opcional no artigo
            else:
                return {"error": "link_thumbnail é obrigatório"}, 400

        # ---------- específicos por type ----------
        if post_type == "ARTICLE":
            if "content" in data:
                content = _clean_str(data["content"])
                if not content:
                    return {"error": "content é obrigatório"}, 400
                set_fields["content"] = content

            if "link_attachments" in data:
                attachments = _clean_str_list(data["link_attachments"])
                if attachments:
                    set_fields["link_attachments"] = attachments
                else:
                    unset_fields.append("link_attachments")

        else:  # YOUTUBE_VIDEO
            if "link_youtube_video" in data:
                video = _clean_str(data["link_youtube_video"])
                if not video:
                    return {"error": "link_youtube_video é obrigatório"}, 400
                set_fields["link_youtube_video"] = video

        # ---------- datas (vazio/null => remove) ----------
        for field, end_of_day in (("start_date", False), ("end_date", True)):
            if field in data:
                raw = data[field]
                if raw:
                    try:
                        set_fields[field] = _parse_date_only(raw, end_of_day=end_of_day)
                    except ValueError:
                        return {"error": f"{field} inválida"}, 400
                else:
                    unset_fields.append(field)

        def _effective(field):
            if field in set_fields:
                return set_fields[field]
            if field in unset_fields:
                return None
            return _as_utc(current.get(field))

        start, end = _effective("start_date"), _effective("end_date")
        if start and end and start > end:
            return {"error": "start_date não pode ser maior que end_date"}, 400

        # ---------- nada pra fazer ----------
        if not set_fields and not unset_fields and not public_ids:
            return {"error": "Nenhum campo para atualizar"}, 400

        # ---------- atualiza no banco ----------
        if set_fields or unset_fields:
            matched = update_post(post_id, set_fields, unset_fields, admin_id)
            if matched == 0:
                return {"error": "Post não encontrado"}, 404
        else:
            # só apagou anexos: registra quem/quando mexeu
            update_post(post_id, {}, [], admin_id)

        # ---------- notifica usuários elegíveis ----------
        updated_post = get_post_by_id(post_id)

        post_categories = updated_post.get("categories", [])
        post_groups = updated_post.get("groups", [])

        user_ids = get_active_users_by_categories(
            categories=post_categories,
            post_id=post_id,
            id_groups=post_groups
        )

        if user_ids:
            notify_new_post(
                post_id=post_id,
                title="Novo conteúdo para você!",
                message="Um conteúdo foi atualizado tratando de um posicionamento astrológico que está associado ao seu mapa natal!",
                user_ids=user_ids
            )

        # ---------- apaga imagens do storage (depois do banco) ----------
        response = {"message": "Post atualizado com sucesso"}

        if public_ids:
            response["attachments_deleted"] = {
                "requested": len(public_ids),
                "success": _delete_storage_images(public_ids),
            }

        response["post"] = serialize_post_admin(get_post_by_id(post_id))
        return response, 200

    except Exception as e:
        print(f"Erro ao atualizar post: {e}")
        return {"error": "Erro interno"}, 500


# ---------------------------------------------------------------------------
# DELETE (ADMIN)
# ---------------------------------------------------------------------------

def delete_post_controller(post_id):
    try:
        if not ObjectId.is_valid(post_id):
            return {"error": "ID inválido"}, 400

        deleted_count = delete_post(post_id)

        if deleted_count == 0:
            return {"error": "Post não encontrado"}, 404

        # 200 com JSON (e não 204): o apiWrapper do front chama response.json()
        return {"message": "Post removido com sucesso", "post_id": post_id}, 200

    except Exception as e:
        print(f"Erro ao deletar post: {e}")
        return {"error": "Erro interno"}, 500









def get_post_for_user_controller(post_id):
    user_id = get_jwt_identity()

    if not ObjectId.is_valid(post_id):
        return jsonify({"error": "Post inválido"}), 400

    user = db.users.find_one({"_id": ObjectId(user_id)}, {"groups": 1})

    if user is None:
        return jsonify({"error": "Usuário não encontrado"}), 404

    # grupos do usuário como ObjectId (ajuste se o campo tiver outro nome)
    groups = [
        g if isinstance(g, ObjectId) else ObjectId(g)
        for g in (user.get("groups") or [])
    ]

    posts = get_posts_for_user(
        user_id, groups, datetime.now(timezone.utc), post_id=post_id
    )

    # não existe, foi apagado, está fora do período ou o usuário não tem acesso
    if not posts:
        return jsonify({"error": "Este conteúdo não está mais disponível"}), 404

    post = posts[0]

    # só o que a tela Preview precisa
    return jsonify({
        "_id": str(post["_id"]),
        "title": post.get("title", ""),
        "type": post.get("type"),  # "YOUTUBE_VIDEO" | "ARTIGO"
        "description": post.get("description"),
        "content": post.get("content"),
        "link_youtube_video": post.get("link_youtube_video"),
        "link_thumbnail": post.get("link_thumbnail"),
        "link_attachments": post.get("link_attachments") or [],
        "viewed": bool(post.get("isViewed", False)),
    }), 200




