from enum import StrEnum


class PlanningType(StrEnum):
    SINGLE = "single"
    ROUTE = "route"
    MULTI = "multi"
    SMART = "smart"


class Status(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Transport(StrEnum):
    CAR = "自驾"
    GAS = "自驾（纯油）"
    EV = "自驾（纯电）"
    HYBRID = "自驾（混动）"
    TRAIN = "火车"
    PLANE = "飞机"
    COACH = "客车"

    @property
    def is_car(self) -> bool:
        return self in (self.CAR, self.GAS, self.EV, self.HYBRID)

    @property
    def is_road(self) -> bool:
        return self.is_car or self == self.COACH


class RoutePreference(StrEnum):
    BALANCED = "平衡"
    FAST = "速度优先"
    SCENIC = "风景优先"
    ECONOMICAL = "经济优先"
