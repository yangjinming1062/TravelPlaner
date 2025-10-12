import json
import time
from collections.abc import AsyncGenerator
from typing import Any

from config import CONFIG
from langchain.tools import BaseTool
from langchain_core.messages import AIMessage
from langchain_core.messages import HumanMessage
from langchain_core.messages import SystemMessage
from langchain_core.messages import ToolMessage
from pydantic import BaseModel
from utils import *

from .core import *
from .enums import *
from .exceptions import *
from .schemas import *


class LLMClient:
    """
    LangChain模型适配器，支持工具调用和结果解析
    """

    def __init__(
        self,
        system_prompt: str = "",
        model_name: str = CONFIG.llm_model,
        temperature: float = CONFIG.llm_temperature,
        logger=None,
        max_history_size: int = 1000,
        request_config: RequestConfig | None = None,
    ) -> None:
        """
        初始化客户端

        Args:
            system_prompt: 系统提示词
            logger: 日志记录器（可选，默认自动创建）
            max_history_size: 历史消息最大数量
            request_config: RequestManager 统一配置（包含模型、重试、并发等所有配置）
        """
        self.system_prompt = system_prompt
        self.logger = logger or get_logger("llm")
        self.metrics = MetricsCollector(self.logger)
        self.request_config = request_config or RequestConfig()
        self.model_name = model_name
        self.temperature = temperature
        self.request_manager = RequestManager(self.logger, self.metrics, self.request_config)
        self.history_manager = HistoryManager(self.logger, self.metrics, max_history_size=max_history_size, enable_validation=True, auto_cleanup=True)
        self.tool_manager = ToolManager(self.logger, self.metrics)
        self.chat_compressor = ChatCompressor(self.logger, self.metrics)
        self.model = create_llm_model(self.model_name, temperature=self.temperature)
        self._tool_count = 0
        if self.system_prompt:
            system_msg = SystemMessage(content=self.system_prompt)
            self.history_manager.add_message(system_msg, MessageMetadata(timestamp=time.time(), model_name="system"))

    # region 工具管理

    def add_tools(self, tools: list[BaseTool]) -> None:
        """
        添加工具到模型

        Args:
            tools: 工具列表
        """
        self.model = self.model.bind_tools(tools)
        self._tool_count = len(tools)
        self.logger.debug(f"已为模型绑定 {len(tools)} 个工具")

    def clear_tools(self) -> None:
        """清空所有工具"""
        self.model = create_llm_model(self.model_name, temperature=self.temperature)
        self.logger.debug(f"已清空所有工具并重置了模型。")

    # endregion

    # region 历史记录

    def get_history(self, mode: HistoryMode = HistoryMode.CURATED, limit: int | None = None, include_metadata: bool = False):
        """获取对话历史记录"""
        return self.history_manager.get_history(mode=mode, limit=limit, include_metadata=include_metadata)

    def clear_history(self, keep_system_messages: bool = True):
        """清空历史记录"""
        self.history_manager.clear_history(keep_system_messages)
        self.logger.debug("历史记录已清空")

    # endregion

    # region 核心交互

    async def _try_compress_messages(self, messages: list) -> list | None:
        """尝试压缩消息，成功返回压缩后的消息，失败返回None"""
        try:
            self.logger.info("触发聊天压缩：Token数量超过阈值")
            compression_result = await self.chat_compressor.compress_messages(messages, self.model_name)
            self.metrics.increment_metric("chat_compression", "total_compressions")

            if compression_result.status == CompressionStatus.COMPRESSED:
                self.metrics.increment_metric("chat_compression", "successful_compressions")
                self.metrics.update_metric(
                    "chat_compression",
                    "total_tokens_saved",
                    compression_result.original_token_count - compression_result.compressed_token_count,
                )
                self.logger.debug(f"聊天压缩成功: {compression_result.original_message_count}条→{compression_result.compressed_message_count}条消息")
                # 🔥 更新历史记录，避免重复压缩
                self.history_manager.replace_with_compressed_messages(compression_result.compressed_messages)
                return compression_result.compressed_messages
            else:
                self.metrics.increment_metric("chat_compression", "failed_compressions")
                self.logger.warning(f"聊天压缩失败: {compression_result.error_message}")
                return None
        except Exception as e:
            self.metrics.increment_metric("chat_compression", "failed_compressions")
            self.logger.error(f"聊天压缩异常: {e}")
            return None

    async def _create_messages(self, user_prompt: str | None = None, use_history: bool = True):
        """创建消息列表（集成智能压缩）"""
        messages = []

        if use_history:
            if context_messages := self.history_manager.get_history(mode=HistoryMode.CURATED, include_metadata=False):
                if self.chat_compressor.should_compress(context_messages):
                    compressed_messages = await self._try_compress_messages(context_messages)
                    if compressed_messages is not None:
                        messages.extend(compressed_messages)
                    else:
                        # 压缩失败或未压缩，使用原始消息的截断版本
                        messages.extend(context_messages[-20:])
                else:
                    # 不需要压缩，使用原始消息
                    messages.extend(context_messages)
        else:
            # 传统方式：只添加系统提示
            if self.system_prompt:
                messages.append(SystemMessage(content=self.system_prompt))

        # 只有在提供了 user_prompt 时才添加 HumanMessage
        if user_prompt:
            user_message = HumanMessage(content=user_prompt)
            messages.append(user_message)

        return messages

    def _create_response_message(self, response: Any, response_format: Any) -> AIMessage:
        """根据模型响应创建用于历史记录的AIMessage"""
        if response_format and not isinstance(response, AIMessage):
            if hasattr(response, "model_dump"):
                content_str = json.dumps(response.model_dump(), ensure_ascii=False, indent=2)
            elif isinstance(response, dict):
                content_str = json.dumps(response, ensure_ascii=False, indent=2)
            else:
                content_str = str(response)
            return AIMessage(content=f"[结构化输出]\n{content_str}")

        return response if isinstance(response, AIMessage) else AIMessage(content=str(response))

    def _save_ai_response(self, response: Any, response_format: Any, processing_time: float):
        """Saves the AI's response message and metadata to the history."""
        response_message = self._create_response_message(response, response_format)
        metadata = MessageMetadata(timestamp=time.time(), model_name=self.model_name, processing_time=processing_time)

        if response_format and not isinstance(response, AIMessage):
            metadata.additional_data = {
                "structured_output": True,
                "original_format": str(type(response).__name__),
            }
        elif hasattr(response, "tool_calls") and response.tool_calls:
            metadata.additional_data = {"has_tool_calls": True}

        self.history_manager.add_message(response_message, metadata)

    async def chat(
        self,
        user_prompt: str | None = None,
        tool_results: list[dict] | None = None,
        config: dict = None,
        save_history: bool = True,
        stream: bool = False,
        auto_handle_tool_calls: bool = True,
        response_format: dict | type[BaseModel] | None = None,
        **kwargs,
    ) -> AIMessage | AsyncGenerator | dict | BaseModel:
        """
        统一的聊天方法 - 支持自动工具调用循环。
        """
        # 验证 user_prompt 和 tool_results 的互斥性
        if not ((user_prompt is not None) ^ (tool_results is not None)):
            raise ValueError("必须提供 user_prompt 或 tool_results 中的一个，且只能提供一个")

        if stream and save_history:
            self.logger.warning(
                "流式调用中 save_history=True 时，AI的最终响应不会被自动保存。请在消费完流后，手动将完整的 AIMessage 添加到 history_manager 中。"
            )

        start_time = time.time()
        # create_messages 已经处理了system_prompt和历史记录
        messages = await self._create_messages(user_prompt)
        self.metrics.increment_metric("global_metrics", "total_chat_requests")

        # 将当前用户消息添加到历史记录
        if save_history and user_prompt:
            user_message = HumanMessage(content=user_prompt)
            self.history_manager.add_message(user_message, MessageMetadata(timestamp=start_time))

        # 如果手动传入工具结果，将其添加到消息列表和历史记录中
        if tool_results:
            for res in tool_results:
                tool_message = ToolMessage(content=res.get("content", ""), tool_call_id=res["id"])
                messages.append(tool_message)
                if save_history:
                    self.history_manager.add_message(tool_message, MessageMetadata(timestamp=time.time(), model_name="tool_executor"))

        try:
            # 确定是否可以自动处理工具调用
            can_auto_handle_tools = auto_handle_tool_calls and not stream and not response_format and not tool_results

            while True:
                self.logger.debug(f"开始执行聊天请求: stream={stream}, response_format={response_format is not None}")
                self.logger.debug(f"消息数量: {len(messages)}, 模型: {self.model_name}")
                # 确定模型调用方式
                model_to_call = self.model.with_structured_output(response_format) if response_format else self.model
                call_start_time = time.time()
                # 根据是否流式，选择不同的调用方法和元数据
                request_method = model_to_call.astream if stream else model_to_call.invoke
                metadata_type = "stream" if stream else "standard"
                response = await self.request_manager.request(
                    lambda: request_method(messages, config or {}),
                    priority=kwargs.get("priority", RequestPriority.NORMAL),
                    timeout=kwargs.get("timeout", 60.0),
                    metadata={"type": metadata_type, "user_prompt": user_prompt},
                )

                # 流式调用直接返回，不进入工具循环
                if stream:
                    break

                if response is None:
                    raise ValueError("模型返回了None响应，可能是API调用失败")

                # 将模型响应保存到历史记录
                if save_history:
                    self._save_ai_response(response, response_format, time.time() - call_start_time)

                # 检查并处理工具调用
                has_tool_calls = isinstance(response, AIMessage) and response.tool_calls
                if can_auto_handle_tools and has_tool_calls:
                    self.logger.info(f"检测到并自动处理工具调用: {len(response.tool_calls)}个")
                    messages.append(response)  # 将模型的工具调用请求添加到下一轮输入

                    tool_call_results = await self.tool_manager.execute_tool_calls(response.tool_calls)

                    for res in tool_call_results:
                        tool_message = ToolMessage(content=str(res.get("result", "")), tool_call_id=res["id"])
                        messages.append(tool_message)
                        if save_history:
                            self.history_manager.add_message(tool_message, MessageMetadata(timestamp=time.time(), model_name="tool_executor"))
                    # 继续循环，将工具结果反馈给模型
                    continue
                else:
                    # 如果没有工具调用或不自动处理，则退出循环
                    break

            # 处理最终响应
            processing_time = time.time() - start_time
            self.metrics.increment_metric("global_metrics", "total_successful_chats")
            # 更新平均响应时间
            total = self.metrics.global_metrics.get("total_successful_chats", 1)
            current_avg = self.metrics.global_metrics.get("average_response_time", 0.0)
            new_avg = (current_avg * (total - 1) + processing_time) / total
            self.metrics.update_metric("global_metrics", "average_response_time", new_avg)

            self.logger.debug(f"聊天请求完成，处理时间: {processing_time:.2f}秒")
            return response

        except Exception as e:
            self.logger.exception(f"聊天请求失败: {e}")
            self.metrics.increment_metric("global_metrics", "total_failed_chats")
            if save_history:
                error_metadata = MessageMetadata(
                    timestamp=time.time(),
                    error_info={"error": str(e), "error_type": str(type(e))},
                    validation_status="invalid",
                )
                error_message = AIMessage(content=f"[ERROR: {e}]")
                self.history_manager.add_message(error_message, error_metadata)
            raise

    # endregion

    def get_system_status(self) -> dict[str, Any]:
        """获取系统整体状态信息"""
        return {
            "current_model": self.model_name,
            "tools_count": self._tool_count,
            "system_prompt_length": len(self.system_prompt) if self.system_prompt else 0,
            "metrics": self.metrics.get_all_metrics(),
            "summary": self.metrics.get_summary(),
            "queue_info": self.request_manager.get_queue_info(),
        }


__all__ = ["LLMClient", "RequestConfig"]
