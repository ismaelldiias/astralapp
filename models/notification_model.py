from datetime import datetime, timezone

from bson import ObjectId

from database.db import db

# Notificações ficam embutidas em users.notifications (array).
# Mantém só as N mais recentes por usuário para o documento não crescer sem limite.
MAX_NOTIFICATIONS_PER_USER = 100

# Tipos usados no app (espelha NotificationType do front)
NOTIFICATION_TYPES = ("NEW_POST", "WELCOME", "PROFILE_UPDATED", "ROLE_CHANGED")


def _build_notification(title, message, type_, data=None):
    notification = {
        "id": str(ObjectId()),
        "title": title,
        "message": message,
        "type": type_,
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "isReaded": False,
    }

    if data:
        notification["data"] = data

    return notification


def _push_payload(notification):
    return {
        "$push": {
            "notifications": {
                "$each": [notification],
                "$slice": -MAX_NOTIFICATIONS_PER_USER,
            }
        }
    }


# ----------------------------------------------------------------------
# LEITURA / ATUALIZAÇÃO (usadas pelas rotas)
# ----------------------------------------------------------------------

def get_user_notifications(user_id):
    user = db.users.find_one(
        {"_id": ObjectId(user_id)},
        {"notifications": 1}
    )

    if user is None:
        return None

    notifications = user.get("notifications", [])

    # created_at é ISO 8601 em UTC, então ordenar como string funciona
    return sorted(notifications, key=lambda n: n.get("created_at", ""), reverse=True)


def mark_notifications_as_read(user_id, notification_ids):
    return db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"notifications.$[n].isReaded": True}},
        array_filters=[{"n.id": {"$in": notification_ids}}]
    )


# ----------------------------------------------------------------------
# FUNÇÕES INTERNAS (sem rota) - chame de dentro de outros controllers
# ----------------------------------------------------------------------

def notify_user(user_id, title, message, type_, data=None):
    """Notifica um único usuário. Ex.: boas-vindas, perfil atualizado, role alterada."""
    notification = _build_notification(title, message, type_, data)

    return db.users.update_one(
        {"_id": ObjectId(user_id)},
        _push_payload(notification)
    )


def notify_users(title, message, type_, data=None,
                 user_ids=None, exclude_user_id=None, extra_filter=None):
    """
    Notifica vários usuários de uma vez.
    - user_ids: lista de ids; se None, notifica TODOS os usuários
    - exclude_user_id: não notifica esse usuário (ex.: o autor do post)
    - extra_filter: filtro Mongo extra (ex.: {"is_active": True})
    """
    notification = _build_notification(title, message, type_, data)

    query = dict(extra_filter or {})
    id_conditions = {}

    if user_ids is not None:
        id_conditions["$in"] = [ObjectId(u) for u in user_ids]

    if exclude_user_id is not None:
        id_conditions["$ne"] = ObjectId(exclude_user_id)

    if id_conditions:
        query["_id"] = id_conditions

    return db.users.update_many(query, _push_payload(notification))


def notify_new_post(post_id, title="Novo conteúdo para você!",
                    message="Um novo post foi publicado. Confira!",
                    exclude_user_id=None, extra_filter=None,
                    user_ids=None):

    """Avisa usuários específicos ou todos sobre um novo post."""

    return notify_users(
        title=title,
        message=message,
        type_="NEW_POST",
        data={"post_id": str(post_id)},
        user_ids=user_ids,
        exclude_user_id=exclude_user_id,
        extra_filter=extra_filter,
    )
