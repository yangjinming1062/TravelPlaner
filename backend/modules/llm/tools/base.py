import asyncio
from typing import Any

from langchain.tools import BaseTool
from utils import get_logger


class CustomToolBase(BaseTool):
    """所有自定义工具的基类，封装通用逻辑"""

    logger: Any = None
    name: str = "custom_tool"

    def __init__(self, logger_name: str = "tools"):
        super().__init__()
        if not self.logger:
            self.logger = get_logger(logger_name)

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """
        为所有子类提供一个默认的同步执行入口。
        它会创建一个新的事件循环来运行异步的 _arun 方法。
        这满足了 BaseTool 的抽象契约。
        """
        return asyncio.run(self._arun(*args, **kwargs))

    async def close(self):
        """
        关闭工具，释放资源。
        默认实现为空，需要释放资源的子类应重写此方法。
        """
        pass
