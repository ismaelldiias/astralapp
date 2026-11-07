from datetime import datetime, timezone
from bson import ObjectId
from database.db import db


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------

def create_post(clean_data, user_id):
    new_post = {
        "created_at": datetime.now(timezone.utc),
        "created_by": ObjectId(user_id),
        **clean_data,
    }

    result = db.posts.insert_one(new_post)

    return {"post_id": str(result.inserted_id)}


# ---------------------------------------------------------------------------
# READ - usuário (query única: visíveis + categorias já filtradas pelo chart)
# ---------------------------------------------------------------------------

_CHART_CATEGORY_REGEX = r"^PL\d{2}SG\d{2}CS\d{2}$"


def _user_posts_pipeline(user_id, groups, now, post_id=None):
    """
    Parte do chart do usuário, gera as categorias originais + derivadas
    (matchCategories) e busca em posts tudo que ele pode ver, mantendo em
    `categories` só as que deram match. Se post_id vier, restringe a esse post.
    """
    posts_pipeline = []

    if post_id is not None:
        posts_pipeline.append({"$match": {"_id": ObjectId(post_id)}})

    posts_pipeline += [
        # 3.1 Visibilidade por grupos (groups vazio/null => público)
        {
            "$match": {
                "$or": [
                    {"groups": {"$in": groups}},
                    {"groups": None},
                    {
                        "$expr": {
                            "$eq": [
                                {
                                    "$size": {
                                        "$cond": [
                                            {"$isArray": "$groups"},
                                            "$groups",
                                            [],
                                        ]
                                    }
                                },
                                0,
                            ]
                        }
                    },
                ]
            }
        },
        # 3.2 Disponibilidade por período
        {
            "$match": {
                "$expr": {
                    "$and": [
                        {
                            "$or": [
                                {"$eq": [{"$ifNull": ["$start_date", None]}, None]},
                                {"$lte": ["$start_date", "$$now"]},
                            ]
                        },
                        {
                            "$or": [
                                {"$eq": [{"$ifNull": ["$end_date", None]}, None]},
                                {"$gte": ["$end_date", "$$now"]},
                            ]
                        },
                    ]
                }
            }
        },
        # 3.3 Preserva todas as categorias e retorna os matches exatos
        {
            "$set": {
                "categories": {
                    "$cond": [
                        {"$isArray": "$categories"},
                        "$categories",
                        []
                    ]
                },
                "matchCategories": {
                    "$filter": {
                        "input": {
                            "$cond": [
                                {"$isArray": "$categories"},
                                "$categories",
                                []
                            ]
                        },
                        "as": "category",
                        "cond": {
                            "$in": [
                                "$$category",
                                "$$chartCategories"
                            ]
                        }
                    }
                }
            }
        },
        # 3.3.1 Busca visualização do usuário na coleção post_views
        {
            "$lookup": {
                "from": "post_views",
                "let": {
                    "postId": "$_id",
                    "userId": ObjectId(user_id),
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$post_id", "$$postId"]},
                                    {"$eq": ["$user_id", "$$userId"]},
                                ]
                            }
                        }
                    },
                    {"$limit": 1},
                ],
                "as": "_userView",
            }
        },
        {
            "$set": {
                "isViewed": {
                    "$gt": [{"$size": "$_userView"}, 0]
                }
            }
        },
        {
            "$unset": "_userView"
        },
        # 3.4 Mais recentes primeiro
        {"$sort": {"created_at": -1}},
    ]

    return [
        {"$match": {"user_id": ObjectId(user_id)}},
        {"$limit": 1},
        {
            "$set": {
                "matchCategories": {
                    "$setUnion": [
                        {"$ifNull": ["$categories", []]},
                        {
                            "$reduce": {
                                "input": {"$ifNull": ["$categories", []]},
                                "initialValue": [],
                                "in": {
                                    "$concatArrays": [
                                        "$$value",
                                        {
                                            "$let": {
                                                "vars": {"category": "$$this"},
                                                "in": {
                                                    "$cond": [
                                                        {
                                                            "$regexMatch": {
                                                                "input": "$$category",
                                                                "regex": _CHART_CATEGORY_REGEX,
                                                            }
                                                        },
                                                        [
                                                            {"$substrCP": ["$$category", 0, 8]},
                                                            {
                                                                "$concat": [
                                                                    {"$substrCP": ["$$category", 0, 4]},
                                                                    {"$substrCP": ["$$category", 8, 4]},
                                                                ]
                                                            },
                                                        ],
                                                        [],
                                                    ]
                                                },
                                            }
                                        },
                                    ]
                                },
                            }
                        },
                    ]
                }
            }
        },
        {
            "$lookup": {
                "from": "posts",
                "let": {"chartCategories": "$matchCategories", "now": now},
                "pipeline": posts_pipeline,
                "as": "posts",
            }
        },
        {"$unwind": "$posts"},
        {"$replaceRoot": {"newRoot": "$posts"}},
    ]


def get_posts_for_user(user_id, groups, now, post_id=None):
    """
    groups: lista de ObjectId dos grupos do usuário.
    Usuário sem chart => []. Com post_id => lista com 0 ou 1 post.
    """
    pipeline = _user_posts_pipeline(user_id, groups, now, post_id)
    return list(db.charts.aggregate(pipeline))


# ---------------------------------------------------------------------------
# READ - admin
# ---------------------------------------------------------------------------

def get_all_posts():
    return list(db.posts.find().sort("created_at", -1))


def get_post_by_id(post_id):
    return db.posts.find_one({"_id": ObjectId(post_id)})


# ---------------------------------------------------------------------------
# UPDATE / DELETE
# ---------------------------------------------------------------------------

def update_post(post_id, set_fields, unset_fields, updated_by):
    """
    set_fields:   dict já validado/limpo pelo controller
    unset_fields: lista de campos a remover do documento
    Retorna matched_count.
    """
    update = {
        "$set": {
            **set_fields,
            "updated_at": datetime.now(timezone.utc),
            "updated_by": ObjectId(updated_by),
        }
    }

    if unset_fields:
        update["$unset"] = {field: "" for field in unset_fields}

    result = db.posts.update_one({"_id": ObjectId(post_id)}, update)

    return result.matched_count


def delete_post(post_id):
    result = db.posts.delete_one({"_id": ObjectId(post_id)})
    return result.deleted_count
