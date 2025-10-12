import asyncio
from typing import Any

from langchain.tools import BaseTool
from utils import get_logger


class CustomToolBase(BaseTool):
    """所有自定义工具的基类，封装通用逻辑"""

    logger: Any = None
    name: str = "custom_tool"  # 为基类提供一个默认名称

    def __init__(self, logger_name: str = "tools"):
        super().__init__()
        if not self.logger:
            self.logger = get_logger(logger_name)

    async def close(self):
        """
        关闭工具，释放资源。
        默认实现为空，需要释放资源的子类应重写此方法。
        """
        pass
