import re

from bson import ObjectId
from bson.errors import InvalidId

from database.db import db

# Modelo: o vínculo usuário <-> grupo fica em users.groups (lista de str com o _id do grupo).
# O grupo NÃO guarda lista de usuários; ela é derivada consultando users.


def find_all_with_counts():
    counts = {
        row["_id"]: row["count"]
        for row in db.users.aggregate(
            [
                {"$unwind": "$groups"},
                {"$group": {"_id": "$groups", "count": {"$sum": 1}}},
            ]
        )
    }
    groups = list(db.groups.find({}).sort("title", 1))
    return groups, counts


def find_options():
    """Só id e título, para seletores (ex.: visibilidade de post/produto)."""
    return list(db.groups.find({}, {"title": 1}).sort("title", 1))


def find_by_id(group_oid):
    return db.groups.find_one({"_id": group_oid})


def find_by_title(title, exclude_oid=None):
    query = {"title": {"$regex": f"^{re.escape(title)}$", "$options": "i"}}
    if exclude_oid is not None:
        query["_id"] = {"$ne": exclude_oid}
    return db.groups.find_one(query)


def existing_ids(ids):
    """Recebe ids (str) e devolve o subconjunto que existe em groups."""
    oids = []
    for value in ids:
        try:
            oids.append(ObjectId(value))
        except (InvalidId, TypeError):
            continue

    if not oids:
        return set()

    return {
        str(doc["_id"])
        for doc in db.groups.find({"_id": {"$in": oids}}, {"_id": 1})
    }


def find_users_not_in_group(group_id, search="", limit=50):
    """Usuários que ainda NÃO pertencem ao grupo (candidatos a adicionar)."""
    query = {"groups": {"$ne": group_id}, "nickname": {"$exists": True, "$ne": ""}}

    if search:
        query["nickname"] = {
            "$regex": re.escape(search.lstrip("@")),
            "$options": "i",
        }

    return list(
        db.users.find(query, {"_id": 1, "nickname": 1}).sort("nickname", 1).limit(limit)
    )


def insert(document):
    return db.groups.insert_one(document).inserted_id


def update(group_oid, fields):
    return db.groups.update_one({"_id": group_oid}, {"$set": fields}).matched_count


def delete(group_oid):
    return db.groups.delete_one({"_id": group_oid}).deleted_count


# ---- usuários -------------------------------------------------------------

def find_users_of_group(group_id):
    return list(db.users.find({"groups": group_id}, {"_id": 1, "nickname": 1}))


def add_users(group_id, user_oids):
    return db.users.update_many(
        {"_id": {"$in": user_oids}}, {"$addToSet": {"groups": group_id}}
    ).modified_count


def remove_users(group_id, user_oids):
    return db.users.update_many(
        {"_id": {"$in": user_oids}}, {"$pull": {"groups": group_id}}
    ).modified_count


def find_user_groups(user_oid):
    """Lista de grupos do usuário, ou None se o usuário não existe."""
    user = db.users.find_one({"_id": user_oid}, {"groups": 1})
    if user is None:
        return None
    return [str(g) for g in (user.get("groups") or [])]