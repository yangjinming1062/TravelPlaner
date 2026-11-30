from backend.modules.planning.locations import (
    Coordinate,
    Place,
    PlanningError,
    name_key,
)

from ..client import AmapClient, as_text, coords, objects, read_point
from .search import SearchService


class GeocodingService:
    def __init__(self, client: AmapClient, search: SearchService):
        self.client = client
        self.search = search

    async def resolve(self, query: str) -> Place:
        data = await self.client.get("/v3/geocode/geo", address=query)
        for item in objects(data.get("geocodes")):
            try:
                province = as_text(item.get("province"))
                city = as_text(item.get("city")) or province
                district = as_text(item.get("district"))
                formatted = as_text(item.get("formatted_address"))
                level = as_text(item.get("level"))
                region_named = name_key(query) in {name_key(city), name_key(district), name_key(province)}
                if level in {"国家", "省"} and not region_named:
                    continue
                if name_key(query) not in name_key(formatted) and not region_named:
                    continue
                return Place(
                    name=query,
                    point=read_point(item["location"]),
                    adcode=as_text(item.get("adcode")),
                    citycode=as_text(item.get("citycode")),
                    province=province,
                    city=city,
                    district=district,
                    address=formatted,
                )
            except (AttributeError, KeyError, ValueError):
                continue
        if len(query) <= 80:
            response = await self.client.get(
                "/v5/place/text", keywords=query, page_size=str(self.client.settings.map_poi_limit)
            )
            for item in objects(response.get("pois")):
                poi = self.search.read_poi(item)
                if poi and (
                    name_key(poi.place.name) == name_key(query)
                    or name_key(poi.place.name) in name_key(query)
                    and name_key(poi.place.city) in name_key(query)
                ):
                    return poi.place
        raise PlanningError("unknown_location", f"高德地图无法定位「{query}」，请填写城市、区县或完整地址。")

    async def reverse_geocode(self, point: Coordinate) -> dict:
        data = await self.client.get("/v3/geocode/regeo", location=coords(point))
        result = data.get("regeocode")
        return result if isinstance(result, dict) else {}
