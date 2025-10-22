import asyncio
import atexit
import time
from typing import Any

from langchain.tools import BaseTool

from ..tools.map import *
from ..tools.web import *


class ToolManager:
    """
    工具调用管理器
    - 自动注册和发现工具
    - 提供按类别、标签获取工具的方法
    - 并发执行工具调用并返回结果
    - 自动清理和关闭工具资源
    """

    _cleanup_registered = False

    def __init__(self, logger, metrics):
        self.logger = logger
        self.metrics = metrics
        self._tools: dict[str, BaseTool] = {}
        self._metadata: dict[str, dict[str, Any]] = {}
        self._toolsets: dict[str, list[str]] = {}

        self._register_all_tools()
        self._define_toolsets()

        if not ToolManager._cleanup_registered:
            self._register_cleanup()
            ToolManager._cleanup_registered = True

    async def execute_tool_calls(self, tool_calls: list[dict]) -> list[dict]:
        """
        并发执行来自LLM的多个工具调用请求
        """

        async def run_one_tool(tool_call: dict):
            tool_name = tool_call["name"]
            tool_call_id = tool_call["id"]
            arguments = tool_call["args"]

            tool = self._tools.get(tool_name)
            start_time = time.time()

            if not tool:
                error_msg = f"工具 '{tool_name}' 未找到或未注册。"
                self.logger.error(f"工具调用失败 (ID: {tool_call_id}): {error_msg}")
                self.metrics.increment_metric("tool_management", "failed_calls")
                return {"id": tool_call_id, "result": error_msg}

            try:
                self.logger.debug(f"开始调用工具 '{tool_name}' (ID: {tool_call_id}) with args: {arguments}")
                self.metrics.increment_metric("tool_management", "total_calls")
                # 使用 ainvoke，让 LangChain 处理参数绑定和校验
                result = await tool.ainvoke(arguments)
                duration_ms = (time.time() - start_time) * 1000
                self.logger.debug(f"工具 '{tool_name}' (ID: {tool_call_id}) 执行成功, 耗时: {duration_ms:.2f}ms")
                self.metrics.increment_metric("tool_management", "successful_calls")
                # 更新平均执行时间
                total_successful = self.metrics.tool_management.get("successful_calls", 1)
                current_avg = self.metrics.tool_management.get("average_execution_time", 0.0)
                new_avg = (current_avg * (total_successful - 1) + duration_ms) / total_successful
                self.metrics.update_metric("tool_management", "average_execution_time", new_avg)
                return {"id": tool_call_id, "result": result}
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                self.logger.error(f"工具 '{tool_name}' (ID: {tool_call_id}) 调用异常: {e}", exc_info=True)
                self.metrics.increment_metric("tool_management", "failed_calls")
                return {"id": tool_call_id, "result": f"执行工具时发生错误: {e}"}

        tasks = [run_one_tool(tc) for tc in tool_calls]
        results = await asyncio.gather(*tasks)
        return results

    def register_tool(self, tool: BaseTool, category: str = "general", tags: list[str] | None = None, description: str | None = None) -> None:
        tool_name = tool.name
        self._tools[tool_name] = tool
        self._metadata[tool_name] = {
            "category": category,
            "tags": tags or [],
            "description": description or tool.description,
        }

    def get_tool(self, tool_name: str) -> BaseTool | None:
        return self._tools.get(tool_name)

    def get_all_tools(self) -> list[BaseTool]:
        return list(self._tools.values())

    def clear_all_tools(self) -> None:
        self._tools.clear()
        self._metadata.clear()

    def get_toolset(self, toolset_name: str) -> list[BaseTool]:
        tool_names = self._toolsets.get(toolset_name, [])
        return [self._tools[name] for name in tool_names if name in self._tools]

    def _register_all_tools(self) -> None:
        self._register_web_tools()
        self._register_map_tools()

    def _register_web_tools(self) -> None:
        # 注册Web搜索工具
        web_search = create_web_search_tool()
        self.register_tool(
            tool=web_search,
            category="web",
            tags=["search", "internet", "realtime"],
        )

        # 注册地点搜索工具
        places_search = create_places_search_tool()
        self.register_tool(
            tool=places_search,
            category="web",
            tags=["search", "places", "location", "travel"],
        )

    def _register_map_tools(self) -> None:
        tools_to_register = [
            (AddressGeocodingTool(), "map", ["geocoding", "location", "address"]),
            (ReverseGeocodingTool(), "map", ["geocoding", "location", "address"]),
            (DrivingRouteTool(), "map", ["routing", "navigation", "path", "driving"]),
            (WalkingRouteTool(), "map", ["routing", "navigation", "path", "walking"]),
            (TransitRouteTool(), "map", ["routing", "navigation", "path", "transit"]),
            (BicyclingRouteTool(), "map", ["routing", "navigation", "path", "bicycling"]),
            (TextSearchTool(), "map", ["search", "poi", "location"]),
            (NearbySearchTool(), "map", ["search", "poi", "location", "nearby"]),
            (LiveWeatherTool(), "map", ["weather", "forecast", "live"]),
            (ForecastWeatherTool(), "map", ["weather", "forecast"]),
        ]
        for tool, category, tags in tools_to_register:
            self.register_tool(tool=tool, category=category, tags=tags)

    def _define_toolsets(self) -> None:
        self._toolsets["travel_planning"] = [
            "map_address_geocoding",
            "map_reverse_geocoding",
            "map_text_search",
            "map_nearby_search",
            "map_driving_route",
            "map_walking_route",
            "map_transit_route",
            "map_bicycling_route",
            "map_live_weather",
            "map_forecast_weather",
        ]
        self._toolsets["web_search"] = ["web_search", "places_search"]
        self._toolsets["map_services"] = self._toolsets["travel_planning"]
        self._toolsets["all"] = list(self._tools.keys())

    def _register_cleanup(self):
        def _cleanup_sync():
            self.logger.info("程序退出，自动关闭所有工具...")
            try:
                asyncio.run(self.close_all_tools())
                self.logger.info("所有工具已成功关闭。")
            except Exception as e:
                self.logger.error(f"工具自动清理过程中发生错误: {e}", exc_info=True)

        atexit.register(_cleanup_sync)

    async def close_all_tools(self):
        self.logger.info(f"正在关闭 {len(self._tools)} 个工具...")
        for tool_name, tool in self._tools.items():
            if hasattr(tool, "close") and asyncio.iscoroutinefunction(tool.close):
                try:
                    await tool.close()
                except Exception as e:
                    self.logger.warning(f"关闭工具 '{tool_name}' 时发生错误: {e}", exc_info=True)
