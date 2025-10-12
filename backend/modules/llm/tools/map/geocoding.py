import json
from typing import Type

from modules.amap import GeocodingResult
from modules.amap import ReverseGeocodingResult
from pydantic import BaseModel
from pydantic import Field

from .base import MapBaseTool


class GeocodingInput(BaseModel):
    """地理编码工具输入参数"""

    address: str = Field(description="要转换为坐标的地址")
    city: str | None = Field(default=None, description="指定查询的城市（可选）")


class ReverseGeocodingInput(BaseModel):
    """逆地理编码工具输入参数"""

    longitude: float = Field(description="要转换为地址的经度")
    latitude: float = Field(description="要转换为地址的纬度")


class AddressGeocodingTool(MapBaseTool):
    """
    地理编码工具: 地址 -> 坐标
    """

    name: str = "map_address_geocoding"
    description: str = "地理编码工具，用于将地址（如“北京市朝阳区望京SOHO”）转换为经纬度坐标。"
    args_schema: Type[BaseModel] = GeocodingInput

    async def _arun(self, address: str, city: str | None = None, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            results: list[GeocodingResult] = await sdk.geocoding.geocode(address=address, city=city)
            if not results:
                return "未找到坐标信息"
            return json.dumps([result.model_dump_json() for result in results])
        except Exception as e:
            self.logger.error(f"地理编码操作失败: {e}", exc_info=True)
            return f"地理编码失败: {str(e)}"


class ReverseGeocodingTool(MapBaseTool):
    """
    逆地理编码工具: 坐标 -> 地址
    """

    name: str = "map_reverse_geocoding"
    description: str = "逆地理编码工具，用于将坐标（如经度116.480881, 纬度39.989410）转换为详细地址。"
    args_schema: Type[BaseModel] = ReverseGeocodingInput

    async def _arun(self, longitude: float, latitude: float, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            result: ReverseGeocodingResult | None = await sdk.geocoding.reverse_geocode(location=f"{longitude},{latitude}")
            if not result:
                return "未找到地址信息"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"逆地理编码操作失败: {e}", exc_info=True)
            return f"逆地理编码失败: {str(e)}"
