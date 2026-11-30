import asyncio
import logging
from hashlib import md5
from math import isfinite

import httpx

from backend.config import Settings
from backend.modules.planning.locations import (
    Coordinate,
    PlanningError,
    coordinate_type,
)

log = logging.getLogger(__name__)
# The provider identifies per-second quota errors with these status codes.
TEMPORARY_CODES = {"10004", "10015", "10019", "10020", "10021", "10022"}


def coords(point: Coordinate) -> str:
    return f"{point[0]:.6f},{point[1]:.6f}"


def read_point(raw: str) -> Coordinate:
    return coordinate_type.validate_python(raw.split(","))


def as_text(raw: object) -> str:
    return raw.strip() if isinstance(raw, str) else ""


def read_money(raw: object) -> float | None:
    try:
        value = float(raw)
    except (ValueError, TypeError):
        return None
    return value if isfinite(value) and value >= 0 else None


def objects(value: object) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


class AmapClient:
    def __init__(self, client: httpx.AsyncClient, settings: Settings):
        if not settings.amap_key:
            raise ValueError("请配置 amap_key")
        self.http = client
        self.settings = settings
        self.key = settings.amap_key.get_secret_value()
        self.base_url = str(settings.amap_base_url).rstrip("/")
        self.request_lock = asyncio.Lock()
        self.next_request = 0.0

    async def request(self, path: str, params: dict[str, str]) -> httpx.Response:
        params = {**params, "key": self.key}
        if self.settings.amap_security_key:
            payload = "&".join(f"{key}={value}" for key, value in sorted(params.items()))
            payload += self.settings.amap_security_key.get_secret_value()
            params["sig"] = md5(payload.encode(), usedforsecurity=False).hexdigest()
        async with self.request_lock:
            now = asyncio.get_running_loop().time
            await asyncio.sleep(max(0, self.next_request - now()))
            self.next_request = now() + 1 / self.settings.amap_max_requests_per_second
        return await self.http.get(self.base_url + path, params=params, timeout=self.settings.amap_timeout)

    async def get(self, path: str, **params: str) -> dict:
        for attempt in range(self.settings.amap_retry_count + 1):
            try:
                response = await self.request(path, params)
                response.raise_for_status()
                data = response.json()
                if isinstance(data, dict) and str(data.get("status")) == "1":
                    return data
                code = str(data.get("infocode", "")) if isinstance(data, dict) else ""
                if code not in TEMPORARY_CODES:
                    log.warning("高德地图 %s 返回异常（%s）", path, code)
                    break
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 429 and exc.response.status_code < 500:
                    break
            except httpx.TransportError:
                pass
            except ValueError:
                break
            if attempt != self.settings.amap_retry_count:
                await asyncio.sleep(self.settings.amap_retry_delay * 2**attempt)
        raise PlanningError("map_unavailable", "高德地图查询失败，请检查服务配置或配额。")
