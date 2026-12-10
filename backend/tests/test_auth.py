from app.extensions import db
from app.models.auth import RoleEnum
from app.services.auth_service import create_user


def test_health(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_login_and_me(client, app):
    with app.app_context():
        create_user("t@t.com", "Password123!", "Test", RoleEnum.AGENT)

    res = client.post(
        "/api/v1/auth/login", json={"email": "t@t.com", "password": "Password123!"}
    )
    assert res.status_code == 200
    body = res.get_json()
    assert "access_token" in body
    assert body["user"]["roles"] == ["agent"]


def test_login_wrong_password(client, app):
    with app.app_context():
        create_user("t@t.com", "Password123!", "Test", RoleEnum.AGENT)
    res = client.post(
        "/api/v1/auth/login", json={"email": "t@t.com", "password": "wrong"}
    )
    assert res.status_code == 401


def test_register_disabled_by_default(client):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "x@x.com", "password": "Password123!", "display_name": "X"},
    )
    assert res.status_code == 403
