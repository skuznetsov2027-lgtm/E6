from fastapi.middleware.cors import CORSMiddleware
from httpx import AsyncClient

from app.main import app


async def test_cors_and_security_headers(client: AsyncClient) -> None:
    """Перевірка політики CORS для дозволеного/забороненого домену та захисних заголовків."""
    # Беремо перший дозволений Origin із конфігурації CORSMiddleware
    cors_middleware = next(
        m for m in app.user_middleware if m.cls is CORSMiddleware
    )
    allowed_origin = cors_middleware.kwargs["allow_origins"][0]

    # Дозволений Origin -> 200
    ok_cors = await client.options(
        "/api/v1/projects",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "GET",
        },
    )
    assert ok_cors.status_code == 200
    assert ok_cors.headers.get("access-control-allow-origin") == allowed_origin

    # Недозволений Origin -> без заголовка access-control-allow-origin
    bad_cors = await client.options(
        "/api/v1/projects",
        headers={
            "Origin": "https://evil-site.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in bad_cors.headers

    # Security Headers
    health_res = await client.get("/health")
    assert health_res.headers.get("x-content-type-options") == "nosniff"
    assert health_res.headers.get("x-frame-options") == "DENY"