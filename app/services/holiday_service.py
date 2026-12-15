import time
from typing import Any

import httpx
from fastapi import HTTPException

from app.core.config import settings

# Простий in-memory кеш: { "UA:2026": (expire_ts, data) }
_holidays_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}


class HolidayService:
    async def get_public_holidays(
        self, year: int, country_code: str = "UA"
    ) -> dict[str, Any]:
        cache_key = f"{country_code.upper()}:{year}"
        now = time.monotonic()

        # 1. Перевірка актуального кешу
        if cache_key in _holidays_cache:
            expires_at, cached_data = _holidays_cache[cache_key]
            if now < expires_at:
                return {"source": "cache", "items": cached_data}

        # 2. HTTP-запит із суворим тайм-аутом
        url = f"{settings.EXTERNAL_API_URL}/PublicHolidays/{year}/{country_code}"
        timeout = httpx.Timeout(settings.HTTP_TIMEOUT, connect=1.5)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(url)
                response.raise_for_status()
                data = response.json()

        except (httpx.TimeoutException, httpx.RequestError) as exc:
            # Graceful degradation: якщо є застарілий кеш — віддаємо його
            if cache_key in _holidays_cache:
                return {
                    "source": "stale_cache",
                    "items": _holidays_cache[cache_key][1],
                }
            raise HTTPException(
                status_code=503,
                detail=(
                    f"Сервіс виробничого календаря тимчасово недоступний: {type(exc).__name__}"
                ),
            ) from exc

        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=502,
                detail=(
                    f"Помилка зовнішнього API: статус {exc.response.status_code}"
                ),
            ) from exc

        # 3. Збереження у кеш
        _holidays_cache[cache_key] = (now + settings.CACHE_TTL, data)
        return {"source": "external_api", "items": data}