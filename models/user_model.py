from database.db import db
from bson import ObjectId
from datetime import datetime, timezone
from models.notification_model import _build_notification, _push_payload

def create_user(data):
    new_user = {
        "created_at": datetime.now(timezone.utc),
        "notifications": [
            _build_notification(
                title="Bem-vindo ao AstralApp!",
                message="Sua conta foi criada com sucesso. Seja bem-vindo!",
                type_="WELCOME"
            )
        ],
        **data,
    }
    result = db.users.insert_one(new_user)
    return {"user_id": str(result.inserted_id)}

def get_user_by_email(user_email):
    return db.users.find_one({"email": user_email})


def get_user_by_google(google_id, provider):
    return db.users.find_one({
        "googleId": google_id,
        "provider": provider
    })


def get_user_by_id(user_id):
    try:
        return db.users.find_one({"_id": ObjectId(user_id)})
    except Exception as e:
        print(f"Erro ao buscar user_id: {e}")
        return None


#PRA QUANDO O EMAIL MUDAR NO GOOGLE, SENDO A MESMA CONTA
def sync_google_data(db_user, google_data):
    update = {}

    if db_user.get("email") != google_data["email"]:
        update["email"] = google_data["email"]

    if update:
        db.users.update_one(
            {"_id": db_user["_id"]},
            {"$set": update}
        )


def complete_user_profile(user_id, nickname, chart_id, role="user"):
    """Marca o perfil como completo e vincula o mapa natal."""
    return update_user(
        user_id,
        {
            "nickname": nickname,
            "natal_chart_id": chart_id,
            "role": role,
            "isProfileComplete": True,
            "isActive": True,
        }
    )


def update_user(user_id, data):
    new_data = {
        "update_at": datetime.now(timezone.utc),
        **data,
    }

    update_operation = {
        "$set": new_data
    }

    # Atualização de perfil
    if any(field in data for field in [
        "nickname",
        "email",
        "isProfileComplete"
    ]):
        notification = _build_notification(
            title="Perfil atualizado!",
            message="Seus dados foram atualizados com sucesso.",
            type_="PROFILE_UPDATED"
        )

        update_operation.update(
            _push_payload(notification)
        )
        
    # Alteração de role
    elif "role" in data:
        if data["role"] == "astrologer":
            title = "Parabéns! Você agora é astrólogo!"
            message = "Seu perfil foi atualizado e você agora tem acesso às funcionalidades de astrólogo."
        elif data["role"] == "user":
            title = "Permissão atualizada!"
            message = "Sua conta voltou a ter o perfil de usuário."

        notification = _build_notification(
            title=title,
            message=message,
            type_="ROLE_CHANGED",
            data={"role": data["role"]}
        )

        update_operation.update(
            _push_payload(notification)
        )

    return db.users.update_one(
        {"_id": ObjectId(user_id)},
        update_operation
    )

def delete_user(user_id):
    """Remove o usuário. Retorna True se algum documento foi apagado."""
    result = db.users.delete_one({"_id": ObjectId(user_id)})
    return result.deleted_count > 0


def nickname_taken(nickname, exclude_user_id=None):
    """
    Verifica se já existe OUTRO usuário com esse nickname (case-insensitive).
    exclude_user_id evita conflito do usuário com ele mesmo.
    """
    query = {"nickname": nickname}

    if exclude_user_id:
        query["_id"] = {"$ne": ObjectId(exclude_user_id)}

    return db.users.find_one(
        query,
        {"_id": 1},
        collation={"locale": "en", "strength": 2}
    ) is not None
    
    
# Essa consulta retorna somente o campo groups e o _id, que o MongoDB inclui por padrão.
# Se o usuário não existir, retorna None. Se existir, mas não tiver grupos, retorna uma lista vazia.
def get_user_groups_by_id(user_id):
    user = db.users.find_one(
        {"_id": ObjectId(user_id)},
        {"groups": 1}
    )

    if not user:
        return None

    return user.get("groups", [])


# ---------------------------------------------------------------------------
# ADMIN
# ---------------------------------------------------------------------------

def _groups_lookup_stages():
    """
    Etapas de aggregation que trocam o array de IDs em users.groups
    pelos NAMEs correspondentes na collection groups.

    O $convert aceita tanto IDs salvos como string quanto como ObjectId.
    """
    return [
        {
            "$addFields": {
                "_groupIds": {
                    "$map": {
                        "input": {"$ifNull": ["$groups", []]},
                        "as": "g",
                        "in": {
                            "$convert": {
                                "input": "$$g",
                                "to": "objectId",
                                "onError": "$$g",
                                "onNull": None
                            }
                        }
                    }
                }
            }
        },
        {
            "$lookup": {
                "from": "groups",
                "localField": "_groupIds",
                "foreignField": "_id",
                "as": "_groupDocs"
            }
        },
        {
            "$addFields": {
                "groups": {
                    "$map": {
                        "input": "$_groupDocs",
                        "as": "g",
                        "in": "$$g.name"
                    }
                }
            }
        }
    ]


def _serialize_user(user):
    """Converte ObjectIds para string."""
    user["_id"] = str(user["_id"])
    if user.get("natal_chart_id") is not None:
        user["natal_chart_id"] = str(user["natal_chart_id"])
    return user


def get_users_admin():
    """Lista de usuários: _id, email, role, groups (nomes), nickname."""
    pipeline = _groups_lookup_stages() + [
        {
            "$project": {
                "_id": 1,
                "email": 1,
                "role": 1,
                "nickname": 1,
                "groups": 1,
                "isActive": 1,
            }
        }
    ]
    return [_serialize_user(u) for u in db.users.aggregate(pipeline)]


def get_user_admin_by_id(user_id):
    """Dados de um usuário (sem googleId), com groups como lista de nomes."""
    pipeline = [{"$match": {"_id": ObjectId(user_id)}}] + _groups_lookup_stages() + [
        {
            "$project": {
                "_id": 1,
                "email": 1,
                "role": 1,
                "nickname": 1,
                "groups": 1,
                "provider": 1,
                "isProfileComplete": 1,
                "isActive": 1,
                "natal_chart_id": 1
            }
        }
    ]
    result = list(db.users.aggregate(pipeline))
    return _serialize_user(result[0]) if result else None


def deactivate_users(user_ids):
    """Inativa vários usuários de uma vez (update_many)."""
    object_ids = [ObjectId(i) for i in user_ids]
    result = db.users.update_many(
        {"_id": {"$in": object_ids}},
        {"$set": {"isActive": False}}
    )
    return {
        "matched": result.matched_count,
        "modified": result.modified_count
    }

def activate_users(user_ids):
    """Inativa vários usuários de uma vez (update_many)."""
    object_ids = [ObjectId(i) for i in user_ids]
    result = db.users.update_many(
        {"_id": {"$in": object_ids}},
        {"$set": {"isActive": True}}
    )
    return {
        "matched": result.matched_count,
        "modified": result.modified_count
    }
