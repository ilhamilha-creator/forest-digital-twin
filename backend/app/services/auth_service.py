from flask_jwt_extended import create_access_token, create_refresh_token
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.auth import Role, RoleEnum, User


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(user: User, password: str) -> bool:
    return check_password_hash(user.password_hash, password)


def create_tokens(user: User) -> dict:
    additional_claims = {"roles": user.role_names}
    return {
        "access_token": create_access_token(
            identity=str(user.id), additional_claims=additional_claims
        ),
        "refresh_token": create_refresh_token(
            identity=str(user.id), additional_claims=additional_claims
        ),
    }


def get_or_create_roles() -> dict[RoleEnum, Role]:
    roles = {}
    for role_enum in RoleEnum:
        role = Role.query.filter_by(name=role_enum).first()
        if role is None:
            role = Role(name=role_enum)
            db.session.add(role)
        roles[role_enum] = role
    db.session.commit()
    return roles


def create_user(
    email: str, password: str, display_name: str, role: RoleEnum
) -> User:
    roles = get_or_create_roles()
    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        display_name=display_name,
    )
    user.roles.append(roles[role])
    db.session.add(user)
    db.session.commit()
    return user
