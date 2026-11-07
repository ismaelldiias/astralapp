from flask import jsonify

from services.common import ServiceError

def run(action, success_status=200):
    """Executa a ação do service e converte ServiceError em {"error": msg}."""
    try:
        return jsonify(action()), success_status
    except ServiceError as e:
        return jsonify({"error": e.message}), e.status