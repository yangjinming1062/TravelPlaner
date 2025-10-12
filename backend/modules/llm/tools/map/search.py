import json
from typing import Type

from pydantic import BaseModel
from pydantic import Field

from .base import MapBaseTool


class TextSearchInput(BaseModel):
    """关键字搜索工具输入参数"""

    keywords: str = Field(description="搜索关键词，如：景点名称、餐厅、酒店等")
    city: str | None = Field(default=None, description="搜索城市（可选）")
    page: int = Field(default=1, description="页码")
    offset: int = Field(default=10, description="每页记录数量")


class NearbySearchInput(BaseModel):
    """周边搜索工具输入参数"""

    keywords: str = Field(description="搜索关键词，如：餐厅、ATM等")
    longitude: float = Field(description="中心点经度")
    latitude: float = Field(description="中心点纬度")
    radius: int = Field(default=1000, description="搜索半径（米）")
    page: int = Field(default=1, description="页码")
    offset: int = Field(default=10, description="每页记录数量")


class TextSearchTool(MapBaseTool):
    """关键字POI搜索工具"""

    name: str = "map_text_search"
    description: str = "关键字POI搜索工具，用于在指定城市搜索地点信息。"
    args_schema: Type[BaseModel] = TextSearchInput

    async def _arun(self, keywords: str, city: str | None = None, page: int = 1, offset: int = 10, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            result = await sdk.search.text_search(keywords=keywords, region=city, page=page, offset=offset, extensions="all")
            if not result or not result.pois:
                return "未找到搜索结果"
            return json.dumps([poi.model_dump_json() for poi in result.pois])
        except Exception as e:
            self.logger.error(f"关键字搜索失败: {e}", exc_info=True)
            return f"关键字搜索失败: {str(e)}"


class NearbySearchTool(MapBaseTool):
    """周边POI搜索工具"""

    name: str = "map_nearby_search"
    description: str = "周边POI搜索工具，用于搜索指定坐标周边的地点信息。"
    args_schema: Type[BaseModel] = NearbySearchInput

    async def _arun(self, keywords: str, longitude: float, latitude: float, radius: int = 1000, page: int = 1, offset: int = 10, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            result = await sdk.search.nearby_search(
                location=f"{longitude},{latitude}", keywords=keywords, radius=radius, page=page, offset=offset, extensions="all"
            )
            if not result or not result.pois:
                return "未找到搜索结果"
            return json.dumps([poi.model_dump_json() for poi in result.pois])
        except Exception as e:
            self.logger.error(f"周边搜索失败: {e}", exc_info=True)
            return f"周边搜索失败: {str(e)}"
