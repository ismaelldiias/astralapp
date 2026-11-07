from flask import Blueprint, request, jsonify
from controllers.chart_controller import generate_chart, edit_chart
from flask_jwt_extended import jwt_required
from middleware.authorization import roles_required

chart_bp = Blueprint("chart", __name__)

# Criar mapa natal
@chart_bp.route("/generate-chart", methods=["POST"])
@jwt_required()
def generate():
    try:
        data = request.get_json()

        if not data:
            return jsonify({
                "error": "Corpo da requisição vazio."
            }), 400

        result = generate_chart(data)
        return jsonify(result), 200

    except Exception as e:
        print("ERRO AO GERAR MAPA:", repr(e))
        return jsonify({
            "error": "Erro interno ao gerar o mapa natal."
        }), 500

# Usuário atualiza o próprio mapa natal
@chart_bp.route("/generate-chart", methods=["PUT"])
@jwt_required()
def edit():
    try:
        data = request.get_json()

        if not data:
            return jsonify({
                "error": "Corpo da requisição vazio."
            }), 400

        result, status_code = edit_chart(data, is_admin=False)

        return jsonify(result), status_code

    except Exception as e:
        print("ERRO AO EDITAR MAPA:", repr(e))
        return jsonify({
            "error": "Erro interno ao editar o mapa natal."
        }), 500

# Administrador atualiza o mapa natal de qualquer usuário
@chart_bp.route("/admin/generate-chart", methods=["PUT"])
@jwt_required()
@roles_required("admin")
def admin_edit():
    try:
        data = request.get_json()

        if not data:
            return jsonify({
                "error": "Corpo da requisição vazio."
            }), 400

        result, status_code = edit_chart(data, is_admin=True)

        return jsonify(result), status_code

    except Exception as e:
        print("ERRO AO EDITAR MAPA COMO ADMIN:", repr(e))
        return jsonify({
            "error": "Erro interno ao editar o mapa natal."
        }), 500