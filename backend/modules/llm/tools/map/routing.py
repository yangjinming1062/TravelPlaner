from typing import Type

from modules.amap import AMapSDK
from modules.amap import GeocodingResult
from modules.amap import RoutingStrategy
from pydantic import BaseModel
from pydantic import Field

from .base import MapBaseTool


class RouteByAddressInput(BaseModel):
    """地址路径规划工具输入参数"""

    origin: str = Field(description="起点地址名称")
    destination: str = Field(description="终点地址名称")
    strategy: int = Field(
        description="路径规划策略: 0(速度最快)/1(距离最短)/2(避免拥堵)/3(避免高速)/4(避免收费)/5(避免高速和收费)/6(高速优先)/7(收费优先)/8(高速和收费优先)/9(避免轮渡)",
        default=0,
    )


class TransitRouteInput(BaseModel):
    """公交路径规划工具输入参数"""

    origin: str = Field(description="起点地址名称")
    destination: str = Field(description="终点地址名称")
    strategy: int = Field(description="路径规划策略: 0(最快捷模式)/1(最少换乘)/2(最少步行)/3(最舒适)/4(不乘地铁)", default=0)
    city: str = Field(description="城市名称（公交规划必需）")


class RouteBaseTool(MapBaseTool):
    """路径规划工具的基类，增加了地址解析功能"""

    async def _resolve_location(self, sdk: AMapSDK, location: str) -> str:
        results: list[GeocodingResult] = await sdk.geocoding.geocode(address=location)
        if not results:
            raise ValueError(f"无法解析位置：{location}")
        return str(results[0].location)


class DrivingRouteTool(RouteBaseTool):
    """驾车路径规划工具"""

    name: str = "map_driving_route"
    description: str = "驾车路径规划工具，用于规划两地之间的驾车路线。"
    args_schema: Type[BaseModel] = RouteByAddressInput

    async def _arun(self, origin: str, destination: str, strategy: int = 0, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            origin_coord = await self._resolve_location(sdk, origin)
            destination_coord = await self._resolve_location(sdk, destination)
            result = await sdk.routing.driving_route(origin=origin_coord, destination=destination_coord, strategy=RoutingStrategy(str(strategy)))
            if not result or not result.paths:
                return "未能规划驾车路线"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"🚗驾车路径规划失败: {e}", exc_info=True)
            return f"驾车路径规划失败: {str(e)}"


class WalkingRouteTool(RouteBaseTool):
    """步行路径规划工具"""

    name: str = "map_walking_route"
    description: str = "步行路径规划工具，用于规划两地之间的步行路线。"
    args_schema: Type[BaseModel] = RouteByAddressInput

    async def _arun(self, origin: str, destination: str, strategy: int = 0, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            origin_coord = await self._resolve_location(sdk, origin)
            destination_coord = await self._resolve_location(sdk, destination)
            result = await sdk.routing.walking_route(origin=origin_coord, destination=destination_coord, strategy=RoutingStrategy(str(strategy)))
            if not result or not result.paths:
                return "未能规划步行路线"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"🚶步行路径规划失败: {e}", exc_info=True)
            return f"步行路径规划失败: {str(e)}"


class TransitRouteTool(RouteBaseTool):
    """公交路径规划工具"""

    name: str = "map_transit_route"
    description: str = "公交路径规划工具，用于规划两地之间的公交换乘路线。"
    args_schema: Type[BaseModel] = TransitRouteInput

    async def arun(self, origin: str, destination: str, city: str, strategy: int = 0, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            origin_coord = await self._resolve_location(sdk, origin)
            destination_coord = await self._resolve_location(sdk, destination)
            result = await sdk.routing.transit_route(
                origin=origin_coord, destination=destination_coord, city=city, strategy=RoutingStrategy(str(strategy))
            )
            if not result or not result.transits:
                return "未能规划公交路线"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"🚌公交路径规划失败: {e}", exc_info=True)
            return f"公交路径规划失败: {str(e)}"


class BicyclingRouteTool(RouteBaseTool):
    """骑行路径规划工具"""

    name: str = "map_bicycling_route"
    description: str = "骑行路径规划工具，用于规划两地之间的骑行路线。"
    args_schema: Type[BaseModel] = RouteByAddressInput

    async def _arun(self, origin: str, destination: str, strategy: int = 0, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            origin_coord = await self._resolve_location(sdk, origin)
            destination_coord = await self._resolve_location(sdk, destination)
            result = await sdk.routing.bicycling_route(origin=origin_coord, destination=destination_coord, strategy=RoutingStrategy(str(strategy)))
            if not result or not result.paths:
                return "未能规划骑行路线"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"🚴骑行路径规划失败: {e}", exc_info=True)
            return f"骑行路径规划失败: {str(e)}"
