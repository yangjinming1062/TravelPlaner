from typing import Any
from typing import Type

import aiohttp
from config import CONFIG
from pydantic import BaseModel
from pydantic import Field

from ..base import CustomToolBase


class WebSearchInput(BaseModel):
    """Web搜索工具输入参数"""

    query: str = Field(description="要搜索的关键词或问题")
    max_results: int = Field(default=5, description="返回的最大结果数量，范围1-10")


class WebSearchTool(CustomToolBase):
    """
    Web搜索工具

    功能：
    - 使用Bing Search API搜索互联网信息
    - 支持搜索机票价格、酒店价格、景点信息等实时数据
    - 自动格式化搜索结果

    使用场景：
    - 查询机票价格和航班信息
    - 搜索酒店价格和预订信息
    - 获取景点最新信息和评价
    - 搜索旅游攻略和建议
    """

    name: str = "web_search"
    description: str = """
    用于搜索互联网上的最新信息。适用于以下场景：
    - 查询机票价格、航班时刻表
    - 搜索酒店价格、预订信息
    - 获取景点信息、开放时间、门票价格
    - 查找旅游攻略、路线推荐
    - 搜索餐厅推荐、美食信息
    当需要获取实时的、最新的互联网信息时使用此工具。
    """
    args_schema: Type[BaseModel] = WebSearchInput

    # 工具配置属性
    api_key: str | None = None
    api_url: str = "https://api.bing.microsoft.com/v7.0/search"
    timeout: int = 10

    def __init__(self):
        """初始化Web搜索工具"""
        super().__init__(logger_name="web_search")
        # 从配置加载API密钥
        if not self.api_key:
            self.api_key = getattr(CONFIG, "bing_search_api_key", None)

    async def _arun(self, query: str, max_results: int = 5) -> str:
        """异步执行搜索"""
        # 验证API密钥
        if not self.api_key:
            return "错误：未配置Bing Search API密钥。请在config.yaml中设置bing_search_api_key。"

        # 验证参数
        if not query or not query.strip():
            return "错误：搜索查询不能为空"

        max_results = max(1, min(max_results, 10))

        try:
            # 执行搜索
            results = await self._search_bing(query, max_results)

            # 格式化结果
            if results:
                formatted_results = self._format_results(results, query)
                return formatted_results
            else:
                return f"没有找到关于 '{query}' 的相关结果。"

        except Exception as e:
            return f"搜索出错: {str(e)}"

    async def _search_bing(self, query: str, max_results: int) -> list[dict[str, Any]]:
        """使用Bing Search API执行搜索"""
        headers = {
            "Ocp-Apim-Subscription-Key": self.api_key,
        }

        params = {
            "q": query,
            "count": max_results,
            "mkt": "zh-CN",  # 中文市场
            "freshness": "Month",  # 获取最近一个月的结果
        }

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
            async with session.get(self.api_url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_bing_results(data)
                else:
                    error_text = await response.text()
                    raise Exception(f"Bing API错误: HTTP {response.status}, {error_text}")

    def _parse_bing_results(self, data: dict) -> list[dict[str, Any]]:
        """解析Bing搜索结果"""
        results = []
        web_pages = data.get("webPages", {}).get("value", [])

        for item in web_pages:
            result = {
                "title": item.get("name", ""),
                "url": item.get("url", ""),
                "snippet": item.get("snippet", ""),
                "date": item.get("dateLastCrawled"),
            }
            results.append(result)

        return results

    def _format_results(self, results: list[dict[str, Any]], query: str) -> str:
        """格式化搜索结果为可读文本"""
        if not results:
            return f"没有找到关于 '{query}' 的搜索结果。"

        formatted = f"🔍 关于 '{query}' 的搜索结果：\n\n"

        for i, result in enumerate(results, 1):
            formatted += f"**{i}. {result['title']}**\n"
            formatted += f"   🔗 {result['url']}\n"
            formatted += f"   📄 {result['snippet']}\n"
            if result.get("date"):
                formatted += f"   📅 最后更新: {result['date']}\n"
            formatted += "\n"

        formatted += "💡 提示：如需更详细信息，请访问相关链接。"

        return formatted
