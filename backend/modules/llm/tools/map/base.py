from typing import Any

from modules.amap import AMapSDK

from ..base import CustomToolBase


class MapBaseTool(CustomToolBase):
    """地图工具的基类，封装通用逻辑"""

    _sdk: Any = None

    def __init__(self):
        super().__init__(logger_name="map")
        self._sdk = None

    async def _get_sdk(self) -> AMapSDK:
        """获取或创建SDK实例"""
        if self._sdk is None:
            self._sdk = AMapSDK(logger=self.logger)
            await self._sdk.__aenter__()
        return self._sdk

    async def close(self):
        """关闭工具，释放资源"""
        if self._sdk:
            await self._sdk.close()
            self._sdk = None
