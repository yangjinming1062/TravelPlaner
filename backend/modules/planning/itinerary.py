from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from math import ceil

from backend.modules.amap.services.routing import PROVIDER as AMAP

from .draft import BudgetDraft, DayDraft, LodgeDraft, TravelDraft, TripDraft, VisitDraft
from .enums import Transport
from .locations import POI, Place, PlanningError, RouteMeasure
from .schemas import (
    Accommodation,
    Activity,
    BudgetBreakdown,
    DayPlan,
    Highlight,
    NodeDetails,
    RouteLeg,
    TripRequest,
    Waypoint,
)
from .search import Reference
from .transport import Quote, fare_from, quote_from

PLAN_INSTRUCTIONS = """你为旅行者编排一份可执行的旅游方案。用输入中指定的当地日期和时间。
所有 start 和 end 使用 YYYY-MM-DDTHH:mm，精确到分钟，省略时区偏移。
输出 days 必须逐日覆盖从出发到返程（含首尾），禁止重复日期。
travel 对每段 leg_id 编排出发和抵达时间，顺序一致，抵达不能早于出发加上 minimum_minutes。
日程之间留出交通和用餐余量。各交通段有自己的日期要求，遵守 leg 中的 start_date 和 end_date。
minimum_minutes 为零时，两端是同一地点，段内 start 和 end 必须相同。
每个 stop 最少安排一次景点游览，且时间处于抵达与离开之间。
完整停留日安排符合偏好的游览，交通日和休息日在备注中说明用途。
沿途 waypoint 只安排该已核验地点，在同一个自然日游玩并服从 max_stay_minutes。
活动和酒店仅使用对应 stop 的查询结果内的 poi_id，随时可以用地图工具补充。
遇到佛寺、景区、场馆的开放时间或定期闭馆约束，按已查证日期安排。可用高德路径工具核对市内换乘时间。
跨日交通或返程日的 lodging 填 null。旅行中有住宿需求的夜晚，从当前停留地的住宿结果中选择酒店。
请落实本次计划的偏好、餐食限制和特殊需求，在无法确认时明确由旅行者核对。
价格使用人民币，按全团计算，计入人数、用车数量、晚数、餐饮及当地交通。
每个费用项是一个列表，列出真正适用于该行程的有据单价。price_quote 是原文中完整的单个价格表达式，
如包含金额和币种的短语或明示免费，quantity 是匹配该单价的份数。后端计算全团预算。
需要付费但资料缺失的分项用 null，有资料支持的免费项目用包含来源的零价项。
硬预算内优先选择可满足的真实行程。预订、实时票务或未来天气未经证实时，在备注中说明待核对。
给出简洁、实际的游览建议，避免推荐资料中没有的具名地点、班次、商家或价格。
"""


@dataclass
class Stop:
    place: Place
    arrival_date: date | None = None
    departure_date: date | None = None
    waypoint: POI | None = None
    sights: dict[str, POI] = field(default_factory=dict)
    hotels: dict[str, POI] = field(default_factory=dict)
    dining: dict[str, POI] = field(default_factory=dict)

    def activities(self) -> dict[str, POI]:
        return self.dining | self.sights

    def options(self, kind: str) -> dict[str, POI]:
        return {"sights": self.sights, "hotels": self.hotels, "dining": self.dining}[kind]

    def get(self, poi_id: str) -> POI | None:
        return self.sights.get(poi_id) or self.hotels.get(poi_id) or self.dining.get(poi_id)


@dataclass(frozen=True)
class Leg:
    origin: Place
    destination: Place
    measure: RouteMeasure
    start_date: date | None
    end_date: date | None

    @property
    def minimum_minutes(self) -> int:
        return ceil(self.measure.seconds / 60)

    def cost(self, group: int) -> float | None:
        if self.measure.price_cny is None:
            return None
        return self.measure.price_cny * (group if self.measure.price_per_person else 1)

    def output(self, travel: "TravelDraft", mode: Transport, group: int) -> RouteLeg:
        hours, mins = divmod(self.minimum_minutes, 60)
        duration = (f"{hours}小时" if hours else "") + (f"{mins}分钟" if mins else "")
        if mode.is_car:
            detail = "过路费用按单车计，出发与抵达时刻为行程建议。"
        else:
            detail = "时长和费用取自查询资料。出发前确认班次、接驳和余票。"
        references = list(self.measure.evidence_ids)
        if self.measure.source == AMAP:
            references.append(f"route-{travel.leg_id}")
        return RouteLeg(
            from_location=self.origin.name,
            from_time=iso_minute(travel.start),
            to_location=self.destination.name,
            to_time=iso_minute(travel.end),
            transport_type=mode,
            description=detail,
            total_distance=self.measure.meters / 1000,
            estimated_time=duration,
            cost=self.cost(group),
            data_source=self.measure.source,
            evidence_ids=references,
        )


def iso_minute(value: datetime) -> str:
    return value.isoformat(sep=" ", timespec="minutes")


def poi_reference(poi: POI) -> Reference:
    price = f" 高德商业信息参考价 ¥{poi.price:g}。" if poi.price is not None else ""
    content = f"{poi.category} {poi.place.address} {poi.hours}{price}".strip()
    return Reference(f"poi-{poi.key}", AMAP, poi.place.name, content, poi.place.map_url, poi.price is not None)


def poi_prompt(poi: POI) -> dict:
    reference = poi_reference(poi)
    return {
        "poi_id": poi.key,
        "name": poi.place.name,
        "location": poi.place.point,
        "address": poi.place.address,
        "category": poi.category,
        "hours": poi.hours,
        "price_reference": reference.prompt() if reference.has_price else None,
    }


@dataclass
class ValidatedPlan:
    summary: dict
    days: list[DayPlan]
    route: list[RouteLeg]
    highlights: list[Highlight]
    nodes: list[NodeDetails]
    waypoints: list[Waypoint]
    tips: list[str]


class Itinerary:
    def __init__(
        self,
        trip: TripRequest,
        stops: list[Stop],
        legs: list[Leg],
        references: list[Reference],
        max_stay_minutes: int | None = None,
    ):
        self.trip = trip
        self.stops = stops
        self.legs = legs
        self.max_stay_minutes = max_stay_minutes
        self.references = {reference.id: reference for reference in references}
        self.used_refs: set[str] = set()
        self.local_routes: dict[tuple[str, str], RouteMeasure] = {}
        self.dates = [trip.departure_date + timedelta(days=index) for index in range(trip.days)]
        for leg_id, leg in enumerate(legs):
            if not leg.measure.seconds or leg.measure.source != AMAP:
                continue
            cost = leg.cost(trip.group_size)
            content = f"查询里程 {leg.measure.meters / 1000:g} 公里，预计 {leg.minimum_minutes} 分钟。"
            if cost is not None:
                content += (
                    f" 查询费用 ¥{cost:g}（{'全团估算' if leg.measure.price_per_person else '单车过路费'}）。"
                )
            ref = Reference(
                f"route-{leg_id}",
                AMAP,
                f"{leg.origin.name}至{leg.destination.name}",
                content,
                leg.destination.map_url,
                cost is not None,
            )
            self.references[ref.id] = ref
        for stop in stops:
            for poi in [*stop.sights.values(), *stop.hotels.values(), *stop.dining.values()]:
                self.register_poi(poi)

    def register_poi(self, poi: POI) -> None:
        reference = poi_reference(poi)
        self.references[reference.id] = reference

    def prompt(self) -> dict:
        snapshot = self.trip.model_dump(mode="json", exclude_none=True)
        return {
            "trip": snapshot,
            "dates": [day.isoformat() for day in self.dates],
            "stops": [
                {
                    "stop_id": index,
                    "name": stop.place.name,
                    "waypoint": bool(stop.waypoint),
                    "sights": [poi_prompt(poi) for poi in stop.sights.values()],
                    "hotels": [poi_prompt(poi) for poi in stop.hotels.values()],
                    "dining": [poi_prompt(poi) for poi in stop.dining.values()],
                }
                for index, stop in enumerate(self.stops)
            ],
            "legs": [
                {
                    "leg_id": index,
                    "from": leg.origin.name,
                    "to": leg.destination.name,
                    "minimum_minutes": leg.minimum_minutes,
                    "distance_km": leg.measure.meters / 1000,
                    "start_date": leg.start_date.isoformat() if leg.start_date else None,
                    "end_date": leg.end_date.isoformat() if leg.end_date else None,
                    "known_cost_cny": leg.cost(self.trip.group_size),
                    "source": leg.measure.source,
                }
                for index, leg in enumerate(self.legs)
            ],
            "max_stay_minutes": self.max_stay_minutes,
            "references": [
                reference.prompt() for reference in self.references.values() if not reference.id.startswith("poi-")
            ],
        }

    def validate_travel(self, draft: TripDraft) -> None:
        if [item.leg_id for item in draft.travel] != list(range(len(self.legs))):
            raise PlanningError("invalid_schedule", "交通段须按顺序完整给出。")
        last = datetime.combine(self.trip.departure_date, time.min)
        for leg, item in zip(self.legs, draft.travel, strict=True):
            if (
                item.start < last
                or item.end.date() > self.trip.return_date
                or item.end - item.start < timedelta(minutes=leg.minimum_minutes)
                or (not leg.measure.seconds and item.end != item.start)
                or (leg.start_date and item.start.date() != leg.start_date)
                or (leg.end_date and item.end.date() != leg.end_date)
            ):
                raise PlanningError(
                    "invalid_schedule",
                    f"「{leg.origin.name}」至「{leg.destination.name}」的交通时段与日期或实际耗时不符。",
                )
            last = item.end

    def format_visit(self, visit: VisitDraft, poi: POI) -> Activity:
        return Activity(
            time=f"{visit.start:%H:%M}–{visit.end:%H:%M}",
            name=poi.place.name,
            description=visit.description,
            location=poi.place.address or poi.place.city or poi.place.name,
            source_url=poi.place.map_url,
        )

    def validate_visits(self, draft: TripDraft) -> list[list[VisitDraft]]:
        if [day.date for day in draft.days] != self.dates:
            raise PlanningError("invalid_schedule", "每日行程须按日期覆盖完整行程。")
        visits_at_stops: list[list[VisitDraft]] = [[] for _ in self.stops]
        for day in draft.days:
            last: VisitDraft | None = None
            for visit in day.visits:
                if not 0 <= visit.stop_id < len(self.stops):
                    raise PlanningError("invalid_schedule", "活动引用了无效的停留地。")
                stop = self.stops[visit.stop_id]
                if visit.poi_id not in stop.activities():
                    raise PlanningError("invalid_schedule", "活动地点没有对应的高德 POI 查询结果。")
                arrival, departure = draft.travel[visit.stop_id].end, draft.travel[visit.stop_id + 1].start
                if (
                    not arrival <= visit.start < visit.end <= departure
                    or day.date != visit.start.date()
                    or day.date != visit.end.date()
                ):
                    raise PlanningError("invalid_schedule", f"「{stop.place.name}」的游览安排须在当地停留时段内。")
                if last:
                    local = self.local_routes.get((last.poi_id, visit.poi_id))
                    gap = (visit.start - last.end).total_seconds()
                    if gap < 0 or (local and gap < local.seconds) or (gap == 0 and last.poi_id != visit.poi_id):
                        raise PlanningError("invalid_schedule", "活动重叠或可用时间不足以完成已查询的市内移动。")
                last = visit
                visits_at_stops[visit.stop_id].append(visit)
        for index, (stop, visits) in enumerate(zip(self.stops, visits_at_stops, strict=True)):
            if not any(visit.poi_id in stop.sights for visit in visits):
                raise PlanningError("invalid_schedule", f"「{stop.place.name}」需要安排至少一项已核验的景点活动。")
            if stop.waypoint:
                arrival, departure = draft.travel[index].end, draft.travel[index + 1].start
                if (
                    arrival.date() != departure.date()
                    or self.max_stay_minutes is None
                    or departure - arrival > timedelta(minutes=self.max_stay_minutes)
                ):
                    raise PlanningError("invalid_schedule", f"「{stop.place.name}」的停留超过了单点时长限制。")
        return visits_at_stops

    def lodging(self, day: DayDraft, travels: list["TravelDraft"]) -> Accommodation:
        night = datetime.combine(day.date, time.max)
        incoming = travels[:-1]
        outgoing = travels[1:]
        can_stay = {
            index
            for index, (reach, leave) in enumerate(zip(incoming, outgoing, strict=True))
            if reach.end <= night < leave.start
        }
        if day.lodging:
            lodging: LodgeDraft = day.lodging
            if lodging.stop_id not in can_stay or day.date == self.trip.return_date:
                raise PlanningError("invalid_schedule", "住宿地点须匹配当天过夜时所在的停留地。")
            poi = self.stops[lodging.stop_id].hotels.get(lodging.poi_id)
            if not poi:
                raise PlanningError("invalid_schedule", "住宿没有对应的高德 POI 查询结果。")
            self.used_refs.add(poi_reference(poi).id)
            return Accommodation(
                name=poi.place.name,
                type="住宿查询结果",
                price_range=f"高德参考 ¥{poi.price:g}" if poi.price is not None else "价格待确认",
                description=lodging.description,
                source_url=poi.place.map_url,
            )
        if day.date == self.trip.return_date:
            name, category = "返程日", "返程"
        elif not can_stay:
            name, category = "跨日交通或行程衔接", "过夜安排"
        else:
            name, category = "待确认住宿", "住宿查询"
        return Accommodation(name=name, type=category, price_range="—", description=day.notes)

    def budget(self, amounts: BudgetDraft, draft: TripDraft) -> tuple[BudgetBreakdown, int | None, list[str]]:
        totals = {}
        for key in BudgetDraft.model_fields:
            lines = getattr(amounts, key)
            if not lines:
                totals[key] = None
                continue
            total = Decimal(0)
            for line in lines:
                reference = self.references.get(line.evidence_id)
                quote = quote_from(self.references, Quote(evidence_id=line.evidence_id, text=line.price_quote))
                price = fare_from(quote)
                if price is None and quote and ("免费" in quote or "免票" in quote):
                    price = 0
                if reference is None or not reference.has_price or price is None:
                    raise PlanningError("invalid_budget", "预算的每个单价须来自明确的价格资料。")
                total += Decimal(str(price)) * Decimal(str(line.quantity))
                self.used_refs.add(line.evidence_id)
            totals[key] = ceil(total)
        moving_legs = [leg for leg in self.legs if leg.measure.seconds]
        known_transport = sum(leg.cost(self.trip.group_size) or 0 for leg in moving_legs)
        if totals["transport"] is not None and totals["transport"] < ceil(known_transport):
            raise PlanningError("invalid_budget", "交通预算低于已查询的车票或过路费。")
        if not moving_legs:
            totals["transport"] = totals["transport"] or 0
        elif (
            totals["transport"] is None
            and not self.trip.transport_mode.is_car
            and all(leg.measure.price_cny is not None for leg in moving_legs)
        ):
            totals["transport"] = ceil(known_transport)
        if len(draft.days) == 1:
            totals["accommodation"] = 0
        missing = any(amount is None for amount in totals.values())
        known_total = sum(value or 0 for value in totals.values())
        minimum = known_total + (ceil(known_transport) if totals["transport"] is None else 0)
        cap = self.trip.budget_max
        if cap is not None:
            if minimum > cap:
                raise PlanningError("over_budget", f"已有费用资料合计至少 ¥{minimum}，超过预算上限 ¥{cap}。")
            if missing:
                raise PlanningError("budget_unverified", "部分支出缺少价格依据，当前无法验证预算上限。")
        if missing:
            notes = ["部分费用只有参考资料，待补齐报价后可计算全团预算。"]
        else:
            notes = ["全团费用由公开参考单价和计划用量估算，预订时请核对实际价格。"]
        return BudgetBreakdown(**totals), None if missing else known_total, notes

    def validate(self, draft: TripDraft, task_id: int) -> ValidatedPlan:
        self.used_refs = set(draft.evidence_ids)
        if self.used_refs - self.references.keys():
            raise PlanningError("invalid_schedule", "行程引用了不存在的资料编号。")
        self.validate_travel(draft)
        by_stop = self.validate_visits(draft)
        breakdown, total, notes = self.budget(draft.budget, draft)
        outputs: list[tuple[TravelDraft, RouteLeg]] = []
        for leg, time_slot in zip(self.legs, draft.travel, strict=True):
            if leg.measure.seconds:
                output = leg.output(time_slot, self.trip.transport_mode, self.trip.group_size)
                outputs.append((time_slot, output))
                self.used_refs.update(output.evidence_ids)

        daily = []
        for day in draft.days:
            activities = []
            for visit in day.visits:
                poi = self.stops[visit.stop_id].activities()[visit.poi_id]
                self.used_refs.add(poi_reference(poi).id)
                activities.append(self.format_visit(visit, poi))
            daily.append(
                DayPlan(
                    date=day.date,
                    activities=activities,
                    notes=day.notes,
                    accommodation=self.lodging(day, draft.travel),
                    route_plan=[
                        leg for travel, leg in outputs if travel.start.date() <= day.date <= travel.end.date()
                    ],
                )
            )
        nodes, highlights, waypoints = [], [], []
        for index, stop in enumerate(self.stops):
            visits = by_stop[index]
            if stop.waypoint:
                visit_minutes = sum(ceil((visit.end - visit.start).total_seconds() / 60) for visit in visits)
                lon, lat = stop.place.point
                waypoints.append(
                    Waypoint(
                        name=stop.place.name,
                        description=visits[0].description,
                        estimated_visit_time=f"{visit_minutes}分钟",
                        visit_minutes=visit_minutes,
                        latitude=lat,
                        longitude=lon,
                        source_url=stop.place.map_url,
                    )
                )
            elif stop.arrival_date and stop.departure_date:
                days = [
                    day.model_copy(
                        update={
                            "activities": [
                                self.format_visit(visit, stop.activities()[visit.poi_id])
                                for visit in visits
                                if visit.start.date() == day.date
                            ],
                            "route_plan": [],
                        }
                    )
                    for day in daily
                    if stop.arrival_date <= day.date <= stop.departure_date
                ]
                nodes.append(NodeDetails(location=stop.place.name, daily_plan=days))

            seen = set()
            for visit in visits:
                poi = stop.sights.get(visit.poi_id)
                if poi and poi.key not in seen:
                    seen.add(poi.key)
                    highlights.append(
                        Highlight(
                            name=poi.place.name,
                            description=visit.description,
                            best_visit_time=iso_minute(visit.start),
                            source_url=poi.place.map_url,
                        )
                    )

        evidence = [self.references[key].public() for key in sorted(self.used_refs) if key in self.references]
        sources = {reference["provider"] for reference in evidence}
        summary = {
            "id": task_id,
            "plan_title": self.trip.title,
            "plan_description": draft.description,
            "total_days": self.trip.days,
            "estimated_budget": total,
            "budget_breakdown": breakdown,
            "planning_notes": notes,
            "data_sources": sorted(sources),
            "evidence": evidence,
        }
        return ValidatedPlan(summary, daily, [leg for _, leg in outputs], highlights, nodes, waypoints, draft.tips)
