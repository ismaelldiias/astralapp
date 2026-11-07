import os
from flask import request, jsonify
from flask_jwt_extended import (
    get_jwt,
    jwt_required,
    get_jwt_identity,
    create_access_token,
    create_refresh_token
)
from database.db import db
from bson import ObjectId

from models.user_model import create_user,get_user_by_google,get_user_by_id, sync_google_data
from models.chart_model import get_chart_by_id
from models.notification_model import get_user_notifications

from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]

def generate_tokens(user):
    
    identity = str(user["_id"])

    #Pega o valor de role dentro de claims. Se não existir, usa "user" como valor padrão.
    claims = { "role": user.get("role", "user") }

    access_token = create_access_token(
        identity=identity,
        additional_claims=claims
    )

    refresh_token = create_refresh_token(
        identity=identity,
        additional_claims=claims
    )

    return access_token, refresh_token


def google_auth_controller(data):

    credential = data.get("credential")

    # ==========================================
    # FLUXO DE TESTE
    # ==========================================

    test_users = {
        "test_user": {
            "provider": "test",
            "google_id": "1",
            "email": "user@email.com"
        },
        "test_astrologer": {
            "provider": "test",
            "google_id": "2",
            "email": "astrologer@email.com"
        },
        "test_admin": {
            "provider": "test",
            "google_id": "3",
            "email": "admin@email.com"
        }
    }

    if credential in test_users:

        test_user = test_users[credential]

        provider = test_user["provider"]
        google_id = test_user["google_id"]
        email = test_user["email"]

    # ==========================================
    # FLUXO REAL DO GOOGLE
    # ==========================================

    else:

        if not credential:
            return jsonify({
                "error": "Token não informado"
            }), 400

        try:
            user = id_token.verify_oauth2_token(
                credential,
                google_requests.Request(),
                GOOGLE_CLIENT_ID
            )

            provider = "google"
            google_id = user["sub"]
            email = user["email"]

        except ValueError:
            return jsonify({
                "success": False,
                "error": "Token Google inválido ou expirado"
            }), 401
    

    user = get_user_by_google(google_id, provider)
    
    # 1. usuário não existe → cria
    if not user:

        user_id = create_user({
            "provider": provider,
            "googleId": google_id,
            "email": email,
            "isProfileComplete": False,
            "role": "user",
            "groups": []
        })
        
        user = get_user_by_id(user_id["user_id"])
        notifications = get_user_notifications(str(user["_id"]))
        access_token, refresh_token = generate_tokens(user)

        return jsonify({
            "user": {
                "user_id": str(user["_id"]),
                "email": user["email"],
                "isProfileComplete": user["isProfileComplete"],
                "role": user["role"],
                "groups": user["groups"],
                "notifications": notifications or []
            },
            "access_token": access_token,
            "refresh_token": refresh_token
        }), 200

    notifications = get_user_notifications(str(user["_id"]))
    access_token, refresh_token = generate_tokens(user)

    # 2. usuário existe mas perfil não completo
    if not user.get("isProfileComplete"):

        return jsonify({
            "user": {
                "user_id": str(user["_id"]),
                "email": user["email"],
                "isProfileComplete": user["isProfileComplete"],
                "role": user["role"],
                "groups": user["groups"],
                "notifications": notifications or []
            },
            "access_token": access_token,
            "refresh_token": refresh_token
        }), 200

    # 3. usuário completo → login normal
    sync_google_data(user, {
        "email": email
    })
    
    # Busca o mapa salvo
    saved_chart = get_chart_by_id(str(user["natal_chart_id"]))

    if not saved_chart:
        return {
            "error": "Não foi possível recuperar o mapa natal."
        }, 500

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
                "natal_chart_id": str(user["natal_chart_id"]),
                "nickname": user["nickname"],
                "email": user["email"],
                "isProfileComplete": user["isProfileComplete"],
                "role": user["role"],
                "groups": user["groups"],
                "notifications": notifications or [],
                "astroProfile": astro_profile
            },
        "access_token": access_token,
        "refresh_token": refresh_token
    }), 200
        
    
def refresh_controller():
    identity = get_jwt_identity()
    claims = get_jwt()

    new_access_token = create_access_token(
        identity=identity,
        additional_claims={
            "role": claims.get("role", "user")
        }
    )

    return jsonify({
        "access_token": new_access_token
    }), 200
    
