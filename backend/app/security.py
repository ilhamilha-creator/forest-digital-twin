from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

from app.extensions import db
from app.models.auth import User


def require_roles(*allowed_roles: str):
    """RBAC decorator — roles are verified server-side from the JWT claims."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            user_roles = set(claims.get("roles", []))
            if not user_roles.intersection(allowed_roles):
                return jsonify({"error": "insufficient_permissions"}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_current_user() -> User | None:
    verify_jwt_in_request(optional=True)
    identity = get_jwt_identity()
    if identity is None:
        return None
    return db.session.get(User, identity)
