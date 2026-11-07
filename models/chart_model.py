from database.db import db
from bson import ObjectId
from datetime import datetime, timezone
import re

def _build_chart_document(user_id, chart_data):
    # O chart_service retorna chartInformation e astrologicalPoints.
    chart_information = chart_data.get(
        "chartInformation",
        chart_data.get("chart_information", {})
    )

    # Padroniza o nome do campo conforme o esquema do banco.
    # if chart_information:
        # chart_information = dict(chart_information)

        # if "nickname" in chart_information:
            # chart_information["name"] = chart_information.pop("nickname")

    return {
        "user_id": ObjectId(user_id),
        "astrological_points": chart_data.get(
            "astrologicalPoints",
            chart_data.get("astrological_points", {})
        ),
        "houses": chart_data.get("houses", {}),
        "aspects": chart_data.get("aspects", []),
        "chart_information": chart_information,
        "categories": chart_data.get("categories", []),
        "dst_status": chart_data.get("dst_status", "none")
    }


def create_chart(user_id, chart_data):
    chart_document = _build_chart_document(user_id, chart_data)

    chart_document["created_at"] = datetime.now(timezone.utc)

    result = db.charts.insert_one(chart_document)

    return result.inserted_id


def get_chart_by_id(chart_id):
    try:
        return db.charts.find_one({
            "_id": ObjectId(chart_id)
        })
    except Exception as e:
        print("ERRO AO BUSCAR MAPA:", repr(e))
        return None

def update_chart(user_id, chart_id, chart_data):
    try:
        user_object_id = ObjectId(user_id)
        chart_object_id = ObjectId(chart_id)
    except Exception:
        return None

    chart_document = _build_chart_document(user_id, chart_data)

    # Não modifica user_id, _id ou created_at do documento existente.
    chart_document.pop("user_id", None)

    result = db.charts.update_one(
        {
            "_id": chart_object_id,
            "user_id": user_object_id
        },
        {
            "$set": chart_document
        }
    )

    if result.matched_count == 0:
        return None

    return db.charts.find_one({
        "_id": chart_object_id,
        "user_id": user_object_id
    })
    
def delete_chart(chart_id):
    """Usada para desfazer a criação do mapa se o complete-profile falhar."""
    result = db.charts.delete_one({"_id": ObjectId(chart_id)})
    return result.deleted_count > 0
    

def delete_charts_by_user_id(user_id):
    """
    Remove todos os mapas natais vinculados ao usuário.
    Retorna a quantidade de mapas removidos.
    """
    try:
        result = db.charts.delete_many({
            "user_id": ObjectId(user_id)
        })
        return result.deleted_count

    except Exception as e:
        print("ERRO AO EXCLUIR MAPAS DO USUÁRIO:", repr(e))
        return 0




def get_active_users_by_categories(categories, post_id, id_groups=None):
    """
    Retorna IDs dos usuários ativos que:
    - Possuem pelo menos uma categoria correspondente ao post.
    - Possuem pelo menos um grupo do post, caso seja restrito.
    - Ainda não receberam uma notificação desse post.
    """

    if not categories:
        return []

    # 1. Busca os mapas natais.
    charts = db.charts.find(
        {},
        {
            "user_id": 1,
            "categories": 1
        }
    )

    # 2. Identifica usuários com categorias correspondentes.
    chart_user_ids = set()

    for chart in charts:
        user_categories = set()

        for category in chart.get("categories", []):

            # Identifica o padrão PLXXSGXXCSXX
            match = re.fullmatch(
                r"(PL\d{2})(SG\d{2})(CS\d{2})",
                category
            )

            if match:
                pl, sg, cs = match.groups()

                user_categories.add(category)  # Original
                user_categories.add(pl + sg)  # PLXXSGXX
                user_categories.add(pl + cs)  # PLXXCSXX

            else:
                user_categories.add(category)

        # Basta possuir uma categoria correspondente.
        if user_categories.intersection(categories):
            chart_user_ids.add(chart["user_id"])

    if not chart_user_ids:
        return []

    # 3. Monta filtro dos usuários.
    user_query = {
        "_id": {"$in": list(chart_user_ids)},
        "isActive": True,

        # Não recebeu anteriormente uma notificação desse post.
        "notifications": {
            "$not": {
                "$elemMatch": {
                    "type": "NEW_POST",
                    "data.post_id": str(post_id)
                }
            }
        }
    }

    # 4. Se o post tiver grupos, exige pelo menos um em comum.
    if id_groups:
        group_object_ids = [ObjectId(g) for g in id_groups]

        user_query["groups"] = {
            "$in": group_object_ids
        }

    # 5. Retorna somente os IDs.
    active_users = db.users.find(
        user_query,
        {"_id": 1}
    )

    return [str(user["_id"]) for user in active_users]