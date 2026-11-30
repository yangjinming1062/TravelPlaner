from backend.modules.planning.locations import POI, Coordinate, Place

from ..client import AmapClient, as_text, coords, objects, read_money, read_point

ATTRACTION_TYPES = "110000|140100"
LODGING_TYPES = "100000"
DINING_TYPES = "050000"


class SearchService:
    def __init__(self, client: AmapClient):
        self.client = client
        self.poi_limit = client.settings.map_poi_limit

    @staticmethod
    def read_poi(item: dict) -> POI | None:
        key, name = as_text(item.get("id")), as_text(item.get("name"))
        if not key or not name:
            return None
        try:
            location = Place(
                name=name,
                point=read_point(item["location"]),
                adcode=as_text(item.get("adcode")),
                citycode=as_text(item.get("citycode")),
                province=as_text(item.get("pname")),
                city=as_text(item.get("cityname")),
                district=as_text(item.get("adname")),
                address=as_text(item.get("address")),
            )
        except (AttributeError, KeyError, ValueError):
            return None
        business = item.get("business")
        if not isinstance(business, dict):
            business = {}
        hours = as_text(business.get("opentime_week")) or as_text(business.get("opentime_today"))
        return POI(key, location, as_text(item.get("type")), hours, read_money(business.get("cost")))

    async def text_search(self, region: str, types: str, keywords: str = "") -> list[POI]:
        params = {"region": region, "city_limit": "true", "types": types}
        if keywords:
            params["keywords"] = keywords[:80]
        data = await self.client.get(
            "/v5/place/text", **params, show_fields="business", page_size=str(self.poi_limit)
        )
        return [poi for row in objects(data.get("pois")) if (poi := self.read_poi(row)) is not None]

    async def nearby(self, point: Coordinate, radius: int) -> list[POI]:
        data = await self.client.get(
            "/v5/place/around",
            location=coords(point),
            radius=str(radius),
            types=ATTRACTION_TYPES,
            page_size=str(self.poi_limit),
            show_fields="business",
        )
        return [poi for row in objects(data.get("pois")) if (poi := self.read_poi(row)) is not None]

    async def poi_detail(self, poi_id: str) -> POI | None:
        data = await self.client.get("/v5/place/detail", id=poi_id, show_fields="business")
        return next(
            (poi for row in objects(data.get("pois")) if (poi := self.read_poi(row)) and poi.key == poi_id),
            None,
        )

    async def polygon_search(self, polygon: str, types: str = ATTRACTION_TYPES) -> list[POI]:
        data = await self.client.get(
            "/v5/place/polygon",
            polygon=polygon,
            types=types,
            show_fields="business",
            page_size=str(self.poi_limit),
        )
        return [poi for row in objects(data.get("pois")) if (poi := self.read_poi(row)) is not None]
