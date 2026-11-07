# models/statistics_model.py
from datetime import datetime, timedelta

from database.db import db

# ----------------------------------------------------------------------
# CONFIGURAÇÃO
# ----------------------------------------------------------------------

# Valores possíveis do campo "type" em posts. AJUSTE se o seu banco usar
# outros nomes (a comparação é feita com $in, exatamente como escrito aqui).
ARTICLE_TYPES = ["ARTICLE"]
VIDEO_TYPES = ["YOUTUBE_VIDEO"]

NEW_DAYS = 7
TOP_POSTS_LIMIT = 10

# Posicionamentos astrológicos da StatisticsUserScreen
# (planetas + Ascendente = casa 1 + Meio do Céu = casa 10)
PLANET_POSITIONS = [f"PL{i:02d}" for i in range(1, 11)]
HOUSE_POSITIONS = ["CS01", "CS10"]
POSITIONS = PLANET_POSITIONS + HOUSE_POSITIONS
SIGN_IDS = [f"{i:02d}" for i in range(1, 13)]


# ----------------------------------------------------------------------
# AUXILIARES
# ----------------------------------------------------------------------

def _since_new():
    return datetime.utcnow() - timedelta(days=NEW_DAYS)


def _created_after(field, since):
    """
    created_at pode estar salvo como datetime OU como string ISO.
    O Mongo só compara valores do mesmo tipo, então um $or cobre os dois.
    """
    return {
        "$or": [
            {field: {"$gte": since}},
            {field: {"$gte": since.isoformat()}},
        ]
    }


def _chart_categories_pipeline(user_match):
    """
    Parte comum: users (filtrados) -> chart -> lista de categorias.

    PLXXSGXXCSXX salvo no mapa também gera, só na consulta:
      - PLXXSGXX
      - PLXXCSXX
    """
    full_pl = {
        "$filter": {
            "input": "$cats",
            "as": "c",
            "cond": {
                "$regexMatch": {
                    "input": "$$c",
                    "regex": r"^PL\d{2}SG\d{2}CS\d{2}$",
                }
            },
        }
    }

    return [
        {"$match": {**user_match, "natal_chart_id": {"$ne": None}}},
        {
            "$lookup": {
                "from": "charts",
                "localField": "natal_chart_id",
                "foreignField": "_id",
                "as": "chart",
            }
        },
        {"$unwind": "$chart"},
        {"$project": {"cats": {"$ifNull": ["$chart.categories", []]}}},
        {
            "$project": {
                # $setUnion remove duplicadas: cada mapa conta 1x por código
                "cats": {
                    "$setUnion": [
                        "$cats",
                        {
                            "$map": {
                                "input": full_pl,
                                "as": "c",
                                "in": {"$substrCP": ["$$c", 0, 8]},
                            }
                        },
                        {
                            "$map": {
                                "input": full_pl,
                                "as": "c",
                                "in": {
                                    "$concat": [
                                        {"$substrCP": ["$$c", 0, 4]},
                                        {"$substrCP": ["$$c", 8, 4]},
                                    ]
                                },
                            }
                        },
                    ]
                }
            }
        },
        {"$unwind": "$cats"},
    ]


def count_codes(codes, user_match):
    """Retorna {codigo: ocorrencias} para os códigos pedidos."""
    pipeline = _chart_categories_pipeline(user_match) + [
        {"$match": {"cats": {"$in": codes}}},
        {"$group": {"_id": "$cats", "count": {"$sum": 1}}},
    ]

    return {doc["_id"]: doc["count"] for doc in db.users.aggregate(pipeline)}


# ----------------------------------------------------------------------
# BUSCA (StatisticsSearchScreen)
# ----------------------------------------------------------------------

def search_categories(codes):
    """Só considera mapas de usuários ativos."""
    active = {"isActive": True}

    counts = count_codes(codes, active)
    total_charts = db.users.count_documents(
        {**active, "natal_chart_id": {"$ne": None}}
    )

    return {
        "total_charts": total_charts,
        "results": [{"code": c, "count": counts.get(c, 0)} for c in codes],
    }


# ----------------------------------------------------------------------
# USUÁRIOS (StatisticsUserScreen)
# ----------------------------------------------------------------------

def _user_filter_match(filter_key):
    if filter_key == "ativos":
        return {"isActive": True}
    if filter_key == "inativos":
        return {"isActive": False}
    if filter_key == "novos":
        return _created_after("created_at", _since_new())
    return {}  # total


def get_users_statistics(filter_key):
    since = _since_new()

    counts = {
        "total": db.users.count_documents({}),
        "ativos": db.users.count_documents({"isActive": True}),
        "inativos": db.users.count_documents({"isActive": False}),
        "novos": db.users.count_documents(_created_after("created_at", since)),
    }

    user_match = _user_filter_match(filter_key)

    # PLXXSGXX (planetas) e CSXXSGXX (Ascendente = CS01, Meio do Céu = CS10)
    codes = [f"{p}SG{s}" for p in PLANET_POSITIONS for s in SIGN_IDS]
    codes += [f"{h}SG{s}" for h in HOUSE_POSITIONS for s in SIGN_IDS]

    found = count_codes(codes, user_match)

    positions = [
        {
            "position": position,
            "signs": [
                {"sign": s, "count": found.get(f"{position}SG{s}", 0)}
                for s in SIGN_IDS
            ],
        }
        for position in POSITIONS
    ]

    charts_count = db.users.count_documents(
        {**user_match, "natal_chart_id": {"$ne": None}}
    )

    return {
        "counts": counts,
        "charts_count": charts_count,
        "positions": positions,
    }


# ----------------------------------------------------------------------
# POSTS (StatisticsPostScreen)
# ----------------------------------------------------------------------

def _post_filter_match(filter_key):
    if filter_key == "artigos":
        return {"type": {"$in": ARTICLE_TYPES}}
    if filter_key == "videos":
        return {"type": {"$in": VIDEO_TYPES}}
    if filter_key == "novos":
        return _created_after("created_at", _since_new())
    return {}  # total


def get_posts_statistics(filter_key):
    since = _since_new()

    counts = {
        "total": db.posts.count_documents({}),
        "artigos": db.posts.count_documents({"type": {"$in": ARTICLE_TYPES}}),
        "videos": db.posts.count_documents({"type": {"$in": VIDEO_TYPES}}),
        "novos": db.posts.count_documents(_created_after("created_at", since)),
    }

    pipeline = [
        {"$match": _post_filter_match(filter_key)},
        {
            "$lookup": {
                "from": "post_views",
                "let": {"pid": "$_id"},
                "pipeline": [
                    {"$match": {"$expr": {"$eq": ["$post_id", "$$pid"]}}},
                    {"$count": "n"},
                ],
                "as": "v",
            }
        },
        {
            "$project": {
                "title": 1,
                "type": 1,
                "views": {"$ifNull": [{"$arrayElemAt": ["$v.n", 0]}, 0]},
            }
        },
        {"$sort": {"views": -1, "title": 1}},
        {"$limit": TOP_POSTS_LIMIT},
    ]

    posts = []
    for doc in db.posts.aggregate(pipeline):
        post_type = "video" if doc.get("type") in VIDEO_TYPES else "artigo"
        posts.append(
            {
                "id": str(doc["_id"]),
                "title": doc.get("title", ""),
                "type": post_type,
                "views": doc["views"],
            }
        )

    return {"counts": counts, "posts": posts}
