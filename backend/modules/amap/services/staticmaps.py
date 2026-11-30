import httpx

from backend.modules.planning.locations import Coordinate, PlanningError

from ..client import AmapClient, coords


class StaticMapsService:
    def __init__(self, client: AmapClient):
        self.client = client

    async def generate(self, center: Coordinate, *, zoom: int, size: tuple[int, int]) -> bytes:
        if not 1 <= zoom <= 17 or any(not 1 <= dimension <= 1024 for dimension in size):
            raise ValueError("静态地图的尺寸或缩放级别无效")
        try:
            response = await self.client.request(
                "/v3/staticmap",
                {"location": coords(center), "zoom": str(zoom), "size": f"{size[0]}*{size[1]}"},
            )
            response.raise_for_status()
            if response.headers.get("content-type", "").startswith("image/"):
                return response.content
        except httpx.HTTPError:
            pass
        raise PlanningError("map_unavailable", "高德静态地图不可用。")
