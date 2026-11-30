import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from itertools import pairwise

from backend.config import Settings
from backend.modules.amap import AMapSDK
from backend.modules.amap.services.search import (
    ATTRACTION_TYPES,
    DINING_TYPES,
    LODGING_TYPES,
)
from backend.modules.llm import LanguageModel

from .draft import DestinationIdeas, TripDraft, WaypointIdeas
from .enums import PlanningType, RoutePreference, Transport
from .itinerary import (
    PLAN_INSTRUCTIONS,
    Itinerary,
    Leg,
    Stop,
    ValidatedPlan,
    poi_prompt,
)
from .locations import (
    POI,
    Place,
    PlanningError,
    RouteMeasure,
    meters_between,
    name_key,
    route_sample,
)
from .schemas import (
    MultiRequest,
    MultiResult,
    PlanResult,
    RouteRequest,
    RouteResult,
    SingleRequest,
    SingleResult,
    SmartRequest,
    SmartResult,
    TripRequest,
)
from .search import Reference, Search
from .tools import ItineraryTools
from .transport import Routing

REPAIRABLE = {"invalid_model_output", "invalid_schedule", "invalid_budget", "budget_unverified", "over_budget"}


@dataclass(frozen=True)
class Mode:
    request: type[TripRequest]
    run: Callable[["PlanningRun", TripRequest], Awaitable[PlanResult]]


class Planner:
    def __init__(self, amap: AMapSDK, search: Search, model: LanguageModel, settings: Settings):
        self.amap = amap
        self.search = search
        self.model = model
        self.settings = settings

    async def plan(self, task_id: int, mode: PlanningType, payload: dict) -> PlanResult:
        definition = MODES[mode]
        trip = definition.request.model_validate(payload)
        run = PlanningRun(task_id, self, trip)
        return await definition.run(run, trip)


class PlanningRun:
    def __init__(self, task_id: int, planner: Planner, trip: TripRequest):
        self.task_id = task_id
        self.trip = trip
        self.amap = planner.amap
        self.search = planner.search
        self.model = planner.model
        self.settings = planner.settings
        preference = trip.route_preference if isinstance(trip, RouteRequest) else RoutePreference.BALANCED
        self.routing = Routing(self.amap, self.search, self.model, trip.transport_mode, preference)
        self.places: dict[str, Place] = {}

    async def place(self, name: str) -> Place:
        key = name_key(name)
        if key not in self.places:
            self.places[key] = await self.amap.geocoding.resolve(name)
        return self.places[key]

    async def build_legs(self, source: Place, stops: list[Stop]) -> list[Leg]:
        locations = [source, *(stop.place for stop in stops), source]
        pairs = list(pairwise(locations))
        routes = await asyncio.gather(
            *(self.routing.measure(start, end) for start, end in pairs), return_exceptions=True
        )
        legs = []
        for index, ((start, end), route) in enumerate(zip(pairs, routes, strict=True)):
            if isinstance(route, BaseException):
                raise route
            departure = self.trip.departure_date if index == 0 else stops[index - 1].departure_date
            arrival = self.trip.return_date if index == len(stops) else stops[index].arrival_date
            if (
                departure
                and arrival
                and route.seconds >= (arrival - departure + timedelta(days=1)).total_seconds()
            ):
                raise PlanningError(
                    "invalid_schedule", f"「{start.name}」到「{end.name}」的交通耗时超过可用日期。"
                )
            legs.append(Leg(start, end, route, departure, arrival))
        return legs

    async def fill_stop(self, stop: Stop) -> list[Reference]:
        if stop.waypoint:
            stop.sights[stop.waypoint.key] = stop.waypoint
            return []
        city = stop.place
        keywords = " ".join(self.trip.activity_preferences or []) or " ".join(
            self.trip.attraction_categories or []
        )
        sightings = self.amap.search.text_search(city.region, ATTRACTION_TYPES, keywords)
        food = self.amap.search.text_search(city.region, DINING_TYPES)
        web = self.search.search(
            f"{city.name} {self.trip.departure_date:%Y年%m月} 旅游 景点 开放时间 门票 住宿 餐饮 价格",
            f"destination-{city.region}-{city.point[0]:g}-{city.point[1]:g}",
        )
        searches = [sightings, food, web]
        need_hotel = self.trip.days > 1 and (not stop.arrival_date or stop.arrival_date < stop.departure_date)
        if need_hotel:
            searches.append(self.amap.search.text_search(city.region, LODGING_TYPES))
        results = await asyncio.gather(*searches, return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException):
                raise result
        sights, dining, references, *hotel_results = results
        if not sights and keywords:
            sights = await self.amap.search.text_search(city.region, ATTRACTION_TYPES)
        if not sights:
            raise PlanningError("no_attractions", f"高德地图没有返回「{city.name}」的可用景点。")
        stop.sights.update({item.key: item for item in sights})
        stop.dining.update({item.key: item for item in dining})
        if hotel_results:
            stop.hotels.update({item.key: item for item in hotel_results[0]})
        return references

    async def propose(
        self,
        mode: PlanningType,
        stops: list[Stop],
        legs: list[Leg],
        notes: list[Reference],
        *,
        max_stay_minutes: int | None = None,
        recommendation_ids: list[str] | None = None,
    ) -> ValidatedPlan:
        # The cap is checked against the entire party's known costs before any model scheduling.
        cap = self.trip.budget_max
        if cap is not None and sum(leg.cost(self.trip.group_size) or 0 for leg in legs) > cap:
            raise PlanningError("over_budget", "已查询的跨城交通费用超过预算上限。")
        if sum(leg.minimum_minutes for leg in legs) >= self.trip.days * 24 * 60:
            raise PlanningError("invalid_schedule", "跨城交通已超过行程可用时间。")
        itinerary = Itinerary(
            self.trip,
            stops,
            legs,
            [*self.routing.references.values(), *notes],
            max_stay_minutes,
        )
        toolbox = ItineraryTools(self.amap, self.search, itinerary)
        last_error = None
        for _ in range(self.settings.llm_validation_attempts):
            payload = {"planning_mode": mode.value, **itinerary.prompt()}
            if last_error:
                payload["correction"] = str(last_error)
            try:
                draft = await self.model.generate(PLAN_INSTRUCTIONS, payload, TripDraft, toolbox.declarations())
                if recommendation_ids:
                    draft.evidence_ids.extend(recommendation_ids)
                return itinerary.validate(draft, self.task_id)
            except PlanningError as exc:
                if exc.code not in REPAIRABLE:
                    raise
                last_error = exc
        raise last_error

    async def single(self, trip: SingleRequest) -> SingleResult:
        source = await self.place(trip.source)
        stop = Stop(await self.place(trip.target))
        legs = await self.build_legs(source, [stop])
        refs = await self.fill_stop(stop)
        plan = await self.propose(PlanningType.SINGLE, [stop], legs, refs)
        return SingleResult(**plan.summary, daily_plan=plan.days, highlights=plan.highlights, tips=plan.tips)

    async def select_waypoints(
        self,
        trip: RouteRequest,
        source: Place,
        target: Place,
        direct: RouteMeasure,
    ) -> list[POI]:
        if not trip.max_stopovers or not trip.max_stopover_duration or trip.transport_mode == Transport.PLANE:
            return []
        shape = direct.shape or (source.point, target.point)
        points = route_sample(shape, self.settings.route_search_samples)
        matches = await asyncio.gather(
            *(self.amap.search.nearby(point, self.settings.route_search_radius_m) for point in points),
            return_exceptions=True,
        )
        max_meters = direct.meters + trip.max_detour_distance * 1000
        sampled: dict[str, tuple[float, float, POI]] = {}
        for index, group in enumerate(matches):
            if isinstance(group, BaseException):
                raise group
            for poi in group:
                to_poi = meters_between(source.point, poi.place.point)
                from_poi = meters_between(poi.place.point, target.point)
                if to_poi + from_poi <= max_meters and to_poi > 0 and from_poi > 0:
                    position = index + to_poi / (to_poi + from_poi)
                    separation = meters_between(points[index], poi.place.point)
                    if poi.key not in sampled or separation < sampled[poi.key][0]:
                        sampled[poi.key] = separation, position, poi
        options = {key: (order, poi) for key, (_, order, poi) in sampled.items()}
        if not options:
            return []
        chosen = await self.model.generate(
            "按路线偏好和偏好停留类型选择适合的真实途经景点。只返回给出的 poi_id。"
            "优先使用靠近路线、停留时间可行的地点。max_stopovers 是上限。"
            "保持沿路线前进的顺序。不能满足偏好或线路条件时可返回空列表。",
            {
                "source": source.name,
                "target": target.name,
                "route_preference": trip.route_preference,
                "preferred_stop_types": trip.preferred_stop_types,
                "max_stopovers": trip.max_stopovers,
                "max_stopover_minutes": trip.max_stopover_duration * 60,
                "options": [{**poi_prompt(poi), "route_order": order} for order, poi in options.values()],
            },
            WaypointIdeas,
        )
        if any(key not in options for key in chosen.poi_ids):
            raise PlanningError("invalid_model_output", "模型推荐了缺少地图资料的途经点。")
        accepted: list[tuple[float, POI]] = []
        outbound = [direct]
        for key in dict.fromkeys(chosen.poi_ids):
            if len(accepted) == trip.max_stopovers:
                break
            candidate = options[key]
            ordered = sorted([*accepted, candidate], key=lambda item: item[0])
            index = ordered.index(candidate)
            poi = candidate[1]
            first = source if index == 0 else accepted[index - 1][1].place
            second = target if index == len(accepted) else accepted[index][1].place
            found = await asyncio.gather(
                self.routing.measure(first, poi.place),
                self.routing.measure(poi.place, second),
                return_exceptions=True,
            )
            for item in found:
                if isinstance(item, BaseException) and (
                    not isinstance(item, PlanningError) or item.code != "no_route"
                ):
                    raise item
            if any(isinstance(item, PlanningError) for item in found):
                continue
            proposed = [*outbound[:index], *found, *outbound[index + 1 :]]
            if sum(route.meters for route in proposed) <= max_meters:
                accepted, outbound = ordered, proposed
        return [poi for _, poi in accepted]

    async def route(self, trip: RouteRequest) -> RouteResult:
        source = await self.place(trip.source)
        target = Stop(await self.place(trip.target))
        direct = await self.routing.measure(source, target.place)
        if not direct.meters:
            raise PlanningError("same_location", "起点和终点解析为同一地点，请调整沿途游玩的起终点。")
        waypoints = await self.select_waypoints(trip, source, target.place, direct)
        refs = await self.fill_stop(target)
        for picked in (waypoints, []) if waypoints else ([],):
            stops = [*(Stop(poi.place, waypoint=poi, sights={poi.key: poi}) for poi in picked), target]
            try:
                legs = await self.build_legs(source, stops)
                plan = await self.propose(
                    PlanningType.ROUTE,
                    stops,
                    legs,
                    refs,
                    max_stay_minutes=trip.max_stopover_duration * 60,
                )
            except PlanningError as exc:
                if picked and exc.code in REPAIRABLE:
                    continue
                raise
            detour = max(0, sum(leg.measure.meters for leg in legs[:-1]) - direct.meters)
            if len(picked) < len(waypoints):
                plan.summary["planning_notes"].append("已按可用日期和费用调整途经点。")
            return RouteResult(
                **plan.summary,
                daily_plan=plan.days,
                route_plan=plan.route,
                waypoints=plan.waypoints,
                estimated_detour_distance=detour / 1000,
            )
        raise RuntimeError("route produced no plan")

    async def multi(self, trip: MultiRequest) -> MultiResult:
        source = await self.place(trip.source)
        stops = [
            Stop(await self.place(node.location), node.arrival_date, node.departure_date)
            for node in trip.nodes_schedule
        ]
        legs = await self.build_legs(source, stops)
        found = await asyncio.gather(*(self.fill_stop(stop) for stop in stops), return_exceptions=True)
        refs = []
        for result in found:
            if isinstance(result, BaseException):
                raise result
            refs.extend(result)
        plan = await self.propose(PlanningType.MULTI, stops, legs, refs)
        return MultiResult(
            **plan.summary,
            nodes_details=plan.nodes,
            daily_plan=plan.days,
            route_plan=plan.route,
            highlights=plan.highlights,
        )

    async def smart(self, trip: SmartRequest) -> SmartResult:
        source = await self.place(trip.source)
        environment = trip.preferred_environment
        questions = [
            f"{source.name} 出发 {trip.max_travel_distance}公里内 {environment} 旅游目的地 {trip.departure_date:%m月} 推荐",
            f"{source.name} {trip.transport_mode} 周边 {environment} 景点 {trip.days}日游 交通",
        ]
        found = await asyncio.gather(
            *(self.search.search(q, f"smart-{index}") for index, q in enumerate(questions)), return_exceptions=True
        )
        refs = {}
        for result in found:
            if isinstance(result, BaseException):
                raise result
            refs.update({reference.id: reference for reference in result})
        if not refs:
            raise PlanningError("no_destination", "网页检索未找到与出行范围和偏好相符的目的地资料。")
        ideas = await self.model.generate(
            "从实际搜索资料中选出匹配环境、时间、交通和预算偏好的目的地，并按匹配程度排序。"
            "核对每个避免条件。候选可能属于回避地区、存在回避情形或缺少相关依据时，跳过该候选。"
            "每个候选的地点名称须出现在所引用的参考资料中。提供有依据的推荐理由。"
            "候选数量上限见 limit。允许返回空列表。",
            {
                "source": source.name,
                "limit": self.settings.smart_candidate_limit,
                "trip": trip.model_dump(mode="json", exclude_none=True),
                "references": [item.prompt() for item in refs.values()],
            },
            DestinationIdeas,
        )
        exclusions = {name_key(name) for name in trip.avoid_regions}
        tried = {source.point}
        max_meters = trip.max_travel_distance * 1000
        for candidate in ideas.candidates[: self.settings.smart_candidate_limit]:
            if set(candidate.evidence_ids) - refs.keys():
                continue
            linked = [refs[key] for key in dict.fromkeys(candidate.evidence_ids)]
            if not any(name_key(candidate.name) in name_key(f"{item.title} {item.excerpt}") for item in linked):
                continue
            try:
                destination = await self.place(candidate.name)
                if destination.point in tried:
                    continue
                tried.add(destination.point)
                if exclusions & {
                    name_key(value)
                    for value in (
                        destination.name,
                        destination.province,
                        destination.city,
                        destination.district,
                    )
                    if value
                }:
                    continue
                if meters_between(source.point, destination.point) > max_meters:
                    continue
                outward = await self.routing.measure(source, destination)
                if outward.meters > max_meters:
                    continue
                stop = Stop(destination)
                legs = await self.build_legs(source, [stop])
                evidence = [*linked, *(await self.fill_stop(stop))]
                plan = await self.propose(
                    PlanningType.SMART,
                    [stop],
                    legs,
                    evidence,
                    recommendation_ids=[item.id for item in linked],
                )
            except PlanningError as exc:
                if exc.code in {
                    "unknown_location",
                    "no_route",
                    "no_attractions",
                    "over_budget",
                    "invalid_schedule",
                    "budget_unverified",
                }:
                    continue
                raise
            return SmartResult(
                **plan.summary,
                destination=destination.name,
                travel_distance_km=outward.meters / 1000,
                recommendation_reasons=candidate.reasons
                + [f"核验后的单程距离为 {outward.meters / 1000:g} 公里。"],
                destination_highlights=plan.highlights,
                daily_plan=plan.days,
            )
        raise PlanningError(
            "no_destination", "已检索的候选中没有能验证满足环境、避开地区、距离、日期和预算条件的行程。"
        )


MODES = {
    PlanningType.SINGLE: Mode(SingleRequest, PlanningRun.single),
    PlanningType.ROUTE: Mode(RouteRequest, PlanningRun.route),
    PlanningType.MULTI: Mode(MultiRequest, PlanningRun.multi),
    PlanningType.SMART: Mode(SmartRequest, PlanningRun.smart),
}
