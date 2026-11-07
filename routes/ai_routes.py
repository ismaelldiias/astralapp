from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required
from middleware.authorization import roles_required
from controllers.ai_controller import generate_categories_controller
from services.ai_service import AIServiceError

ai_bp = Blueprint("ai", __name__)

@ai_bp.route("/ai/categorize", methods=["POST"])
@jwt_required()
@roles_required("astrologer", "admin")
def categorize():

    try:
        data = request.get_json(silent=True) or {}

        video_id = (data.get("videoId") or "").strip()
        content = (data.get("content") or "").strip()

        if not video_id and not content:
            return jsonify({
                "error": "Informe o texto ou o link do vídeo para categorizar."
            }), 400

        result = generate_categories_controller(
            video_id=video_id or None,
            content=content or None,
        )

        return jsonify(result), 200

    except AIServiceError as e:
        return jsonify({
            "error": e.message,
            "code": e.code,
        }), e.status_code

    except Exception:
        # detalhes só no log do servidor, nunca para o usuário
        current_app.logger.exception("Erro inesperado em /ai/categorize")
        return jsonify({
            "error": "Erro interno ao categorizar o conteúdo."
        }), 500