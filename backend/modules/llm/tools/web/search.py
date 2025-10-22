from config import CONFIG
from langchain.tools import BaseTool
from langchain.tools import Tool
from langchain_community.utilities import GoogleSerperAPIWrapper


def create_web_search_tool() -> BaseTool:
    wrapper = GoogleSerperAPIWrapper(
        gl="cn",
        hl="zh-cn",
        serper_api_key=CONFIG.serper_api_key,
        k=CONFIG.serper_search_max_results,
        type="search",
    )

    return Tool(
        name="web_search",
        description="""用于搜索互联网上的最新信息。适用于以下场景：
    - 查询机票价格、航班时刻表
    - 搜索酒店价格、预订信息
    - 获取景点信息、开放时间、门票价格
    - 查找旅游攻略、路线推荐
    - 搜索餐厅推荐、美食信息
    当需要获取实时的、最新的互联网信息时使用此工具。
    输入应该是一个搜索查询字符串。""",
        func=wrapper.run,
        coroutine=wrapper.arun,
    )


def create_places_search_tool() -> BaseTool:
    wrapper = GoogleSerperAPIWrapper(
        gl="cn",
        hl="zh-cn",
        serper_api_key=CONFIG.serper_api_key,
        k=CONFIG.serper_search_max_results,
        type="places",
    )

    return Tool(
        name="places_search",
        description="""用于搜索地点和场所信息。适用于以下场景：
    - 搜索餐厅、咖啡馆、酒吧
    - 查找酒店和住宿
    - 搜索景点和旅游目的地
    - 查找购物中心、超市等服务设施
    - 获取地点的地址、评分、价格范围、营业时间等详细信息
    输入应该是描述地点类型和位置的查询字符串，例如"北京的川菜馆"或"巴黎附近的酒店"。""",
        func=wrapper.run,
        coroutine=wrapper.arun,
    )
