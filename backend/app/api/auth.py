from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from app.extensions import limiter
from app.models.auth import RoleEnum, User
from app.services.auth_service import create_tokens, create_user, verify_password

bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


@bp.post("/login")
@limiter.limit("10 per minute")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "email_and_password_required"}), 400

    user = User.query.filter_by(email=email, is_active=True).first()
    if user is None or not verify_password(user, password):
        return jsonify({"error": "invalid_credentials"}), 401

    tokens = create_tokens(user)
    response = jsonify(
        {
            "access_token": tokens["access_token"],
            "user": {
                "id": str(user.id),
                "email": user.email,
                "display_name": user.display_name,
                "roles": user.role_names,
            },
        }
    )
    set_access_cookies(response, tokens["access_token"])
    set_refresh_cookies(response, tokens["refresh_token"])
    return response


@bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    user = User.query.filter_by(id=identity, is_active=True).first()
    if user is None:
        return jsonify({"error": "user_not_found"}), 401
    tokens = create_tokens(user)
    response = jsonify({"access_token": tokens["access_token"]})
    set_access_cookies(response, tokens["access_token"])
    set_refresh_cookies(response, tokens["refresh_token"])
    return response


@bp.post("/logout")
def logout():
    response = jsonify({"ok": True})
    unset_jwt_cookies(response)
    return response


@bp.post("/register")
@limiter.limit("5 per minute")
def register():
    """Admin-only user creation is handled by /api/v1/admin/users.
    This endpoint is kept for the seeded demo accounts only and disabled
    unless ALLOW_SELF_REGISTER=true."""
    import os

    if os.environ.get("ALLOW_SELF_REGISTER", "false").lower() != "true":
        return jsonify({"error": "self_registration_disabled"}), 403

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    display_name = (data.get("display_name") or "").strip()
    role_raw = (data.get("role") or RoleEnum.AGENT.value).strip().lower()

    if not email or len(password) < 8 or not display_name:
        return (
            jsonify(
                {"error": "invalid_input", "detail": "email, password>=8, display_name required"}
            ),
            400,
        )
    try:
        role = RoleEnum(role_raw)
    except ValueError:
        return jsonify({"error": "invalid_role"}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email_already_exists"}), 409

    user = create_user(email, password, display_name, role)
    return jsonify({"id": str(user.id), "email": user.email}), 201
