from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Body, Path, Query, Request
from pydantic import ValidationError
from sqlalchemy import delete, func, select, update

from backend.common.api import Database, api_error
from backend.common.model import in_utc
from backend.common.schema import PlanningPreferences
from backend.modules.planning.enums import PlanningType, Status, Transport
from backend.modules.planning.models import PlanningTask
from backend.modules.planning.schemas import (
    FavoriteRequest,
    MultiRequest,
    MultiResult,
    PlanningStats,
    RouteRequest,
    RouteResult,
    SingleRequest,
    SingleResult,
    SmartRequest,
    SmartResult,
    TaskItem,
    TaskList,
    TaskListRequest,
    TaskStatus,
    TripRequest,
)
from backend.modules.user.auth import CurrentUser

router = APIRouter(prefix="/planning", tags=["旅行规划"])
TaskID = Annotated[int, Path(gt=0, le=2_147_483_647)]
ListBody = Annotated[TaskListRequest | None, Body()]


def submit(kind: PlanningType, data: TripRequest, request: Request, user: CurrentUser, db: Database) -> int:
    if not request.app.state.settings.planning_configured:
        raise api_error(503, "planning_not_configured", "请先配置高德地图、Serper 和规划模型。")
    raw = data.model_dump(exclude_unset=True)
    preferences = {
        key: value for key, value in user.preferences.items() if key in PlanningPreferences.model_fields
    }
    raw = preferences | raw
    if not raw.get("transport_mode"):
        raw["transport_mode"] = next(
            (value for value in raw.get("preferred_transport_modes") or [] if value in Transport),
            None,
        )
    if raw["transport_mode"] is None:
        raise api_error(422, "missing_transport", "请填写主要交通方式，或在旅行偏好内设置支持的交通方式。")

    target = getattr(data, "target", "") or (
        data.nodes_schedule[-1].location if isinstance(data, MultiRequest) else ""
    )
    if not data.title:
        name = f"{data.source}至{target}" if target else f"从{data.source}出发的智能推荐"
        raw["title"] = name[:128]
    raw["group_size"] = data.group_size or 1
    try:
        trip = type(data).model_validate(raw)
    except ValidationError:
        raise api_error(422, "invalid_preferences", "本次设置与账户旅行偏好合并后的预算范围无效。") from None
    task = PlanningTask(
        user_id=user.id,
        planning_type=kind,
        title=trip.title,
        source=trip.source,
        departure_date=trip.departure_date,
        return_date=trip.return_date,
        target=target,
        group_size=trip.group_size,
        transport_mode=trip.transport_mode,
        request_data=trip.model_dump(mode="json"),
    )
    db.add(task)
    db.commit()
    return task.id


def lookup(task_type: PlanningType, task_id: int, user: CurrentUser, db: Database) -> PlanningTask:
    task = db.scalar(
        select(PlanningTask).where(
            PlanningTask.id == task_id,
            PlanningTask.planning_type == task_type,
            PlanningTask.user_id == user.id,
        )
    )
    if task is None:
        raise api_error(404, "task_not_found", "规划任务不存在。")
    return task


def finished(task_type: PlanningType, task_id: int, user: CurrentUser, db: Database) -> dict:
    task = lookup(task_type, task_id, user, db)
    if task.status == Status.FAILED:
        raise api_error(409, task.error_code or "planning_failed", task.error or "规划任务失败。")
    if task.status != Status.COMPLETED or task.result is None:
        raise api_error(409, "task_pending", "规划结果仍在生成中。")
    return {**task.result, "id": task.id, "is_favorite": task.is_favorite}


@router.post("/single-tasks", status_code=201)
def create_single(data: SingleRequest, request: Request, user: CurrentUser, db: Database) -> int:
    return submit(PlanningType.SINGLE, data, request, user, db)


@router.post("/route-tasks", status_code=201)
def create_route(data: RouteRequest, request: Request, user: CurrentUser, db: Database) -> int:
    return submit(PlanningType.ROUTE, data, request, user, db)


@router.post("/multi-tasks", status_code=201)
def create_multi(data: MultiRequest, request: Request, user: CurrentUser, db: Database) -> int:
    return submit(PlanningType.MULTI, data, request, user, db)


@router.post("/smart-tasks", status_code=201)
def create_smart(data: SmartRequest, request: Request, user: CurrentUser, db: Database) -> int:
    return submit(PlanningType.SMART, data, request, user, db)


@router.get("/single-tasks/{task_id}/result")
def single_result(task_id: TaskID, user: CurrentUser, db: Database) -> SingleResult:
    return SingleResult.model_validate(finished(PlanningType.SINGLE, task_id, user, db))


@router.get("/route-tasks/{task_id}/result")
def route_result(task_id: TaskID, user: CurrentUser, db: Database) -> RouteResult:
    return RouteResult.model_validate(finished(PlanningType.ROUTE, task_id, user, db))


@router.get("/multi-tasks/{task_id}/result")
def multi_result(task_id: TaskID, user: CurrentUser, db: Database) -> MultiResult:
    return MultiResult.model_validate(finished(PlanningType.MULTI, task_id, user, db))


@router.get("/smart-tasks/{task_id}/result")
def smart_result(task_id: TaskID, user: CurrentUser, db: Database) -> SmartResult:
    return SmartResult.model_validate(finished(PlanningType.SMART, task_id, user, db))


@router.get("/tasks/{task_type}/{task_id}/status")
def status(task_type: PlanningType, task_id: TaskID, user: CurrentUser, db: Database) -> TaskStatus:
    task = lookup(task_type, task_id, user, db)
    return TaskStatus(
        task_id=task.id,
        task_type=task_type,
        status=task.status,
        has_result=task.status == Status.COMPLETED and task.result is not None,
        title=task.title,
        created_at=in_utc(task.created_at),
        error_code=task.error_code,
        error=task.error,
    )


@router.patch("/tasks/{task_type}/{task_id}/favorite", status_code=204)
def set_favorite(
    task_type: PlanningType, task_id: TaskID, data: FavoriteRequest, user: CurrentUser, db: Database
) -> None:
    changed = db.execute(
        update(PlanningTask)
        .where(
            PlanningTask.id == task_id,
            PlanningTask.user_id == user.id,
            PlanningTask.planning_type == task_type,
            PlanningTask.status == Status.COMPLETED,
        )
        .values(is_favorite=data.is_favorite)
    ).rowcount
    if not changed:
        lookup(task_type, task_id, user, db)
        raise api_error(409, "task_pending", "规划完成后可以收藏。")
    db.commit()


@router.delete("/{task_type}-tasks", status_code=204)
def delete_tasks(
    task_type: PlanningType,
    user: CurrentUser,
    db: Database,
    ids: Annotated[list[int] | None, Query(alias="taskIds", max_length=1000)] = None,
    bracket_ids: Annotated[list[int] | None, Query(alias="taskIds[]", max_length=1000)] = None,
) -> None:
    requested = {*ids} if ids else set()
    requested.update(bracket_ids or [])
    if not requested or any(not 1 <= task_id <= 2_147_483_647 for task_id in requested):
        raise api_error(422, "invalid_task_ids", "请填写有效的规划任务编号。")
    db.execute(
        delete(PlanningTask).where(
            PlanningTask.id.in_(requested),
            PlanningTask.user_id == user.id,
            PlanningTask.planning_type == task_type,
        )
    )
    db.commit()


def list_tasks(
    data: TaskListRequest, user: CurrentUser, db: Database, task_type: PlanningType | None = None
) -> TaskList:
    conditions = [PlanningTask.user_id == user.id]
    if task_type:
        conditions.append(PlanningTask.planning_type == task_type)
    if data.query:
        for key, value in data.query.model_dump(exclude_none=True).items():
            column = getattr(PlanningTask, key)
            if key in {"title", "source", "target"}:
                conditions.append(column.contains(value, autoescape=True))
            elif key == "created_at":
                conditions.append(column >= datetime.combine(value, time.min, UTC))
                if value != date.max:
                    conditions.append(column < datetime.combine(value + timedelta(days=1), time.min, UTC))
            else:
                conditions.append(column == value)
    total = db.scalar(select(func.count()).select_from(PlanningTask).where(*conditions))
    stmt = select(PlanningTask).where(*conditions)
    for field in data.sort or ["-created_at"]:
        column = getattr(PlanningTask, field.removeprefix("-"))
        stmt = stmt.order_by(column.desc() if field.startswith("-") else column.asc())
    stmt = stmt.order_by(PlanningTask.id.desc()).offset(data.page * data.size).limit(data.size)
    rows = [
        TaskItem.model_validate(task).model_copy(update={"created_at": in_utc(task.created_at)})
        for task in db.scalars(stmt)
    ]
    return TaskList(total=total, data=rows)


@router.post("/tasks/list")
def unified_list(user: CurrentUser, db: Database, data: ListBody = None) -> TaskList:
    return list_tasks(data or TaskListRequest(), user, db)


@router.post("/{task_type}-tasks/list")
def mode_list(
    task_type: PlanningType,
    user: CurrentUser,
    db: Database,
    data: ListBody = None,
) -> TaskList:
    return list_tasks(data or TaskListRequest(), user, db, task_type)


@router.get("/stats")
def stats(user: CurrentUser, db: Database) -> PlanningStats:
    grouped = db.execute(
        select(
            PlanningTask.planning_type,
            func.count(),
            func.count().filter(PlanningTask.is_favorite.is_(True)),
        )
        .where(PlanningTask.user_id == user.id)
        .group_by(PlanningTask.planning_type)
    )
    distribution = dict.fromkeys(PlanningType, 0)
    favorites = 0
    for mode, count, favorite_count in grouped:
        distribution[PlanningType(mode)] = count
        favorites += favorite_count
    return PlanningStats(
        total_plans=sum(distribution.values()), favorited_plans=favorites, mode_distribution=distribution
    )
