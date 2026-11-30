import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from backend.common.model import utc_now

from .controller import Planner
from .enums import PlanningType, Status
from .locations import PlanningError
from .models import PlanningTask
from .schemas import PlanResult

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Claim:
    task_id: int
    mode: PlanningType
    payload: dict
    token: str


class PlanningWorker:
    def __init__(self, sessions: sessionmaker, planner: Planner, *, timeout: float, interval: float):
        self.sessions = sessions
        self.planner = planner
        self.timeout = timeout
        self.interval = interval

    def claim(self) -> Claim | None:
        now = utc_now()
        token = str(uuid4())
        ready = or_(
            PlanningTask.status == Status.PENDING,
            and_(PlanningTask.status == Status.PROCESSING, PlanningTask.lease_until <= now),
        )
        candidate = (
            select(PlanningTask.id)
            .where(ready)
            .order_by(PlanningTask.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        stmt = (
            update(PlanningTask)
            .where(PlanningTask.id == candidate, ready)
            .values(
                status=Status.PROCESSING,
                claim_token=token,
                lease_until=now + timedelta(seconds=self.timeout + 30),
            )
            .returning(PlanningTask.id, PlanningTask.planning_type, PlanningTask.request_data)
        )
        with self.sessions.begin() as db:
            row = db.execute(stmt).one_or_none()
            if row is None:
                return None
            return Claim(row.id, PlanningType(row.planning_type), row.request_data, token)

    def finish(self, claim: Claim, result: PlanResult | None, error: PlanningError | None) -> None:
        updates = {"claim_token": None, "lease_until": None}
        if result:
            data = result.model_dump(mode="json", exclude={"id", "is_favorite"})
            updates.update(result=data, status=Status.COMPLETED, error_code=None, error=None)
            if claim.mode == PlanningType.SMART:
                updates["target"] = data["destination"]
        else:
            updates.update(status=Status.FAILED, error_code=error.code, error=str(error)[:512])
        with self.sessions.begin() as db:
            db.execute(
                update(PlanningTask)
                .where(PlanningTask.id == claim.task_id, PlanningTask.claim_token == claim.token)
                .values(**updates)
            )

    async def run(self) -> None:
        while True:
            try:
                claim = await asyncio.to_thread(self.claim)
                if claim is not None:
                    await self.process(claim)
                    continue
            except SQLAlchemyError:
                log.exception("读取或保存规划任务失败")
            await asyncio.sleep(self.interval)

    async def process(self, claim: Claim) -> None:
        result, error = None, None
        try:
            async with asyncio.timeout(self.timeout):
                result = await self.planner.plan(claim.task_id, claim.mode, claim.payload)
        except PlanningError as exc:
            error = exc
        except TimeoutError:
            error = PlanningError("planning_timeout", "地图查询或行程生成超时，请稍后重新提交。")
        except Exception:
            log.exception("规划任务 %s 执行失败", claim.task_id)
            error = PlanningError("planning_failed", "规划任务处理失败，请稍后重新提交。")
        # The token prevents a stale worker from overwriting a recovered or deleted task.
        await asyncio.to_thread(self.finish, claim, result, error)
