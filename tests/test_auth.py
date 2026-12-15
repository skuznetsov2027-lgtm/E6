import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_full_auth_cycle(client: AsyncClient):
    user_data = {
        "email": "testuser@example.com",
        "password": "StrongPassword123!",
        "full_name": "Test User"
    }

    # 1. Реєстрація
    reg_res = await client.post("/api/v1/auth/register", json=user_data)
    assert reg_res.status_code == 201
    assert "password" not in reg_res.json()

    # 2. Доступ до захищеного ендпоінту без токена -> 401
    unauth_res = await client.get("/api/v1/projects")
    assert unauth_res.status_code == 401

    # 3. Вхід (отримання пари access / refresh)
    login_res = await client.post(
        "/api/v1/auth/login",
        data={"username": user_data["email"], "password": user_data["password"]},
    )
    assert login_res.status_code == 200
    tokens = login_res.json()
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    # 4. Доступ до захищеного ендпоінту з валідним access_token -> 200
    auth_headers = {"Authorization": f"Bearer {access_token}"}
    protected_res = await client.get("/api/v1/projects", headers=auth_headers)
    assert protected_res.status_code == 200

    # 5. Оновлення пари токенів (Refresh)
    refresh_res = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 200
    new_tokens = refresh_res.json()
    new_access = new_tokens["access_token"]
    new_refresh = new_tokens["refresh_token"]

    # Старий refresh_token більше не дійсний (Token Rotation)
    old_refresh_res = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert old_refresh_res.status_code == 401

    # 6. Вихід із системи (Logout та відкликання токена)
    logout_res = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_refresh},
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert logout_res.status_code == 204

    # Відкликаний refresh_token більше не працює -> 401
    after_logout_res = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_refresh},
    )
    assert after_logout_res.status_code == 401