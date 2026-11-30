import re
import unicodedata
from decimal import Decimal
from math import ceil

from backend.modules.amap import AMapSDK
from backend.modules.llm import LanguageModel

from .enums import RoutePreference, Transport
from .locations import Place, PlanningError, RouteMeasure, meters_between
from .schemas import Schema
from .search import Reference, Search

NUMBER = r"(?<![\d.,])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
HOURS = re.compile(NUMBER + r"\s*(?:个?小时|钟头|h(?=\b|\d)|hours?\b)", re.IGNORECASE)
MINUTES = re.compile(NUMBER + r"\s*(?:分钟|分(?!钟)|min(?:ute)?s?\b|m\b)", re.IGNORECASE)
DISTANCE = re.compile(NUMBER + r"\s*(公里|千米|km\b|米|m\b)", re.IGNORECASE)
FARE = re.compile(r"(?:[¥￥]|CNY|RMB)\s*" + NUMBER + "|" + NUMBER + r"\s*(?:元|人民币)", re.IGNORECASE)


class Quote(Schema):
    evidence_id: str
    text: str


class TransportFacts(Schema):
    duration: Quote | None = None
    distance: Quote | None = None
    fare: Quote | None = None
    departure_airport: Quote | None = None
    arrival_airport: Quote | None = None


def standardized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def quote_from(reference: dict[str, Reference], quote: Quote | None) -> str:
    if not quote or quote.evidence_id not in reference:
        return ""
    record = reference[quote.evidence_id]
    text = standardized(quote.text)
    if not text:
        return ""
    pattern = re.escape(text)
    if text[0].isdigit():
        pattern = r"(?<![\d.,])" + pattern
    if text[-1].isdigit():
        pattern += r"(?![\d.,])"
    return text if re.search(pattern, standardized(f"{record.title} {record.excerpt}")) else ""


def seconds_from(text: str) -> int:
    hours = HOURS.search(text)
    # Search the remaining text to disambiguate the first number of a compound duration.
    minutes = MINUTES.search(text, hours.end() if hours else 0)
    if not hours and not minutes:
        return 0
    elapsed = (quantity(hours[1]) * 3600 if hours else 0) + (quantity(minutes[1]) * 60 if minutes else 0)
    return ceil(elapsed)


def meters_from(text: str) -> int:
    match = DISTANCE.search(text)
    return ceil(quantity(match[1]) * (1000 if match[2].lower() in {"公里", "千米", "km"} else 1)) if match else 0


def fare_from(text: str) -> float | None:
    match = FARE.search(text)
    return float(quantity(match[1] or match[2])) if match else None


def quantity(number: str) -> Decimal:
    return Decimal(number.replace(",", ""))


class Routing:
    def __init__(
        self,
        amap: AMapSDK,
        search: Search,
        model: LanguageModel,
        transport: Transport,
        preference: RoutePreference,
    ):
        self.amap = amap
        self.search = search
        self.model = model
        self.transport = transport
        self.preference = preference
        self.routes: dict[tuple[Place, Place], RouteMeasure] = {}
        self.references: dict[str, Reference] = {}
        self.search_number = 0

    async def measure(self, origin: Place, destination: Place) -> RouteMeasure:
        if origin.point == destination.point:
            return RouteMeasure(0, 0, "同一地点", 0)
        key = (origin, destination)
        if key not in self.routes:
            if self.transport.is_car:
                route = await self.amap.routing.driving(origin, destination, self.preference, self.transport)
            else:
                route = None
                if self.transport in {Transport.TRAIN, Transport.COACH}:
                    route = await self.amap.routing.public_transit(origin, destination, self.transport)
                if route is None:
                    route = await self.route_from_search(origin, destination)
            self.routes[key] = route
        return self.routes[key]

    async def route_from_search(self, origin: Place, destination: Place) -> RouteMeasure:
        self.search_number += 1
        references = await self.search.search(
            f"{origin.name} 到 {destination.name} {self.transport.value} 直达 站点 里程 公里 耗时 票价",
            f"transport-{self.search_number}",
        )
        if not references:
            raise self.missing_route(origin, destination)
        facts = await self.model.generate(
            "只提取起点到终点、对应交通方式的同一条线路资料，包含明确的全程时长、里程和单人票价。"
            "每个字段给出参考编号和包含所需值的一段逐字原文。资料未明确给出的字段返回 null。"
            "飞行里程缺失时可给出原文中明确提到的出发和到达机场全名，按起终点方向区分。"
            "排除直线距离冒充铁路或公路里程、相反方向及其他交通方式的结果。",
            {
                "from": origin.name,
                "to": destination.name,
                "transport_mode": self.transport.value,
                "references": [reference.prompt() for reference in references],
            },
            TransportFacts,
        )
        records = {reference.id: reference for reference in references}
        duration = seconds_from(quote_from(records, facts.duration))
        distance = meters_from(quote_from(records, facts.distance))
        basis = "公开交通资料"
        sources = [facts.duration, facts.distance if distance else None]
        if self.transport == Transport.PLANE and duration and not distance:
            from_airport = quote_from(records, facts.departure_airport)
            to_airport = quote_from(records, facts.arrival_airport)
            if from_airport and to_airport:
                start = await self.amap.geocoding.resolve(from_airport)
                end = await self.amap.geocoding.resolve(to_airport)
                if (
                    start.citycode != end.citycode
                    and start.citycode == origin.citycode
                    and end.citycode == destination.citycode
                ):
                    distance = ceil(meters_between(start.point, end.point))
                    basis = "公开航线资料与机场大圆距离"
                    sources.extend([facts.departure_airport, facts.arrival_airport])
        if duration <= 0 or distance <= 0:
            raise self.missing_route(origin, destination)
        fare = fare_from(quote_from(records, facts.fare))
        if fare is not None:
            sources.append(facts.fare)
        ids = tuple(dict.fromkeys(fact.evidence_id for fact in sources if fact))
        self.references.update({key: records[key] for key in ids})
        return RouteMeasure(distance, duration, basis, fare, True, evidence_ids=ids)

    def missing_route(self, origin: Place, destination: Place) -> PlanningError:
        return PlanningError(
            "no_route",
            f"缺少「{origin.name}」到「{destination.name}」的{self.transport.value}里程或耗时资料。"
            "可调整交通方式、起终点或节点。",
        )
