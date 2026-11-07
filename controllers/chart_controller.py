from bson import ObjectId
from flask_jwt_extended import get_jwt_identity
from services.chart_service import calculate_chart
from models.chart_model import update_chart


def generate_chart(data):

    #data = request.json
    
    chart = calculate_chart(data)

    return chart
    

def edit_chart(data, is_admin=False):
    
    natal_chart_id = data.get("natal_chart_id")
    
    if not natal_chart_id:
        return {"error": "natal_chart_id é obrigatório."}, 400

    if is_admin:
        # O decorator da rota já autorizou o administrador.
        user_id = data.get("user_id")

        if not user_id:
            return {
                "error": "user_id é obrigatório para a atualização administrativa."
            }, 400
    else:
        # Usuário comum: identidade extraída do JWT.
        user_id = get_jwt_identity()

        if not user_id:
            return {
                "error": "Não foi possível identificar o usuário autenticado."
            }, 401

    # Continue com a validação dos IDs,
    # o cálculo e a atualização do mapa.

    # Valida os IDs
    try:
        ObjectId(user_id)
        ObjectId(natal_chart_id)
    except Exception:
        return {
            "error": "user_id ou natal_chart_id inválido."
        }, 400

    # Impede que um usuário edite o mapa de outro usuário
    jwt_user_id = get_jwt_identity()

    if str(jwt_user_id) != str(user_id):
        return {"error": "Você não tem permissão para editar este mapa."}, 403

    # Valida os dados necessários para calcular o mapa
    required_fields = [
        "nickname",
        "day",
        "month",
        "year",
        "hour",
        "minute",
        "lat",
        "lng",
        "tz_str",
        "local",
        "typePlace"
    ]

    missing_fields = [
        field for field in required_fields
        if field not in data or data[field] is None
        or data[field] == ""
    ]

    if missing_fields:
        return {
            "error": "Dados incompletos.",
            "missing_fields": missing_fields
        }, 400

    # Prepara os dados para o cálculo
    try:
        chart_input = {
            "nickname": data["nickname"],
            "day": int(data["day"]),
            "month": int(data["month"]),
            "year": int(data["year"]),
            "hour": int(data["hour"]),
            "minute": int(data["minute"]),
            "lat": float(data["lat"]),
            "lng": float(data["lng"]),
            "tz_str": data["tz_str"],
            "local": data["local"],
            "typePlace": data["typePlace"],
            "unknownTime": data.get("unknownTime")
        }
    except (ValueError, TypeError):
        return {
            "error": "Os dados numéricos informados são inválidos."
        }, 400

    # Calcula o mapa atualizado
    try:
        chart_data = calculate_chart(chart_input)
    except Exception as e:
        print("ERRO AO CALCULAR MAPA:", repr(e))
        return {
            "error": "Não foi possível calcular o mapa natal."
        }, 422

    # Atualiza o documento existente na coleção charts
    try:
        updated_chart = update_chart(
            user_id,
            natal_chart_id,
            chart_data
        )
    except Exception as e:
        print("ERRO AO ATUALIZAR MAPA:", repr(e))
        return {
            "error": "Não foi possível atualizar o mapa natal."
        }, 500

    if updated_chart is None:
        return {
            "error": "Mapa não encontrado para este usuário."
        }, 404

    # Serializa os ObjectIds para JSON
    response = dict(chart_data)
    response["_id"] = str(updated_chart["_id"])
    response["user_id"] = str(updated_chart["user_id"])
    response["created_at"] = updated_chart["created_at"].isoformat()

    return response, 200


