from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from werkzeug.exceptions import HTTPException
from middleware.authorization import roles_required
from controllers.storage_controller import upload_images_controller, delete_images_controller

storage_bp = Blueprint("storage", __name__)

@storage_bp.route("/storage/images", methods=["POST"])
@jwt_required()
@roles_required("astrologer", "admin")
def upload_images():
    try:
        files = request.files.getlist("images")
        result = upload_images_controller(files)
        return jsonify({"images": result}), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except HTTPException:
        raise  # deixa o 413 (e outros) chegarem ao errorhandler
    except Exception as e:
        print(f"Erro no upload: {e}")
        return jsonify({"error": "Erro interno ao enviar imagens."}), 500

@storage_bp.route("/storage/images", methods=["DELETE"])
@jwt_required()
@roles_required("astrologer", "admin")
def delete_images():
    try:
        data = request.get_json(silent=True) or {}
        result = delete_images_controller(data.get("public_ids"))
        return jsonify(result), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except HTTPException:
        raise
    except Exception as e:
        print(f"Erro no delete: {e}")
        return jsonify({"error": "Erro interno ao excluir imagens."}), 500