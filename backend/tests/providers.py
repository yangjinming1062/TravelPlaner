"""Isolated provider responses used to exercise the real outbound HTTP contracts."""

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

import httpx

SOURCE, TARGET, NODE, EXCLUDED = "甲湾市", "乙港市", "丙岸市", "丁岬市"
POINTS = {SOURCE: (116.1, 39.9), TARGET: (116.9, 39.9), NODE: (116.55, 39.9), EXCLUDED: (116.7, 39.9)}
WAYPOINT, DETOUR = "顺路测试点", "超绕行测试点"
STOPS = {WAYPOINT: (116.4, 39.9), DETOUR: (116.6, 39.9)}
BY_POINT = {point: name for name, point in (POINTS | STOPS).items()}
DATE = "2031-05-16"


@dataclass
class Providers:
    fail_amap: bool = False
    outside_distance: bool = False
    invalid_draft: str = ""
    fixed_draft_after_retry: bool = False
    use_tools: bool = False
    missing_prices: bool = False
    requests: list[tuple[str, dict]] = field(default_factory=list)
    corrections: list[str] = field(default_factory=list)
    checked_tools: list[str] = field(default_factory=list)
    draft_payloads: list[dict] = field(default_factory=list)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "amap.test":
            assert request.url.params["key"] == "map-test-key"
            return self.map(request.url.path, dict(request.url.params))
        body = json.loads(request.content)
        if request.url.host == "search.test":
            assert request.headers["X-API-KEY"] == "search-test-key"
            return self.web(request.url.path, body)
        assert request.url.host == "model.test"
        assert request.headers["Authorization"] == "Bearer model-test-key"
        return self.model(request.url.path, body)

    @staticmethod
    def map_info(name: str, point: tuple[float, float], province: str = "测试省") -> dict:
        names = list(POINTS | STOPS)
        code = names.index(name) + 1
        return {
            "city": name,
            "citycode": f"0{code:02d}",
            "province": province,
            "adcode": str(code),
            "location": f"{point[0]},{point[1]}",
            "formatted_address": f"{province}{name}",
        }

    @staticmethod
    def poi(name: str, key: str, point: tuple[float, float], *, city: str = TARGET, price: str = "30") -> dict:
        return {
            "id": key,
            "name": name,
            "location": f"{point[0]},{point[1]}",
            "address": f"{city}景区路",
            "cityname": city,
            "type": "风景名胜;公园广场",
            "business": {"cost": price, "opentime_week": "08:00-19:00"},
        }

    def map(self, path: str, params: dict) -> httpx.Response:
        self.requests.append((path, params))
        data = {"status": "1"}
        if self.fail_amap:
            return httpx.Response(200, json={"status": "0", "infocode": "10001"})
        if path == "/v3/geocode/geo":
            name = params["address"]
            if name in POINTS:
                province = "排除省" if name == EXCLUDED else "测试省"
                data["geocodes"] = [self.map_info(name, POINTS[name], province)]
            else:
                data["geocodes"] = []
        elif path == "/v5/place/text":
            city = next(
                (name for name in POINTS if params.get("region") == self.map_info(name, POINTS[name])["adcode"]),
                None,
            )
            if city:
                stem = "酒店" if params["types"] == "100000" else "餐厅" if params["types"] == "050000" else "景点"
                key = f"{city}-{stem}"
                if params.get("keywords") == "专用景点":
                    key, stem = f"{city}-tool-sight", "工具查出的景点"
                data["pois"] = [self.poi(city + stem, key, POINTS[city], city=city)]
            else:
                data["pois"] = []
        elif path == "/v5/place/around":
            data["pois"] = [self.poi(name, name, point, city=NODE) for name, point in STOPS.items()]
        elif path == "/v5/place/detail":
            city = TARGET
            data["pois"] = [self.poi(city + "地点详情", params["id"], POINTS[city])]
        elif path == "/v3/weather/weatherInfo":
            data["forecasts"] = [
                {"casts": [{"date": DATE, "dayweather": "晴"}, {"date": "2031-05-20", "dayweather": "多云"}]}
            ]
        elif path == "/v5/direction/driving":
            first = tuple(map(float, params["origin"].split(",")))
            second = tuple(map(float, params["destination"].split(",")))
            names = {BY_POINT[first], BY_POINT[second]}
            if self.outside_distance and names == {SOURCE, TARGET}:
                meters = 195_000
            elif DETOUR in names:
                meters = 85_000
            elif names == {SOURCE, TARGET}:
                meters = 80_000
            elif names == {SOURCE, WAYPOINT}:
                meters = 30_000
            elif names == {WAYPOINT, TARGET}:
                meters = 58_000
            else:
                meters = 50_000
            data["route"] = {
                "paths": [
                    {
                        "distance": str(meters),
                        "cost": {"duration": "2400", "tolls": "10"},
                        "steps": [{"polyline": f"{params['origin']};{params['destination']}"}],
                    }
                ]
            }
        elif path == "/v3/direction/transit/integrated":
            data["route"] = {
                "transits": [
                    {
                        "distance": "65000",
                        "duration": "3000",
                        "cost": "55",
                        "segments": [{"railway": {"name": "测试列车"}}],
                    },
                    {
                        "distance": "70000",
                        "duration": "4200",
                        "cost": "40",
                        "segments": [{"bus": {"buslines": [{"type": "长途汽车"}]}}],
                    },
                ]
            }
        elif path == "/v5/direction/walking":
            data["route"] = {"paths": [{"distance": "850", "cost": {"duration": "720"}}]}
        else:
            raise AssertionError((path, params))
        return httpx.Response(200, json=data)

    def web(self, path: str, payload: dict) -> httpx.Response:
        assert path == "/search"
        self.requests.append((path, payload))
        query = payload["q"]
        if "飞机" in query and "到" in query:
            snippet = "机场间直飞距离 597 公里，飞行用时 1 小时 15 分钟，参考单人票价 420 元。"
        elif "旅游目的地" in query or "日游 交通" in query:
            snippet = f"{TARGET}与{EXCLUDED}都有开阔海滨步道。"
        elif self.missing_prices:
            snippet = "可查到海滨步道和场馆开放信息。"
        else:
            snippet = "参考价为团体全程车费 900 元，住宿每晚 200 元，餐饮市内交通 150 元，景点票 100 元。"
        return httpx.Response(
            200,
            json={
                "organic": [
                    {
                        "title": f"{TARGET} {EXCLUDED} · 查询资料",
                        "link": "https://evidence.test/details",
                        "snippet": snippet,
                    },
                ]
            },
        )

    def model(self, path: str, body: dict) -> httpx.Response:
        assert path == "/v1/chat/completions"
        assert body["response_format"] == {"type": "json_object"}
        messages = body["messages"]
        payload = json.loads(messages[1]["content"])
        self.requests.append((path, payload))
        if "options" in payload:
            return self.reply({"poi_ids": [DETOUR, WAYPOINT, WAYPOINT]})
        if "limit" in payload:
            ids = [payload["references"][0]["id"]]
            return self.reply(
                {
                    "candidates": [
                        {"name": name, "reasons": ["检索资料记载当地有海滨步道"], "evidence_ids": ids}
                        for name in (EXCLUDED, TARGET)
                    ]
                }
            )
        if "planning_mode" not in payload:
            ref = payload["references"][0]["id"]
            return self.reply(
                {
                    "distance": {"evidence_id": ref, "text": "597 公里"},
                    "duration": {"evidence_id": ref, "text": "1 小时 15 分钟"},
                    "fare": {"evidence_id": ref, "text": "420 元"},
                }
            )
        self.draft_payloads.append(payload)
        if payload.get("correction"):
            self.corrections.append(payload["correction"])
        if self.use_tools and payload["planning_mode"] == "single" and len(messages) == 2:
            assert {
                "amap_search_places",
                "amap_weather",
                "amap_place_detail",
                "amap_measure_route",
                "serper_search",
            } <= {declaration["function"]["name"] for declaration in body["tools"]}
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "search-place",
                                        "type": "function",
                                        "function": {
                                            "name": "amap_search_places",
                                            "arguments": json.dumps(
                                                {"stop_id": 0, "kind": "sights", "keywords": "专用景点"}
                                            ),
                                        },
                                    },
                                    {
                                        "id": "weather",
                                        "type": "function",
                                        "function": {
                                            "name": "amap_weather",
                                            "arguments": json.dumps({"stop_id": 0}),
                                        },
                                    },
                                    {
                                        "id": "web",
                                        "type": "function",
                                        "function": {
                                            "name": "serper_search",
                                            "arguments": json.dumps({"stop_id": 0, "topic": "票价"}),
                                        },
                                    },
                                ],
                            }
                        }
                    ]
                },
            )
        tool_outputs = {
            message["tool_call_id"]: json.loads(message["content"])
            for message in messages
            if message["role"] == "tool"
        }
        selected = None
        if tool_outputs:
            self.checked_tools.extend(tool_outputs)
            assert tool_outputs["weather"] == [{"date": DATE, "dayweather": "晴"}]
            selected = tool_outputs["search-place"][0]["poi_id"]
        draft = self.make_draft(payload, selected)
        if self.invalid_draft and (not self.fixed_draft_after_retry or not payload.get("correction")):
            if self.invalid_draft == "unknown_poi":
                next(day for day in draft["days"] if day["visits"])["visits"][0]["poi_id"] = "nonexistent"
            elif self.invalid_draft == "travel":
                draft["travel"][0]["end"] = draft["travel"][0]["start"]
            elif self.invalid_draft == "dates":
                draft["days"].pop()
        return self.reply(draft)

    def make_draft(self, payload: dict, selected: str | None) -> dict:
        dates = list(map(date.fromisoformat, payload["dates"]))
        itinerary = {
            day: {"date": day.isoformat(), "visits": [], "notes": "查阅来源后按预约时段游览"} for day in dates
        }
        travel = []
        last = None
        for leg in payload["legs"]:
            i = leg["leg_id"]
            start_day = (
                date.fromisoformat(leg["start_date"]) if leg["start_date"] else (last.date() if last else dates[0])
            )
            end_day = date.fromisoformat(leg["end_date"]) if leg["end_date"] else start_day
            if i == len(payload["legs"]) - 1:
                start_day = date.fromisoformat(leg["start_date"]) if leg["start_date"] else dates[-1]
                start = datetime.combine(start_day, time(17))
            elif last and last.date() == start_day and not leg["start_date"]:
                start = last + timedelta(minutes=45)
            else:
                start = datetime.combine(start_day, time(8 if i == 0 else 12))
            end = start + timedelta(minutes=leg["minimum_minutes"])
            if end_day > start.date():
                end = datetime.combine(end_day, time(9))
            if not leg["minimum_minutes"] and end != start:
                end = start
            travel.append(
                {
                    "leg_id": i,
                    "start": start.isoformat(timespec="minutes"),
                    "end": end.isoformat(timespec="minutes"),
                }
            )
            last = end

        for i, stop in enumerate(payload["stops"]):
            reach = datetime.fromisoformat(travel[i]["end"])
            depart = datetime.fromisoformat(travel[i + 1]["start"])
            visit = reach + timedelta(minutes=5)
            poi_id = selected if i == 0 and selected else stop["sights"][0]["poi_id"]
            itinerary[visit.date()]["visits"].append(
                {
                    "stop_id": i,
                    "poi_id": poi_id,
                    "start": visit.isoformat(timespec="minutes"),
                    "end": (visit + timedelta(minutes=25)).isoformat(timespec="minutes"),
                    "description": "按地图资料游览",
                }
            )
            for day in dates[:-1]:
                if stop["hotels"] and reach.date() <= day < depart.date():
                    itinerary[day]["lodging"] = {
                        "stop_id": i,
                        "poi_id": stop["hotels"][0]["poi_id"],
                        "description": "在停留地住宿",
                    }
        ref = next((ref["id"] for ref in payload["references"] if "团体全程车费" in ref["excerpt"]), None)
        quotes = {
            "transport": "900 元",
            "accommodation": "200 元",
            "meals_and_local_transport": "150 元",
            "activities": "100 元",
        }
        budget = {
            key: [{"evidence_id": ref, "price_quote": value, "quantity": 1}] if ref else None
            for key, value in quotes.items()
        }
        return {
            "description": "来自实时地图与网页查询的测试行程",
            "days": list(itinerary.values()),
            "travel": travel,
            "budget": budget,
            "tips": ["按地图地点出行"],
        }

    @staticmethod
    def reply(content: dict) -> httpx.Response:
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]}
        )
