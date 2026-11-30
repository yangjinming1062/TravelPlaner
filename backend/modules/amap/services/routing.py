from backend.modules.planning.enums import RoutePreference, Transport
from backend.modules.planning.locations import Place, PlanningError, RouteMeasure

from ..client import AmapClient, as_text, coords, objects, read_money, read_point

PROVIDER = "高德地图"

# Documented strategy codes for the v5 driving endpoint.
STRATEGIES = {
    RoutePreference.FAST: "38",
    RoutePreference.ECONOMICAL: "36",
    RoutePreference.SCENIC: "35",
    RoutePreference.BALANCED: "32",
}


class RoutingService:
    def __init__(self, client: AmapClient):
        self.client = client

    async def driving(
        self,
        first: Place,
        second: Place,
        preference: RoutePreference,
        transport: Transport,
    ) -> RouteMeasure:
        data = await self.client.get(
            "/v5/direction/driving",
            origin=coords(first.point),
            destination=coords(second.point),
            strategy=STRATEGIES[preference],
            show_fields="cost,polyline",
            cartype={Transport.EV: "1", Transport.HYBRID: "2"}.get(transport, "0"),
        )
        routes = data.get("route")
        paths = objects(routes.get("paths")) if isinstance(routes, dict) else []
        if not paths:
            raise PlanningError("no_route", f"高德地图未找到「{first.name}」到「{second.name}」的驾车路线。")
        try:
            route = paths[0]
            distance, duration = int(route["distance"]), int(route["cost"]["duration"])
            if distance <= 0 or duration <= 0:
                raise ValueError
            toll = read_money(route["cost"].get("tolls"))
        except (KeyError, TypeError, ValueError):
            raise PlanningError("map_unavailable", "高德地图返回了无法解析的驾车路线") from None
        shape = [first.point]
        for step in objects(route.get("steps")):
            for raw in as_text(step.get("polyline")).split(";"):
                try:
                    point = read_point(raw)
                except ValueError:
                    continue
                if point != shape[-1]:
                    shape.append(point)
        if shape[-1] != second.point:
            shape.append(second.point)
        return RouteMeasure(distance, duration, PROVIDER, toll, shape=tuple(shape))

    async def public_transit(self, first: Place, second: Place, transport: Transport) -> RouteMeasure | None:
        if not first.citycode or not second.citycode:
            return None
        data = await self.client.get(
            "/v3/direction/transit/integrated",
            origin=coords(first.point),
            destination=coords(second.point),
            city=first.citycode,
            cityd=second.citycode,
            strategy="0",
            nightflag="1",
        )
        route = data.get("route")
        transits = objects(route.get("transits")) if isinstance(route, dict) else []
        choices = []
        for item in transits:
            segments = objects(item.get("segments"))
            railway = any(
                isinstance(segment.get("railway"), dict) and segment["railway"].get("name") for segment in segments
            )
            buslines = [
                line
                for segment in segments
                if isinstance(segment.get("bus"), dict)
                for line in objects(segment["bus"].get("buslines"))
            ]
            coach = any("长途" in as_text(line.get("type")) for line in buslines)
            if (transport == Transport.TRAIN and railway) or (
                transport == Transport.COACH and coach and not railway
            ):
                try:
                    meters, seconds = int(item["distance"]), int(item["duration"])
                except (KeyError, TypeError, ValueError):
                    continue
                if meters > 0 and seconds > 0:
                    choices.append(RouteMeasure(meters, seconds, PROVIDER, read_money(item.get("cost")), True))
        return min(choices, key=lambda item: item.seconds, default=None)

    async def local(self, first: Place, second: Place, mode: str) -> RouteMeasure:
        if first.point == second.point:
            return RouteMeasure(0, 0, PROVIDER)
        path = {"walking": "walking", "bicycling": "bicycling", "electrobike": "electrobike"}[mode]
        data = await self.client.get(
            f"/v5/direction/{path}",
            origin=coords(first.point),
            destination=coords(second.point),
            show_fields="cost",
        )
        route = data.get("route")
        paths = objects(route.get("paths")) if isinstance(route, dict) else []
        for item in paths:
            try:
                distance, seconds = int(item["distance"]), int(item["cost"]["duration"])
            except (KeyError, TypeError, ValueError):
                continue
            if distance >= 0 and seconds >= 0:
                return RouteMeasure(distance, seconds, PROVIDER)
        raise PlanningError("no_route", f"高德地图未找到「{first.name}」到「{second.name}」的市内路线。")

    async def distance_matrix(self, origins: list[Place], destination: Place, route_type: int) -> list[dict]:
        data = await self.client.get(
            "/v3/distance",
            origins="|".join(coords(place.point) for place in origins),
            destination=coords(destination.point),
            type=str(route_type),
        )
        return objects(data.get("results"))
