from bson import ObjectId

from database.db import db


# ------------------------------------------------------------------
# Helpers internos
# ------------------------------------------------------------------

def is_valid_id(value):
    return isinstance(value, str) and ObjectId.is_valid(value)


def _get_user(user_id):
    return db.users.find_one(
        {"_id": ObjectId(user_id)},
        {"role": 1, "groups": 1, "courses": 1}
    ) or {}


# Campos necessários para abrir o post na tela de Preview do app
_POST_CONTENT_FIELDS = (
    "description",
    "content",
    "link_youtube_video",
    "link_attachments",
)


def _existing_posts(post_ids, with_content=False):
    """Retorna {ObjectId: doc} apenas dos posts que ainda existem.
    with_content=True traz também os campos para abrir o post."""
    ids = list(set(post_ids))
    if not ids:
        return {}

    projection = {"title": 1, "type": 1, "link_thumbnail": 1}
    if with_content:
        projection.update({field: 1 for field in _POST_CONTENT_FIELDS})

    docs = db.posts.find({"_id": {"$in": ids}}, projection)
    return {doc["_id"]: doc for doc in docs}


def _viewed_post_ids(user_id, post_ids):
    ids = list(set(post_ids))
    if not ids:
        return set()
    views = db.post_views.find(
        {"user_id": ObjectId(user_id), "post_id": {"$in": ids}},
        {"post_id": 1}
    )
    return {v["post_id"] for v in views}


def _can_add(course, user_groups):
    """Curso sem grupos = público. Com grupos: usuário precisa ter ao menos um."""
    groups = {str(g) for g in (course.get("groups") or [])}
    if not groups:
        return True
    return bool(groups & user_groups)


def _first_thumbnail(post_ids, existing):
    """Thumbnail (link_thumbnail) do primeiro post que ainda existe."""
    for pid in post_ids:
        if pid in existing:
            return existing[pid].get("link_thumbnail")
    return None


def _post_item(post_id, post_doc, viewed=None, with_content=False):
    item = {
        "_id": str(post_id),
        "title": post_doc.get("title"),
        "type": post_doc.get("type"),
    }
    if viewed is not None:
        item["viewed"] = viewed
    if with_content:
        item.update({
            "description": post_doc.get("description") or "",
            "content": post_doc.get("content"),
            "link_youtube_video": post_doc.get("link_youtube_video"),
            "link_thumbnail": post_doc.get("link_thumbnail"),
            "link_attachments": post_doc.get("link_attachments") or [],
        })
    return item


# ------------------------------------------------------------------
# Admin
# ------------------------------------------------------------------

def find_course(course_id):
    return db.courses.find_one({"_id": ObjectId(course_id)})


def create_course(title, description, groups):
    result = db.courses.insert_one({
        "title": title,
        "description": description,
        "posts": [],
        "groups": groups
    })
    return str(result.inserted_id)


def update_course(course_id, fields):
    return db.courses.update_one(
        {"_id": ObjectId(course_id)},
        {"$set": fields}
    )


def delete_course(course_id):
    oid = ObjectId(course_id)
    result = db.courses.delete_one({"_id": oid})
    # remove o curso da lista de cursos adicionados dos usuários
    db.users.update_many({"courses": oid}, {"$pull": {"courses": oid}})
    return result


def list_courses_admin():
    courses = list(db.courses.find().sort("title", 1))
    existing = _existing_posts(
        [pid for c in courses for pid in c.get("posts", [])]
    )

    return [
        {
            "_id": str(c["_id"]),
            "title": c.get("title"),
            "description": c.get("description", ""),
            "posts_count": sum(1 for p in c.get("posts", []) if p in existing),
            "groups": [str(g) for g in c.get("groups", [])],
        }
        for c in courses
    ]


def get_course_admin_details(course_id):
    course = find_course(course_id)
    if course is None:
        return None

    existing = _existing_posts(course.get("posts", []))
    posts = [
        _post_item(pid, existing[pid])
        for pid in course.get("posts", [])
        if pid in existing  # post excluído é ignorado
    ]

    return {
        "_id": str(course["_id"]),
        "title": course.get("title"),
        "description": course.get("description", ""),
        "groups": [str(g) for g in course.get("groups", [])],
        "posts": posts,
    }


def add_posts_to_course(course_id, post_ids):
    """Adiciona ao final, na ordem recebida, ignorando repetidos e inexistentes.
    Retorna a quantidade de posts realmente adicionados."""
    oids = list(dict.fromkeys(ObjectId(p) for p in post_ids))
    existing = _existing_posts(oids)
    valid = [p for p in oids if p in existing]
    if not valid:
        return 0

    course = find_course(course_id)
    already = set(course.get("posts", []))
    to_add = [p for p in valid if p not in already]
    if not to_add:
        return 0

    db.courses.update_one(
        {"_id": ObjectId(course_id)},
        {"$push": {"posts": {"$each": to_add}}}
    )
    return len(to_add)


def list_available_posts(course_id):
    """Posts que ainda não estão no curso (para o modal de adicionar)."""
    course = find_course(course_id)
    if course is None:
        return None

    docs = db.posts.find(
        {"_id": {"$nin": course.get("posts", [])}},
        {"title": 1, "type": 1}
    ).sort("_id", -1)

    return [_post_item(d["_id"], d) for d in docs]


def set_course_posts(course_id, post_ids):
    """Substitui a lista de posts do curso (ordem recebida), descartando
    repetidos e posts que não existem mais. Aceita lista vazia."""
    oids = list(dict.fromkeys(ObjectId(p) for p in post_ids))
    existing = _existing_posts(oids)
    valid = [p for p in oids if p in existing]

    db.courses.update_one(
        {"_id": ObjectId(course_id)},
        {"$set": {"posts": valid}}
    )
    return len(valid)


def remove_post_from_course(course_id, post_id):
    return db.courses.update_one(
        {"_id": ObjectId(course_id)},
        {"$pull": {"posts": ObjectId(post_id)}}
    )


def clear_course_posts(course_id):
    return db.courses.update_one(
        {"_id": ObjectId(course_id)},
        {"$set": {"posts": []}}
    )


def reorder_course_posts(course_id, post_ids):
    """Define a nova ordem. Retorna False se houver post que não pertence ao curso.
    Ids órfãos (posts excluídos) que ficaram de fora são descartados."""
    course = find_course(course_id)
    current = {str(p) for p in course.get("posts", [])}

    if any(p not in current for p in post_ids):
        return False

    db.courses.update_one(
        {"_id": ObjectId(course_id)},
        {"$set": {"posts": [ObjectId(p) for p in post_ids]}}
    )
    return True


# ------------------------------------------------------------------
# Usuário
# ------------------------------------------------------------------

def list_courses_for_user(user_id):
    user = _get_user(user_id)
    user_groups = {str(g) for g in user.get("groups", [])}
    added_ids = {str(c) for c in user.get("courses", [])}

    courses = list(db.courses.find().sort("title", 1))
    existing = _existing_posts(
        [pid for c in courses for pid in c.get("posts", [])]
    )
    viewed = _viewed_post_ids(user_id, existing.keys())

    result = []
    for c in courses:
        valid = [p for p in c.get("posts", []) if p in existing]
        total = len(valid)
        viewed_count = sum(1 for p in valid if p in viewed)

        result.append({
            "_id": str(c["_id"]),
            "title": c.get("title"),
            "thumbnail": _first_thumbnail(valid, existing),
            "posts_count": total,
            "viewed_count": viewed_count,
            "progress": round(viewed_count / total * 100) if total else 0,
            "in_progress": viewed_count > 0,
            "is_added": str(c["_id"]) in added_ids,
            "is_private": bool(c.get("groups")),
            "can_add": _can_add(c, user_groups),
        })

    return result


def get_course_for_user(user_id, course_id):
    course = find_course(course_id)
    if course is None:
        return None

    user = _get_user(user_id)
    user_groups = {str(g) for g in user.get("groups", [])}
    added_ids = {str(c) for c in user.get("courses", [])}

    is_added = str(course["_id"]) in added_ids

    # O conteúdo dos posts só é enviado se o usuário já adicionou o curso.
    # Quem não adicionou (ex.: curso privado sem acesso) só vê a lista.
    existing = _existing_posts(course.get("posts", []), with_content=is_added)
    viewed = _viewed_post_ids(user_id, existing.keys())

    posts = [
        _post_item(pid, existing[pid], viewed=pid in viewed, with_content=is_added)
        for pid in course.get("posts", [])
        if pid in existing
    ]
    viewed_count = sum(1 for p in posts if p["viewed"])

    return {
        "_id": str(course["_id"]),
        "title": course.get("title"),
        "description": course.get("description", ""),
        "thumbnail": _first_thumbnail(course.get("posts", []), existing),
        "posts": posts,
        "posts_count": len(posts),
        "viewed_count": viewed_count,
        "progress": round(viewed_count / len(posts) * 100) if posts else 0,
        "is_added": is_added,
        "is_private": bool(course.get("groups")),
        "can_add": _can_add(course, user_groups),
    }


def user_can_add_course(user_id, course):
    user = _get_user(user_id)
    user_groups = {str(g) for g in user.get("groups", [])}
    return _can_add(course, user_groups)


def add_course_to_user(user_id, course_id):
    return db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$addToSet": {"courses": ObjectId(course_id)}}
    )


def remove_course_from_user(user_id, course_id):
    return db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$pull": {"courses": ObjectId(course_id)}}
    )