# LLM 工具系统权威指南

## 1. 概述

LLM 工具系统为 TravelPlanner 项目提供了强大的外部能力，使 AI 助手能够访问实时互联网信息和高德地图服务。本文档是关于工具系统的**唯一权威指南**，涵盖了从使用到开发的所有方面。

该系统围绕两个核心组件构建：

- **`CustomToolBase`**：所有工具的基类，提供统一的日志记录、异步执行模型和自动资源清理契约。
- **`ToolManager`**：所有工具的中央管理器，负责工具的发现、执行、生命周期控制和结果返回。

## 2. 核心概念与用法

### ToolManager：你的工具箱

`ToolManager` 是与工具交互和管理的唯一入口。当你实例化 `LLMClient` 时，一个 `ToolManager` 实例会被自动创建，并自动发现和注册系统中所有可用的工具。

```python
import asyncio
from unittest.mock import MagicMock
from modules.llm import ToolManager # Direct access if needed

async def main():
    # 通常你不需要直接实例化 ToolManager，LLMClient 会自动处理。
    # 但如果需要独立使用，可以这样做：
    logger = MagicMock()
    metrics = MagicMock()
    tool_manager = ToolManager(logger, metrics)

    # 按名称获取单个工具
    weather_tool = tool_manager.get_tool("map_live_weather")
    if weather_tool:
        # LangChain 的标准调用方式是 ainvoke，它负责处理输入 schema 的校验和参数传递
        result = await weather_tool.ainvoke({"city": "北京"})
        print(result)
        # > "{\"weather\": \"晴\", \"temperature\": \"25\", ...}"
```

## 3. 如何实现工具调用

### 权威示例：端到端天气查询（自动模式）

这是与 LLM 交互的**推荐方式**。

```python
import asyncio
from modules.llm import LLMClient

async def main():
    # 1. 初始化 LLMClient
    llm_client = LLMClient()

    # 2. 从 ToolManager 获取并绑定工具
    # 这是使用工具前至关重要的一步！
    weather_tool = llm_client.tool_manager.get_tool("map_live_weather")
    llm_client.add_tools([weather_tool])

    # 3. 提问
    # chat 方法会自动处理工具检测、执行、结果返回和最终答案的生成。
    user_prompt = "查询上海今天的天气"
    print(f"用户提问: {user_prompt}")
    final_response = await llm_client.chat(user_prompt=user_prompt) # auto_handle_tool_calls=True by default

    # 3. 获得最终答案
    if final_response:
        print(f'LLM 返回最终答案: "{final_response.content}"')

if __name__ == "__main__":
    asyncio.run(main())
```
这个例子展示了设计的核心哲学：**把复杂性封装起来，提供一个干净的接口。** `chat` 方法内部处理了至少两轮与 LLM 的对话和一次工具执行，但作为调用者，你只需要关心最初的问题和最终的答案。

### 手动模式（仅限高级用途）

如果你需要对工具调用流程进行精细控制，可以将 `auto_handle_tool_calls` 设置为 `False`。

```python
# ...准备工作同上...
import asyncio
from modules.llm import LLMClient

async def main():
    llm_client = LLMClient()
    user_prompt = "查询上海今天的天气"

    # 步骤 1: 首次调用，获得工具调用请求
    initial_response = await llm_client.chat(user_prompt, auto_handle_tool_calls=False)

    # 步骤 2: 手动执行工具
    if initial_response.tool_calls:
        # ToolManager 已经帮你执行了，但这里演示手动获取结果的流程
        # 在重构后，ToolManager 位于 LLMClient 内部
        tool_manager = llm_client.tool_manager
        tool_results = await tool_manager.execute_tool_calls(initial_response.tool_calls)

        # 步骤 3: 将结果反馈给 LLM
        final_response = await llm_client.chat(tool_results=tool_results)
        print(f'LLM 返回最终答案: "{final_response.content}"')

if __name__ == "__main__":
    asyncio.run(main())
```

## 4. 可用工具目录

### Web 搜索工具

所有Web搜索工具使用Google Serper API，需要在`config.yaml`中配置`serper_api_key`。

#### 创建方法
- **create_web_search_tool()**: 创建通用Web搜索工具（工具名：`web_search`）
- **create_places_search_tool()**: 创建地点搜索工具（工具名：`places_search`）
#### 特点
- **Web搜索**: 通用互联网信息搜索
- **Places搜索**: 搜索餐厅、酒店、景点，返回地址、评分、价格等详细信息

#### 配置
```yaml
serper_api_key: "你的API密钥"  # 在 https://serper.dev 获取
serper_search_max_results: 10   # 可选，默认10
```

### 地图工具 (map)

所有地图工具均为异步，并返回结构化的 `str`。

- **AddressGeocodingTool (`map_address_geocoding`)**: 地址 -> 坐标
- **ReverseGeocodingTool (`map_reverse_geocoding`)**: 坐标 -> 地址
- **TextSearchTool (`map_text_search`)**: 关键字搜索POI
- **NearbySearchTool (`map_nearby_search`)**: 周边搜索POI
- **DrivingRouteTool (`map_driving_route`)**: 驾车路线规划
- **WalkingRouteTool (`map_walking_route`)**: 步行路线规划
- **TransitRouteTool (`map_transit_route`)**: 公交路线规划
- **BicyclingRouteTool (`map_bicycling_route`)**: 骑行路线规划
- **LiveWeatherTool (`map_live_weather`)**: 实况天气
- **ForecastWeatherTool (`map_forecast_weather`)**: 天气预报

## 5. 如何添加新工具

添加新工具非常简单，只需遵循以下两步：

### 步骤1：创建工具类
创建一个继承自 `CustomToolBase` 的工具类。

```python
# backend/modules/llm/tools/my_tools/my_tool.py
from pydantic import BaseModel, Field
from typing import Type
from ..base import CustomToolBase

class MyToolInput(BaseModel):
    message: str = Field(description="要处理的消息")

class MyTool(CustomToolBase):
    name: str = "my_custom_tool"
    description: str = "这是一个自定义工具的描述"
    args_schema: Type[BaseModel] = MyToolInput

    async def _arun(self, message: str) -> dict:
        # 工具应该返回结构化数据
        return {"status": "processed", "original_message": message}
```

### 步骤2：在 ToolManager 中注册
在 `backend/modules/llm/core/tool_manager.py` 的 `_register_all_tools` 方法中添加你的注册逻辑。

## 6. 配置

API 密钥在 `config.yaml` 中配置。

```yaml
# Bing Search API 配置
bing_search_api_key: "your-bing-api-key"

# 高德地图配置
amap_key: "your-amap-key"
```
