from typing import Type

from modules.amap import WeatherType
from pydantic import BaseModel
from pydantic import Field

from .base import MapBaseTool


class WeatherInput(BaseModel):
    """天气查询工具输入参数"""

    city: str = Field(description="要查询天气的城市名称或城市编码")


class LiveWeatherTool(MapBaseTool):
    """实况天气查询工具"""

    name: str = "map_live_weather"
    description: str = "实况天气查询工具，用于查询当前的实时天气情况。"
    args_schema: Type[BaseModel] = WeatherInput

    async def _arun(self, city: str, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            result = await sdk.weather.get_weather(city=city, weather_type=WeatherType.LIVE)
            if not result or not result.lives:
                return "未找到天气信息"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"🌤️实况天气查询失败: {e}", exc_info=True)
            return f"实况天气查询失败: {str(e)}"


class ForecastWeatherTool(MapBaseTool):
    """天气预报查询工具"""

    name: str = "map_forecast_weather"
    description: str = "天气预报查询工具，用于查询未来3-4天的天气预报。"
    args_schema: Type[BaseModel] = WeatherInput

    async def _arun(self, city: str, **kwargs) -> str:
        try:
            sdk = await self._get_sdk()
            result = await sdk.weather.get_weather(city=city, weather_type=WeatherType.FORECAST)
            if not result or not result.forecasts:
                return "未找到天气预报"
            return result.model_dump_json()
        except Exception as e:
            self.logger.error(f"预报天气查询失败: {e}", exc_info=True)
            return f"预报天气查询失败: {str(e)}"
