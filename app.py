import os
from dotenv import load_dotenv

load_dotenv()

import kerykeion
from flask import Flask, jsonify, request
from flask_cors import CORS
from datetime import timedelta
from database.db import db
from flask_jwt_extended import JWTManager

from routes.user_routes import user_bp
from routes.post_routes import post_bp
from routes.chart_routes import chart_bp
from routes.location_routes import location_bp
from routes.auth_routes import auth_bp
from routes.ai_routes import ai_bp
from routes.storage_routes import storage_bp
from routes.group_routes import group_bp
from routes.product_routes import product_bp
from routes.post_view_routes import post_view_bp
from routes.course_routes import course_bp
from routes.notification_routes import notification_bp
from routes.statistics_routes import statistics_bp
from werkzeug.exceptions import RequestEntityTooLarge

app = Flask(__name__)
CORS(app)

app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024 #Requisição inteira pode ter no máximo 50 MB
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(minutes=30)
app.config["JWT_REFRESH_TOKEN_EXPIRES"] = timedelta(days=7)
jwt = JWTManager(app)
    
app.register_blueprint(auth_bp)
app.register_blueprint(user_bp)
app.register_blueprint(post_bp)
app.register_blueprint(chart_bp)
app.register_blueprint(location_bp)
app.register_blueprint(ai_bp)
app.register_blueprint(storage_bp)
app.register_blueprint(group_bp)
app.register_blueprint(product_bp)
app.register_blueprint(post_view_bp)
app.register_blueprint(notification_bp)
app.register_blueprint(course_bp)
app.register_blueprint(statistics_bp)

@app.route('/')
def home():
    return "API Flask está rodando"

@app.errorhandler(RequestEntityTooLarge)
def handle_too_large(e):
    return jsonify({"error": "As imagens somam mais de 50 MB."}), 413

#Define o caminho dos arquivos de efemérides
ephemeris_path = os.path.join(os.path.dirname(kerykeion.__file__), "sweph")
os.environ["SE_EPHE_PATH"] = ephemeris_path

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)