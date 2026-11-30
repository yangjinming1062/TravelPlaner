import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from backend.config import Settings

from .locations import PlanningError

PROVIDER = "Serper 网页检索"
MONEY_MENTION = re.compile(r"(?:[¥￥]|CNY|RMB)\s*\d|\d\s*(?:元|人民币)|免费|免票", re.IGNORECASE)


@dataclass(frozen=True)
class Reference:
    id: str
    provider: str
    title: str
    excerpt: str
    url: str
    has_price: bool = False

    def prompt(self) -> dict:
        return {"id": self.id, "title": self.title, "excerpt": self.excerpt}

    def public(self) -> dict:
        return {"id": self.id, "provider": self.provider, "title": self.title, "url": self.url}


class Search:
    def __init__(self, client: httpx.AsyncClient, settings: Settings):
        self.client = client
        self.url = str(settings.serper_base_url).rstrip("/") + "/search"
        self.token = settings.serper_api_key.get_secret_value()
        self.timeout = settings.serper_timeout
        self.limit = settings.search_result_limit

    async def search(self, query: str, prefix: str) -> list[Reference]:
        try:
            response = await self.client.post(
                self.url,
                headers={"X-API-KEY": self.token},
                timeout=self.timeout,
                json={"q": query, "num": self.limit, "hl": "zh-cn"},
            )
            response.raise_for_status()
            organic = response.json().get("organic") or []
            if not isinstance(organic, list):
                raise TypeError
        except (httpx.HTTPError, AttributeError, TypeError, ValueError):
            raise PlanningError("search_unavailable", "网页检索服务不可用，请检查配置或稍后重试。") from None
        references = []
        for row in organic:
            if not isinstance(row, dict):
                continue
            title, excerpt, url = row.get("title"), row.get("snippet"), row.get("link")
            if not all(isinstance(value, str) and value for value in (title, excerpt, url)):
                continue
            try:
                parts = urlparse(url)
                if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username:
                    continue
            except ValueError:
                continue
            references.append(
                Reference(
                    id=f"{prefix}-{len(references)}",
                    provider=PROVIDER,
                    title=title[:240],
                    excerpt=excerpt[:800],
                    url=url,
                    has_price=bool(MONEY_MENTION.search(f"{title} {excerpt}")),
                )
            )
            if len(references) == self.limit:
                break
        return references
