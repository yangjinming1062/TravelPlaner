from typing import Literal

from pydantic import Field

from backend.common.schema import Name, Schema
from backend.modules.amap import AMapSDK
from backend.modules.amap.services.search import (
    ATTRACTION_TYPES,
    DINING_TYPES,
    LODGING_TYPES,
)
from backend.modules.llm import Tool

from .itinerary import Itinerary, Stop, poi_prompt
from .locations import PlanningError
from .search import Search

POI_TYPES = {"sights": ATTRACTION_TYPES, "hotels": LODGING_TYPES, "dining": DINING_TYPES}


class AddressArgs(Schema):
    address: Name


class StopArgs(Schema):
    stop_id: int = Field(ge=0)


class SearchArgs(StopArgs):
    kind: Literal["sights", "hotels", "dining"]
    keywords: Name


class DetailArgs(StopArgs):
    poi_id: Name


class LocalArgs(Schema):
    from_stop: int = Field(ge=0)
    from_poi: Name
    to_stop: int = Field(ge=0)
    to_poi: Name
    mode: Literal["walking", "bicycling", "electrobike", "driving"]


class WebArgs(StopArgs):
    topic: Name


class ItineraryTools:
    def __init__(self, amap: AMapSDK, search: Search, itinerary: Itinerary):
        self.amap = amap
        self.search = search
        self.itinerary = itinerary
        self.search_number = 0

    def declarations(self) -> dict[str, Tool]:
        return {
            "amap_geocode": Tool("核验地址，返回高德坐标和行政区。", AddressArgs, self.geocode),
            "amap_search_places": Tool(
                "在指定停留地查询景点、酒店或餐饮。返回可直接使用的 poi_id。", SearchArgs, self.places
            ),
            "amap_place_detail": Tool("读取已检索地点的营业时间、地址与商业信息。", DetailArgs, self.detail),
            "amap_measure_route": Tool(
                "查询两个已知地点的步行、骑行、电单车或驾车时间和距离。", LocalArgs, self.local
            ),
            "amap_weather": Tool("查询停留地在行程日期内已有的高德天气预报。", StopArgs, self.weather),
            "serper_search": Tool(
                "查询指定停留地的门票、公开价格、开放时间或其他行程信息，并返回资料编号。", WebArgs, self.web
            ),
        }

    def stop(self, index: int) -> Stop:
        if index >= len(self.itinerary.stops):
            raise PlanningError("unknown_stop", "停留地点编号不存在。")
        return self.itinerary.stops[index]

    async def geocode(self, args: AddressArgs) -> dict:
        place = await self.amap.geocoding.resolve(args.address)
        return {
            "name": place.name,
            "point": place.point,
            "address": place.address,
            "province": place.province,
            "city": place.city,
            "district": place.district,
        }

    async def places(self, args: SearchArgs) -> list:
        stop = self.stop(args.stop_id)
        if stop.waypoint:
            return [poi_prompt(stop.waypoint)] if args.kind == "sights" else []
        places = await self.amap.search.text_search(stop.place.region, POI_TYPES[args.kind], args.keywords)
        for poi in places:
            stop.options(args.kind)[poi.key] = poi
            self.itinerary.register_poi(poi)
        return [poi_prompt(poi) for poi in places]

    async def detail(self, args: DetailArgs) -> dict:
        stop = self.stop(args.stop_id)
        if stop.get(args.poi_id) is None:
            raise PlanningError("unknown_poi", "请先查询该停留地的地点。")
        poi = await self.amap.search.poi_detail(args.poi_id)
        if poi is None:
            raise PlanningError("unknown_poi", "高德地图未返回该地点的详情。")
        for category in (stop.sights, stop.hotels, stop.dining):
            if args.poi_id in category:
                category[args.poi_id] = poi
        self.itinerary.register_poi(poi)
        return poi_prompt(poi)

    async def local(self, args: LocalArgs) -> dict:
        origin = self.stop(args.from_stop).get(args.from_poi)
        destination = self.stop(args.to_stop).get(args.to_poi)
        if not origin or not destination:
            raise PlanningError("unknown_poi", "请提供两个已查询的 POI 编号。")
        if args.mode == "driving" and origin.place.point != destination.place.point:
            from .enums import RoutePreference, Transport

            route = await self.amap.routing.driving(
                origin.place, destination.place, RoutePreference.BALANCED, Transport.CAR
            )
        else:
            mode = args.mode if args.mode != "driving" else "walking"
            route = await self.amap.routing.local(origin.place, destination.place, mode)
        self.itinerary.local_routes[origin.key, destination.key] = route
        return {"distance_m": route.meters, "duration_seconds": route.seconds, "data_source": route.source}

    async def weather(self, args: StopArgs) -> list:
        stop = self.stop(args.stop_id)
        if not stop.place.adcode:
            return []
        dates = {day.isoformat() for day in self.itinerary.dates}
        forecast = await self.amap.weather.forecast(stop.place.adcode)
        return [record for record in forecast if record.get("date") in dates]

    async def web(self, args: WebArgs) -> list:
        stop = self.stop(args.stop_id)
        self.search_number += 1
        references = await self.search.search(f"{stop.place.name} {args.topic}", f"tool-{self.search_number}")
        self.itinerary.references.update({reference.id: reference for reference in references})
        return [reference.prompt() for reference in references]
