from dataclasses import dataclass
from itertools import pairwise
from math import asin, cos, radians, sin, sqrt
from typing import Annotated
from urllib.parse import urlencode

from pydantic import Field, TypeAdapter

Longitude = Annotated[float, Field(ge=-180, le=180)]
Latitude = Annotated[float, Field(ge=-90, le=90)]
type Coordinate = tuple[Longitude, Latitude]
coordinate_type = TypeAdapter(Coordinate)


class PlanningError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Place:
    name: str
    point: Coordinate
    adcode: str
    citycode: str
    province: str
    city: str
    district: str = ""
    address: str = ""

    @property
    def region(self) -> str:
        return self.adcode or self.city or self.district or self.name

    @property
    def map_url(self) -> str:
        query = urlencode(
            {"position": f"{self.point[0]},{self.point[1]}", "name": self.name, "coordinate": "gaode"}
        )
        return f"https://uri.amap.com/marker?{query}"


@dataclass(frozen=True)
class POI:
    key: str
    place: Place
    category: str
    hours: str = ""
    price: float | None = None


@dataclass(frozen=True)
class RouteMeasure:
    meters: int
    seconds: int
    source: str
    price_cny: float | None = None
    price_per_person: bool = False
    shape: tuple[Coordinate, ...] = ()
    evidence_ids: tuple[str, ...] = ()


def name_key(value: str) -> str:
    key = "".join(value.casefold().split())
    for suffix in ("特别行政区", "自治区", "自治州", "地区", "省", "市", "区", "县"):
        if key.endswith(suffix) and len(key) > len(suffix):
            return key.removesuffix(suffix)
    return key


def meters_between(first: Coordinate, second: Coordinate) -> float:
    x1, y1 = map(radians, first)
    x2, y2 = map(radians, second)
    arc = sin((y2 - y1) / 2) ** 2 + cos(y1) * cos(y2) * sin((x2 - x1) / 2) ** 2
    return 12_742_000 * asin(sqrt(min(1.0, arc)))


def route_sample(shape: tuple[Coordinate, ...], count: int) -> list[Coordinate]:
    if len(shape) < 2 or count < 1:
        return []
    segments = [(a, b, meters_between(a, b)) for a, b in pairwise(shape)]
    length = sum(item[2] for item in segments)
    targets = iter(length * index / (count + 1) for index in range(1, count + 1))
    target = next(targets, None)
    points = []
    covered = 0.0
    for a, b, segment_length in segments:
        if segment_length <= 0:
            continue
        while target is not None and target <= covered + segment_length:
            part = (target - covered) / segment_length
            points.append((a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part))
            target = next(targets, None)
        covered += segment_length
    return points
