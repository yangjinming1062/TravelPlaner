import os
import time
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from backend.common.api import make_engine
from backend.common.model import utc_now
from backend.config import Settings
from backend.main import create_app
from backend.modules.planning.enums import PlanningType, Status
from backend.modules.planning.models import PlanningTask
from backend.modules.planning.worker import PlanningWorker

from .providers import DATE, NODE, SOURCE, TARGET, WAYPOINT, Providers

BASE = "/api/v1"
PLAN = f"{BASE}/planning"
USER = f"{BASE}/user"
RETURN_DATE = "2031-05-18"


@pytest.fixture
def configured(tmp_path, monkeypatch):
    database_url = os.environ.get("TRAVELPLANNER_TEST_DB_URI") or f"sqlite:///{tmp_path / 'travel.sqlite3'}"
    monkeypatch.setenv("TRAVELPLANNER_DB_URI", database_url)
    migration = Config("backend/migrations/alembic.ini")
    command.upgrade(migration, "head")
    return Settings(
        db_uri=database_url,
        jwt_secret=uuid4().hex + uuid4().hex,
        amap_key="map-test-key",
        amap_base_url="https://amap.test",
        serper_api_key="search-test-key",
        serper_base_url="https://search.test",
        llm_api_key="model-test-key",
        llm_model="test-model",
        llm_base_url="https://model.test/v1",
        amap_max_requests_per_second=100,
        amap_retry_count=0,
        planning_poll_interval=0.02,
        planning_timeout=12,
    )


def account(client: TestClient, label: str = "traveler") -> dict:
    tag = uuid4().hex
    response = client.post(
        f"{USER}/register",
        json={"username": f"{label}-{tag}", "phone": str(int(tag[:13], 16)), "password": "example-password"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def base_body(**overrides) -> dict:
    return {
        "source": SOURCE,
        "departure_date": f"{DATE}T01:00:00+08:00",
        "return_date": RETURN_DATE,
        "group_size": 2,
        "transport_mode": "自驾（纯电）",
        **overrides,
    }


def created(client, headers, mode, data) -> int:
    response = client.post(f"{PLAN}/{mode}-tasks", json=data, headers=headers)
    assert response.status_code == 201, response.text
    assert type(response.json()) is int
    return response.json()


def terminal(client, headers, mode, task_id) -> dict:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        response = client.get(f"{PLAN}/tasks/{mode}/{task_id}/status", headers=headers)
        assert response.status_code == 200, response.text
        status = response.json()
        if status["status"] in {"completed", "failed"}:
            return status
        time.sleep(0.03)
    raise AssertionError(f"task {mode}/{task_id} did not finish")


def get_result(client, headers, mode, task_id) -> dict:
    response = client.get(f"{PLAN}/{mode}-tasks/{task_id}/result", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_four_modes_use_live_sources_and_persist(configured):
    providers = Providers(use_tools=True)
    with TestClient(create_app(configured, provider_transport=httpx.MockTransport(providers))) as client:
        assert client.get("/health").json() == {"status": "ok", "planning_configured": True}
        assert client.get(f"{PLAN}/stats").status_code == 401
        headers = account(client)
        other = account(client, "other")
        saved = client.put(
            f"{USER}/preferences",
            json={
                "preferred_transport_modes": ["自驾（纯油）"],
                "dietary_restrictions": "花生过敏",
                "budget_max": 2000,
            },
            headers=headers,
        )
        assert saved.status_code == 200, saved.text
        assert client.get(f"{USER}/profile", headers=headers).json()["preferences_configured"] is True
        requests = {
            "single": base_body(target=TARGET, title="四模式验证", dietary_restrictions="清淡"),
            "route": base_body(target=TARGET, max_stopovers=2, max_stopover_duration=1, max_detour_distance=10),
            "multi": base_body(
                nodes_schedule=[
                    {"location": NODE, "arrival_date": DATE, "departure_date": "2031-05-17"},
                    {"location": TARGET, "arrival_date": "2031-05-17", "departure_date": RETURN_DATE},
                ]
            ),
            "smart": base_body(
                max_travel_distance=120, preferred_environment="海滨度假", avoid_regions=["排除省"]
            ),
        }
        outcomes = {}
        ids = {}
        for mode, data in requests.items():
            task_id = ids[mode] = created(client, headers, mode, data)
            status = terminal(client, headers, mode, task_id)
            assert status["status"] == "completed", status
            outcome = outcomes[mode] = get_result(client, headers, mode, task_id)
            assert outcome["id"] == task_id
            assert outcome["total_days"] == 3
            assert [day["date"] for day in outcome["daily_plan"]] == [DATE, "2031-05-17", RETURN_DATE]
            assert outcome["estimated_budget"] == sum(outcome["budget_breakdown"].values()) == 1350
            assert any(record["url"].startswith("https://uri.amap.com/") for record in outcome["evidence"])
            assert all(
                activity["source_url"].startswith("https://uri.amap.com/")
                for day in outcome["daily_plan"]
                for activity in day["activities"]
            )

        assert providers.checked_tools == ["search-place", "weather", "web"]
        assert outcomes["single"]["highlights"][0]["name"].endswith("工具查出的景点")
        assert providers.draft_payloads[0]["trip"]["dietary_restrictions"] == "清淡"
        assert outcomes["route"]["estimated_detour_distance"] == 8
        assert [stop["name"] for stop in outcomes["route"]["waypoints"]] == [WAYPOINT]
        assert outcomes["route"]["waypoints"][0]["visit_minutes"] == 25
        assert outcomes["route"]["route_plan"][0]["to_location"] == WAYPOINT
        assert outcomes["route"]["route_plan"][-1]["to_location"] == SOURCE
        assert any(
            row[0] == "/v5/direction/driving" and row[1]["destination"].startswith("116.600")
            for row in providers.requests
        )
        assert outcomes["multi"]["nodes_details"][1]["location"] == TARGET
        assert outcomes["multi"]["route_plan"][1]["from_time"].startswith("2031-05-17")
        assert outcomes["smart"]["destination"] == TARGET
        assert outcomes["smart"]["travel_distance_km"] == 80

        task_id = ids["route"]
        assert (
            client.patch(
                f"{PLAN}/tasks/route/{task_id}/favorite", json={"is_favorite": True}, headers=headers
            ).status_code
            == 204
        )
        assert get_result(client, headers, "route", task_id)["is_favorite"] is True
        assert client.get(f"{PLAN}/tasks/route/{task_id}/status", headers=other).status_code == 404
        assert client.get(f"{PLAN}/route-tasks/{task_id}/result", headers=other).status_code == 404
        assert (
            client.patch(
                f"{PLAN}/tasks/route/{task_id}/favorite", json={"is_favorite": False}, headers=other
            ).status_code
            == 404
        )
        assert (
            client.delete(f"{PLAN}/route-tasks", params={"taskIds[]": task_id}, headers=other).status_code == 204
        )
        assert client.post(f"{PLAN}/route-tasks/list", json={}, headers=headers).json()["total"] == 1
        listing = client.post(
            f"{PLAN}/tasks/list", json={"query": {"target": TARGET}, "size": 1000}, headers=headers
        )
        assert listing.status_code == 200
        assert listing.json()["total"] == 4
        assert client.get(f"{PLAN}/stats", headers=headers).json() == {
            "total_plans": 4,
            "favorited_plans": 1,
            "mode_distribution": {"single": 1, "route": 1, "multi": 1, "smart": 1},
        }
        assert (
            client.delete(f"{PLAN}/route-tasks", params={"taskIds[]": task_id}, headers=headers).status_code == 204
        )
        assert client.get(f"{PLAN}/route-tasks/{task_id}/result", headers=headers).status_code == 404

    with TestClient(create_app(configured, provider_transport=httpx.MockTransport(providers))) as restart:
        assert get_result(restart, headers, "smart", ids["smart"])["destination"] == TARGET


@pytest.mark.parametrize("kind", ["unknown_poi", "travel", "dates"])
def test_invalid_model_draft_is_repaired(configured, kind):
    providers = Providers(invalid_draft=kind, fixed_draft_after_retry=True)
    with TestClient(create_app(configured, provider_transport=httpx.MockTransport(providers))) as client:
        headers = account(client)
        task_id = created(client, headers, "single", base_body(target=TARGET))
        assert terminal(client, headers, "single", task_id)["status"] == "completed"
        assert len(providers.corrections) == 1


@pytest.mark.parametrize(
    ("fixture_opts", "mode", "params", "error"),
    [
        ({"fail_amap": True}, "single", {"target": TARGET}, "map_unavailable"),
        ({"invalid_draft": "unknown_poi"}, "single", {"target": TARGET}, "invalid_schedule"),
        ({"missing_prices": True}, "single", {"target": TARGET, "budget_max": 1500}, "budget_unverified"),
        ({}, "single", {"target": TARGET, "budget_max": 10}, "over_budget"),
        (
            {"outside_distance": True},
            "smart",
            {"max_travel_distance": 120, "avoid_regions": ["排除省"]},
            "no_destination",
        ),
    ],
)
def test_failures_are_persisted_without_results(configured, fixture_opts, mode, params, error):
    providers = Providers(**fixture_opts)
    with TestClient(create_app(configured, provider_transport=httpx.MockTransport(providers))) as client:
        headers = account(client)
        task_id = created(client, headers, mode, base_body(**params))
        status = terminal(client, headers, mode, task_id)
        assert status["status"] == "failed"
        assert status["error_code"] == error
        assert status["has_result"] is False
        response = client.get(f"{PLAN}/{mode}-tasks/{task_id}/result", headers=headers)
        assert response.status_code == 409 and response.json()["code"] == error


@pytest.mark.parametrize(("mode", "expected"), [("火车", 65), ("客车", 70), ("飞机", 597)])
def test_public_transport_and_flight_use_measured_or_cited_routes(configured, mode, expected):
    providers = Providers(missing_prices=True)
    with TestClient(create_app(configured, provider_transport=httpx.MockTransport(providers))) as client:
        headers = account(client)
        task_id = created(client, headers, "single", base_body(target=TARGET, transport_mode=mode))
        status = terminal(client, headers, "single", task_id)
        assert status["status"] == "completed", status
        outcome = get_result(client, headers, "single", task_id)
        assert outcome["daily_plan"][0]["route_plan"][0]["total_distance"] == expected
        if mode == "飞机":
            assert outcome["daily_plan"][0]["route_plan"][0]["evidence_ids"]
            assert outcome["daily_plan"][0]["route_plan"][0]["cost"] == 840
        assert outcome["estimated_budget"] is None


def test_dates_preferences_and_unconfigured_planning(configured):
    plain = configured.model_copy(
        update={"amap_key": None, "llm_api_key": None, "llm_model": None, "serper_api_key": None}
    )
    with TestClient(create_app(plain)) as client:
        headers = account(client)
        assert client.get("/health").json()["planning_configured"] is False
        assert (
            client.post(f"{PLAN}/single-tasks", json=base_body(target=TARGET), headers=headers).status_code == 503
        )
        assert (
            client.post(
                f"{PLAN}/single-tasks",
                json=base_body(target=TARGET, return_date="2030-02-03"),
                headers=headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"{PLAN}/multi-tasks",
                headers=headers,
                json=base_body(
                    nodes_schedule=[
                        {"location": NODE, "arrival_date": DATE, "departure_date": RETURN_DATE},
                        {"location": TARGET, "arrival_date": DATE, "departure_date": RETURN_DATE},
                    ]
                ),
            ).status_code
            == 422
        )
        profile = client.get(f"{USER}/profile", headers=headers).json()
        assert (
            client.post(
                f"{USER}/login", json={"username": profile["username"], "password": "example-password"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"{USER}/password", json={"old": "example-password", "new": "new-password"}, headers=headers
            ).status_code
            == 200
        )
        assert client.get(f"{USER}/profile", headers=headers).status_code == 401


def test_expired_worker_claim_is_recovered_and_stale_worker_cannot_commit(configured):
    from concurrent.futures import ThreadPoolExecutor

    from backend.modules.planning.locations import PlanningError

    providers = Providers()
    plain = configured.model_copy(update={"amap_key": None})
    with TestClient(create_app(plain)) as client:
        headers = account(client)
        user_id = client.get(f"{USER}/info", headers=headers).json()["id"]
    engine = make_engine(configured.db_uri)
    sessions = sessionmaker(engine, expire_on_commit=False)
    try:
        with sessions.begin() as db:
            input_data = base_body(target=TARGET)
            from backend.modules.planning.schemas import SingleRequest

            trip = SingleRequest.model_validate(input_data)
            task = PlanningTask(
                user_id=user_id,
                planning_type=PlanningType.SINGLE,
                title="恢复测试",
                source=trip.source,
                target=trip.target,
                departure_date=trip.departure_date,
                return_date=trip.return_date,
                group_size=trip.group_size,
                transport_mode=trip.transport_mode,
                request_data=trip.model_dump(mode="json"),
            )
            db.add(task)
            db.flush()
            task_id = task.id
        worker = PlanningWorker(sessions, None, timeout=1, interval=0.1)
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(lambda _: worker.claim(), range(2)))
        claimed = [claim for claim in claims if claim is not None]
        assert len(claimed) == 1 and claimed[0].task_id == task_id
        with sessions.begin() as db:
            db.execute(update(PlanningTask).where(PlanningTask.id == task_id).values(lease_until=utc_now()))
        with TestClient(create_app(configured, provider_transport=httpx.MockTransport(providers))) as client:
            assert terminal(client, headers, "single", task_id)["status"] == "completed"
        worker.finish(claimed[0], None, PlanningError("test_error", "stale"))
        with sessions() as db:
            stored = db.scalar(select(PlanningTask).where(PlanningTask.id == task_id))
            assert stored.status == Status.COMPLETED and stored.result is not None
    finally:
        engine.dispose()


def test_email_password_reset_uses_single_use_code(configured, monkeypatch):
    from backend.modules.user import reset

    sent = []
    monkeypatch.setattr(reset, "send_code", lambda _, email, code: sent.append((email, code)))
    settings = configured.model_copy(
        update={"amap_key": None, "smtp_host": "smtp.test", "smtp_sender": "account@smtp.test"}
    )
    with TestClient(create_app(settings)) as client:
        suffix = uuid4().hex
        email = f"{suffix}@example.test"
        request = {
            "username": suffix,
            "phone": str(int(suffix[:13], 16)),
            "password": "example-password",
            "email": email,
        }
        registered = client.post(f"{USER}/register", json=request)
        assert registered.status_code == 200
        original_headers = {"Authorization": f"Bearer {registered.json()['token']}"}
        for _ in range(2):
            response = client.get(f"{USER}/captcha", params={"username": email})
            assert response.status_code == 200
        assert len(sent) == 1 and sent[0][0] == email
        reset_body = {"username": email, "password": "replacement-password", "captcha": sent[0][1]}
        reset_response = client.post(f"{USER}/reset-password", json=reset_body)
        assert reset_response.status_code == 200
        assert client.post(f"{USER}/reset-password", json=reset_body).status_code == 400
        assert client.get(f"{USER}/info", headers=original_headers).status_code == 401


def test_price_reference_cannot_truncate_a_larger_amount():
    from backend.modules.planning.search import Reference
    from backend.modules.planning.transport import Quote, fare_from, quote_from

    reference = Reference("price", "test", "参考价", "估算 1,200 元，短票 ￥1050", "https://prices.test/", True)
    data = {reference.id: reference}
    assert not quote_from(data, Quote(evidence_id="price", text="200 元"))
    assert not quote_from(data, Quote(evidence_id="price", text="￥105"))
    assert fare_from(quote_from(data, Quote(evidence_id="price", text="1,200 元"))) == 1200
