from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from controllers.auth_controller import google_auth_controller,refresh_controller

import os
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]

auth_bp = Blueprint("auth", __name__)
        
@auth_bp.route("/auth/google", methods=["POST"])
def google_auth():

    
    data = request.get_json()
    print(data)

    return google_auth_controller(data)

@auth_bp.route("/auth/refresh", methods=["POST"])
@jwt_required(refresh=True) #Retorna 401 se inválido
def refresh():

    return refresh_controller()



@auth_bp.route("/auth/googletest", methods=["POST"])
def google_login():

    data = request.get_json(silent=True) or {}
    token = data.get("credential")

    if not token:
        return jsonify({"error": "Token não informado"}), 400

    try:
        # Valida assinatura, emissor, validade e audiência
        user = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            GOOGLE_CLIENT_ID
        )

        return jsonify({
            "success": True,
            "user": {
                "id": user["sub"],
                "email": user["email"],
                "name": user.get("name"),
                "picture": user.get("picture"),
                "email_verified": user.get("email_verified")
            }
        }), 200

    except ValueError:
        return jsonify({
            "success": False,
            "error": "Token Google inválido ou expirado"
        }), 401

