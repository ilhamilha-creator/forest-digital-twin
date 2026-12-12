import os

from flask import Flask, jsonify
from flask_cors import CORS

from app.api import admin as admin_bp
from app.api import alerts as alerts_bp
from app.api import auth as auth_bp
from app.api import command as command_bp
from app.api import data as data_bp
from app.api import iot as iot_bp
from app.api import assistant as assistant_bp
from app.api import ml as ml_bp
from app.api import reports as reports_bp
from app.config import config_by_name
from app.extensions import db, jwt, limiter, migrate


def create_app(
    config_name: str | None = None, settings: dict | None = None
) -> Flask:
    config_name = config_name or os.environ.get("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name["development"]))
    if settings:
        app.config.update(settings)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    CORS(
        app,
        origins=app.config["CORS_ORIGINS"],
        supports_credentials=True,
    )

    app.register_blueprint(auth_bp.bp)
    app.register_blueprint(data_bp.bp)
    app.register_blueprint(alerts_bp.bp)
    app.register_blueprint(admin_bp.bp)
    app.register_blueprint(command_bp.bp)
    app.register_blueprint(iot_bp.bp)
    app.register_blueprint(ml_bp.bp)
    app.register_blueprint(reports_bp.bp)
    app.register_blueprint(assistant_bp.bp)

    @app.get("/api/v1/health")
    def health():
        return jsonify({"status": "ok", "service": "forest-digital-twin-api"})

    @app.errorhandler(429)
    def ratelimit_handler(e):
        return jsonify({"error": "rate_limited"}), 429

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "not_found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "internal_error"}), 500

    return app
