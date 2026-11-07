from datetime import datetime

from database.db import db


def _visibility_filter(user_groups):
    """
    Produto ativo = (sem start_date OU start_date <= agora)
                E (sem end_date   OU end_date   >= agora)
    Visível = ativo E (grupo do usuário, "public", ou sem grupos definidos).
    {"campo": None} casa com campo null OU inexistente.
    """
    now = datetime.utcnow()
    allowed = [str(g) for g in (user_groups or [])] + ["public"]

    return {
        "$and": [
            {"$or": [{"start_date": None}, {"start_date": {"$lte": now}}]},
            {"$or": [{"end_date": None}, {"end_date": {"$gte": now}}]},
            {
                "$or": [
                    {"groups": {"$in": allowed}},
                    {"groups": {"$size": 0}},
                    {"groups": {"$exists": False}},
                ]
            },
        ]
    }


def is_active(product, now=None):
    now = now or datetime.utcnow()
    start, end = product.get("start_date"), product.get("end_date")

    if start and now < start:
        return False
    if end and now > end:
        return False
    return True


def find_visible_by_groups(user_groups):
    return list(db.products.find(_visibility_filter(user_groups)))


def find_all():
    return list(db.products.find({}))


def find_by_id(product_oid):
    return db.products.find_one({"_id": product_oid})


def insert(document):
    return db.products.insert_one(document).inserted_id


def update(product_oid, set_fields, unset_fields=None):
    operation = {"$set": set_fields}
    if unset_fields:
        operation["$unset"] = {field: "" for field in unset_fields}

    return db.products.update_one({"_id": product_oid}, operation).matched_count


def delete(product_oid):
    return db.products.delete_one({"_id": product_oid}).deleted_count


def count_by_group(group_id):
    return db.products.count_documents({"groups": group_id})