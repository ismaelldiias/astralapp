# controllers/statistics_controller.py
import re

from flask import jsonify, request

from models.statistics_model import (
    search_categories,
    get_users_statistics,
    get_posts_statistics,
)

USER_FILTERS = {"total", "ativos", "inativos", "novos"}
POST_FILTERS = {"total", "artigos", "videos", "novos"}

MAX_CODES = 2000

# AP01PL01PL02 | PL01SG05CS04 | PL01SG05 | PL01CS04 | CS04SG05
CODE_REGEX = re.compile(
    r"^(AP\d{2}PL\d{2}PL\d{2}"
    r"|PL\d{2}(SG\d{2}CS\d{2}|SG\d{2}|CS\d{2})"
    r"|CS\d{2}SG\d{2})$"
)


def search_statistics_controller():
    data = request.get_json(silent=True) or {}
    codes = data.get("codes")

    if not isinstance(codes, list) or not codes:
        return jsonify({"error": "Informe ao menos uma categoria"}), 400

    if not all(isinstance(c, str) and CODE_REGEX.match(c) for c in codes):
        return jsonify({"error": "Categorias inválidas"}), 400

    # remove duplicadas mantendo a ordem
    codes = list(dict.fromkeys(codes))

    if len(codes) > MAX_CODES:
        return jsonify(
            {"error": f"Máximo de {MAX_CODES} categorias por consulta"}
        ), 400

    try:
        return jsonify(search_categories(codes)), 200
    except Exception:
        return jsonify({"error": "Erro ao consultar estatísticas"}), 500


def users_statistics_controller():
    filter_key = request.args.get("filter", "total")

    if filter_key not in USER_FILTERS:
        return jsonify({"error": "Filtro inválido"}), 400

    try:
        return jsonify(get_users_statistics(filter_key)), 200
    except Exception:
        return jsonify({"error": "Erro ao consultar estatísticas"}), 500


def posts_statistics_controller():
    filter_key = request.args.get("filter", "total")

    if filter_key not in POST_FILTERS:
        return jsonify({"error": "Filtro inválido"}), 400

    try:
        return jsonify(get_posts_statistics(filter_key)), 200
    except Exception:
        return jsonify({"error": "Erro ao consultar estatísticas"}), 500
