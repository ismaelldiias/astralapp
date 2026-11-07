from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from bson import ObjectId
from pymongo.errors import DuplicateKeyError
from services.chart_service import calculate_chart
from models.chart_model import create_chart, get_chart_by_id, delete_chart,delete_charts_by_user_id
from models.notification_model import get_user_notifications
from models.user_model import (
    get_user_by_id,
    get_users_admin,
    get_user_admin_by_id,
    complete_user_profile,
    deactivate_users,
    activate_users,
    update_user,
    delete_user,
    nickname_taken,
)

ALLOWED_ROLES = {"astrologer", "user"}
NICKNAME_MAX_LENGTH = 30

# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

 
def _rollback_chart(chart_id):
    """Apaga o mapa criado quando o resto do fluxo falha (evita mapa órfão)."""
    try:
        delete_chart(chart_id)
    except Exception as e:
        print("ERRO AO FAZER ROLLBACK DO MAPA:", repr(e))

def _invalid_id_response(user_id):
    if not ObjectId.is_valid(user_id):
        return jsonify({"error": "Invalid user id"}), 400
    return None


def _validate_nickname(value):
    """
    Valida e normaliza o nickname.
    Retorna (nickname, None) se ok, ou (None, resposta_de_erro) se inválido.
    """
    if not isinstance(value, str) or not value.strip():
        return None, (jsonify({"error": "'nickname' is required"}), 400)
 
    nickname = value.strip()
 
    if len(nickname) > NICKNAME_MAX_LENGTH:
        return None, (jsonify({"error": f"Nickname must have at most {NICKNAME_MAX_LENGTH} characters"}), 400)
 
    return nickname, None
    

def _change_nickname(target_user_id, data):
    """Regra única de troca de nickname, usada pelo user e pelo admin."""

    nickname, error = _validate_nickname((data or {}).get("nickname"))

    if error:
        return error

    if not get_user_by_id(target_user_id):
        return jsonify({"error": "User not found"}), 404

    if nickname_taken(nickname, exclude_user_id=target_user_id):
        return jsonify({"error": "Nickname already in use"}), 409

    try:
        update_user(target_user_id, {"nickname": nickname})
    except DuplicateKeyError:
        # corrida entre duas requisições (só acontece se houver índice unique)
        return jsonify({"error": "Nickname already in use"}), 409

    return jsonify({"message": "Nickname updated", "nickname": nickname}), 200


def _build_astro_profile(chart):
    if not chart:
        return None
 
    return {
        "astrologicalPoints": chart.get("astrological_points", {}),
        "houses": chart.get("houses", {}),
        "aspects": chart.get("aspects", []),
        "chartInformation": chart.get("chart_information", {}),
        "categories": chart.get("categories", []),
        "dst_status": chart.get("dst_status", "none")
    }
    
    
# ---------------------------------------------------------------------------
# USER
# ---------------------------------------------------------------------------

def complete_profile_controller(data):
    user_id = get_jwt_identity()
    data = data or {}
 
    # Usuário do token precisa existir
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({"error": "Usuário não encontrado."}), 404
 
    # Evita refazer o perfil (e criar mapas duplicados / sobrescrever a role)
    if user.get("isProfileComplete"):
        return jsonify({"error": "Perfil já foi completado."}), 409
 
    day = data.get("day")
    month = data.get("month")
    year = data.get("year")
    hour = data.get("hour")
    minute = data.get("minute")
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    timezone = data.get("timezone")
    local = data.get("local")
    unknown_time = data.get("unknownTime")
    type_place = data.get("typePlace")
 
    # Valida os dados recebidos
    if not all([
        day is not None,
        month is not None,
        year is not None,
        hour is not None,
        minute is not None,
        latitude is not None,
        longitude is not None,
        timezone,
        local,
        type_place
    ]):
        return jsonify({"error": "Dados incompletos"}), 400
 
    # Valida nickname ANTES de calcular/salvar o mapa
    nickname, error = _validate_nickname(data.get("nickname"))
    if error:
        return error
 
    if nickname_taken(nickname, exclude_user_id=user_id):
        return jsonify({"error": "Nickname already in use"}), 409
 
    # Prepara os dados para o cálculo
    try:
        chart_data = {
            "nickname": nickname,
            "year": int(year),
            "month": int(month),
            "day": int(day),
            "hour": int(hour),
            "minute": int(minute),
            "lng": float(longitude),
            "lat": float(latitude),
            "tz_str": timezone,
            "local": local,
            "unknownTime": unknown_time,
            "typePlace": type_place
        }
    except (TypeError, ValueError):
        return jsonify({"error": "Dados inválidos"}), 400
 
    # Calcula o mapa natal
    try:
        chart = calculate_chart(chart_data)
    except Exception as e:
        print("ERRO AO GERAR MAPA:", repr(e))
        return jsonify({
            "error": "Não foi possível gerar o mapa natal.",
            "details": str(e)
        }), 422
 
    # Salva o mapa na coleção charts
    try:
        chart_id = create_chart(user_id, chart)
    except Exception as e:
        print("ERRO AO SALVAR MAPA:", repr(e))
        return jsonify({"error": "Não foi possível salvar o mapa natal."}), 500
 
    # Atualiza o usuário com a referência ao mapa
    try:
        result = complete_user_profile(
            user_id,
            nickname,
            chart_id,
            role="user" #Sempre como user
        )
 
        if result.matched_count == 0:
            _rollback_chart(chart_id)
            return jsonify({"error": "Usuário não encontrado."}), 404
 
    except DuplicateKeyError:
        # Outro usuário pegou o nickname entre a checagem e o update (índice unique)
        _rollback_chart(chart_id)
        return jsonify({"error": "Nickname already in use"}), 409
 
    except Exception as e:
        print("ERRO AO ATUALIZAR USUÁRIO:", repr(e))
        _rollback_chart(chart_id)
        return jsonify({"error": "Não foi possível atualizar o usuário."}), 500
 
    # Busca o mapa salvo
    saved_chart = get_chart_by_id(chart_id)
    if not saved_chart:
        return jsonify({"error": "Não foi possível recuperar o mapa natal."}), 500
 
    # Busca o usuário atualizado
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({"error": "Não foi possível recuperar o usuário atualizado."}), 500
 
    notifications = get_user_notifications(str(user["_id"]))
 
    # Monta o astroProfile para manter compatibilidade com o frontend
    astro_profile = {
        "astrologicalPoints": saved_chart.get("astrological_points", {}),
        "houses": saved_chart.get("houses", {}),
        "aspects": saved_chart.get("aspects", []),
        "chartInformation": saved_chart.get("chart_information", {}),
        "categories": saved_chart.get("categories", []),
        "dst_status": saved_chart.get("dst_status", "none")
    }
 
    return jsonify({
        "user": {
            "user_id": str(user["_id"]),
            "natal_chart_id": str(chart_id),
            "provider": user.get("provider"),
            "googleId": user.get("googleId"),
            "email": user["email"],
            "nickname": user["nickname"],
            "role": user["role"],
            "isProfileComplete": user["isProfileComplete"],
            "needsProfileCompletion": not user["isProfileComplete"],
            "groups": user.get("groups", []),
            "notifications": notifications or [],
            "astroProfile": astro_profile
        }
    }), 200


def update_my_nickname_controller(data):
    return _change_nickname(get_jwt_identity(), data)


def delete_my_account_controller():
    user_id = get_jwt_identity()

    # Primeiro exclui o usuário
    if not delete_user(user_id):
        return jsonify({"error": "User not found"}), 404

    # Depois tenta excluir seus mapas natais
    deleted_charts = delete_charts_by_user_id(user_id)

    return jsonify({
        "message": "Account deleted",
        "chartsDeleted": deleted_charts
    }), 200


# ---------------------------------------------------------------------------
# ADMIN
# ---------------------------------------------------------------------------

def admin_get_users_controller():
    return jsonify(get_users_admin()), 200


def admin_get_user_controller(user_id):
    invalid = _invalid_id_response(user_id)
    if invalid:
        return invalid
 
    user = get_user_admin_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
 
    # natal_chart_id já vem como string do model. Se get_chart_by_id esperar
    # ObjectId, use get_chart_by_id(ObjectId(chart_id)).
    chart_id = user.get("natal_chart_id")
    chart = get_chart_by_id(chart_id) if chart_id else None
    user["astroProfile"] = _build_astro_profile(chart)
 
    return jsonify(user), 200

def admin_deactivate_users_controller(data):
    
    ids = (data or {}).get("ids")

    if not isinstance(ids, list) or not ids:
        return jsonify({"error": "'ids' must be a non-empty array"}), 400

    invalid = [i for i in ids if not isinstance(i, str) or not ObjectId.is_valid(i)]
    if invalid:
        return jsonify({"error": "Invalid ids", "invalid_ids": invalid}), 400

    # Evita que o admin se inative sem querer
    if get_jwt_identity() in ids:
        return jsonify({"error": "You cannot deactivate yourself"}), 400

    return jsonify(deactivate_users(ids)), 200

    
def admin_activate_users_controller(data):

    ids = (data or {}).get("ids")

    if not isinstance(ids, list) or not ids:
        return jsonify({"error": "'ids' must be a non-empty array"}), 400

    invalid = [i for i in ids if not isinstance(i, str) or not ObjectId.is_valid(i)]
    if invalid:
        return jsonify({"error": "Invalid ids", "invalid_ids": invalid}), 400

    # Evita que o admin se ative sem querer
    if get_jwt_identity() in ids:
        return jsonify({"error": "You cannot activate yourself"}), 400

    return jsonify(activate_users(ids)), 200
    
def admin_update_nickname_controller(user_id, data):
    invalid = _invalid_id_response(user_id)
    if invalid:
        return invalid

    return _change_nickname(user_id, data)


def admin_update_role_controller(user_id, data):
    invalid = _invalid_id_response(user_id)
    if invalid:
        return invalid

    role = (data or {}).get("role")

    if role not in ALLOWED_ROLES:
        return jsonify({
            "error": "Invalid role",
            "allowed_roles": sorted(ALLOWED_ROLES)
        }), 400

    # Evita que o admin tire a própria role e perca o acesso
    if user_id == get_jwt_identity():
        return jsonify({"error": "You cannot change your own role"}), 400

    result = update_user(user_id, {"role": role})

    if result.matched_count == 0:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"message": "Role updated", "role": role}), 200


def admin_delete_user_controller(user_id):
    invalid = _invalid_id_response(user_id)
    if invalid:
        return invalid

    # O admin deve usar DELETE /users/me para apagar a própria conta
    if user_id == get_jwt_identity():
        return jsonify({
            "error": "Use your own account route to delete yourself"
        }), 400

    # Primeiro exclui o usuário
    if not delete_user(user_id):
        return jsonify({"error": "User not found"}), 404

    # Depois tenta excluir os mapas natais
    deleted_charts = delete_charts_by_user_id(user_id)

    return jsonify({
        "message": "User deleted",
        "chartsDeleted": deleted_charts
    }), 200
