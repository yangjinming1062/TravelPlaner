#!/usr/bin/env python3
"""
LLMClient 功能测试脚本

测试功能包括：
1. 非流式响应
2. 流式响应
3. 结构化输出
4. 连续对话
5. 对话压缩
6. 工具调用
7. 错误处理
8. 系统状态监控
"""
import asyncio
import time

from modules.llm import LLMClient
from modules.llm import RequestConfig
from pydantic import BaseModel
from pydantic import Field
from utils import get_logger

# 配置日志
logger = get_logger(filename="test_llm")


# 定义一个 Pydantic 模型用于结构化输出测试，使其自包含
class PlanningSingleResultSchema(BaseModel):
    plan_title: str = Field(..., description="旅行计划的标题")
    destination_city: str = Field(..., description="目的地城市")
    plan_days: int = Field(..., description="计划天数")
    activities: list[str] = Field(..., description="活动列表")


class TestLLMClient:
    """LLMClient 测试类"""

    def __init__(self):
        """初始化测试环境"""
        self.logger = logger
        self.test_results = {"passed": 0, "failed": 0, "errors": []}
        self.config = RequestConfig(
            max_concurrent_requests=3,
            enable_auto_retry=True,
            max_retry_attempts=2,
            default_timeout=60.0,
        )
        self.client = LLMClient(
            system_prompt="你是一个有用的AI助手，专门帮助用户解答问题和提供建议。", request_config=self.config, logger=self.logger
        )
        self.logger.info("🚀 LLMClient 测试环境初始化完成")

    def log_test_result(self, test_name: str, success: bool, details: str = ""):
        """记录测试结果"""
        if success:
            self.test_results["passed"] += 1
            self.logger.info(f"✅ {test_name}: 通过 {details}")
        else:
            self.test_results["failed"] += 1
            error_msg = f"❌ {test_name}: 失败 {details}"
            self.logger.error(error_msg)
            self.test_results["errors"].append(error_msg)

    async def test_basic_chat(self):
        """测试基本的非流式对话"""
        self.logger.info("\n🔍 测试 1: 基本非流式对话")
        try:
            response = await self.client.chat(user_prompt="请简单介绍一下北京的三个著名景点")
            success = hasattr(response, "content") and len(response.content) > 20
            if success:
                self.log_test_result("基本非流式对话", True, f"响应长度: {len(response.content)} 字符")
                self.logger.info(f"📝 响应内容: {response.content}")
            else:
                self.log_test_result("基本非流式对话", False, "响应格式或内容异常")
        except Exception as e:
            self.log_test_result("基本非流式对话", False, f"异常: {str(e)}")

    async def test_streaming_chat(self):
        """测试流式对话"""
        self.logger.info("\n🔍 测试 2: 流式对话")
        try:
            response_generator = await self.client.chat(user_prompt="请讲一个简短的童话故事", stream=True)
            chunks = [chunk.content async for chunk in response_generator if hasattr(chunk, "content")]
            full_content = "".join(chunks)
            success = len(chunks) > 1 and len(full_content) > 20
            if success:
                self.log_test_result("流式对话", True, f"收到 {len(chunks)} 个块，总长度: {len(full_content)} 字符")
                self.logger.info(f"📝 流式内容: {full_content}")
            else:
                self.log_test_result("流式对话", False, "块数量不足或内容过短")
        except Exception as e:
            self.log_test_result("流式对话", False, f"异常: {str(e)}")

    async def test_structured_output(self):
        """测试结构化输出"""
        self.logger.info("\n🔍 测试 3: 结构化输出")
        try:
            response = await self.client.chat(
                user_prompt="请推荐一个适合春季旅行的国内城市, 比如杭州",
                response_format=PlanningSingleResultSchema,
            )
            success = isinstance(response, PlanningSingleResultSchema)
            if success:
                self.log_test_result("结构化输出(Pydantic)", True, f"标题: {response.plan_title}")
                self.logger.info(f"📝 结构化响应: {response.model_dump()}")
            else:
                self.log_test_result("结构化输出(Pydantic)", False, f"响应类型: {type(response)}")
        except Exception as e:
            self.log_test_result("结构化输出(Pydantic)", False, f"异常: {str(e)}")

    async def test_continuous_conversation(self):
        """测试连续对话能力"""
        self.logger.info("\n🔍 测试 4: 连续对话")
        try:
            response1 = await self.client.chat(user_prompt="我正在计划一次北京旅行，你有什么建议吗？")
            self.logger.info(f"📝 连续对话响应1: {response1.content=}")
            response2 = await self.client.chat(user_prompt="那住宿方面有什么推荐吗？")
            self.logger.info(f"📝 连续对话响应2: {response2.content=}")
            response3 = await self.client.chat(user_prompt="预算大概需要多少？")
            self.logger.info(f"📝 连续对话响应3: {response3.content=}")
            context_related = ("北京" in response2.content or "住宿" in response2.content) and (
                "预算" in response3.content or "费用" in response3.content or "钱" in response3.content
            )
            success = hasattr(response2, "content") and hasattr(response3, "content") and context_related
            if success:
                self.log_test_result("连续对话", True, "三轮对话都有合理响应且保持上下文")
            else:
                self.log_test_result("连续对话", False, "对话缺乏上下文连贯性")
        except Exception as e:
            self.log_test_result("连续对话", False, f"异常: {str(e)}")

    async def test_conversation_compression(self):
        """测试对话压缩功能"""
        self.logger.info("\n🔍 测试 5: 对话压缩")
        try:
            # 使用一个独立的、小容量历史的客户端来稳定触发压缩
            comp_client = LLMClient(system_prompt="You are a history book.", max_history_size=6)
            for i in range(5):
                await comp_client.chat(user_prompt=f"这是第 {i+1} 个问题。")

            compression_stats = comp_client.metrics.get_all_metrics().get("chat_compression", {})
            total_compressions = compression_stats.get("total_compressions", 0)
            success = total_compressions > 0
            if success:
                self.log_test_result("对话压缩", True, f"检测到压缩次数: {total_compressions}")
            else:
                self.log_test_result("对话压缩", False, "未检测到压缩尝试")
        except Exception as e:
            self.log_test_result("对话压缩", False, f"异常: {str(e)}")

    async def test_tool_calling(self):
        """测试工具调用"""
        self.logger.info("\n🔍 测试 6: 工具调用")
        try:
            # 1. 获取工具并绑定到模型
            travel_tools = self.client.tool_manager.get_toolset("travel_planning")
            self.client.add_tools(travel_tools)
            self.logger.info(f"已为测试客户端绑定 {len(travel_tools)} 个工具。")

            # 2. 发起对话
            response = await self.client.chat(user_prompt="查询北京市今天的天气")

            # 3. 清理工具，避免影响其他测试
            self.client.clear_tools()

            # 4. 验证结果
            success = hasattr(response, "content") and ("天气" in response.content or "temperature" in response.content)
            if success:
                self.log_test_result("工具调用", True, f"响应片段: {response.content[:100]}...")
            else:
                self.log_test_result("工具调用", False, f"响应内容不符合预期, 响应: {response.content}")
        except Exception as e:
            self.log_test_result("工具调用", False, f"异常: {str(e)}")

    async def test_error_handling(self):
        """测试错误处理"""
        self.logger.info("\n🔍 测试 7: 错误处理")
        try:
            # 测试互斥参数
            try:
                await self.client.chat(user_prompt=None, tool_results=None)
                self.log_test_result("错误处理(无效输入)", False, "应该抛出ValueError但没有")
            except ValueError:
                self.log_test_result("错误处理(无效输入)", True, "正确处理了 user_prompt 和 tool_results 都为 None 的情况")

            try:
                await self.client.chat(user_prompt="hi", tool_results=[{"id": "1", "content": "res"}])
                self.log_test_result("错误处理(无效输入)", False, "应该抛出ValueError但没有")
            except ValueError:
                self.log_test_result("错误处理(无效输入)", True, "正确处理了 user_prompt 和 tool_results 同时提供的情况")
        except Exception as e:
            self.log_test_result("错误处理", False, f"测试时发生意外异常: {e}")

    async def test_system_monitoring(self):
        """测试系统状态监控"""
        self.logger.info("\n🔍 测试 8: 系统状态监控")
        try:
            status = self.client.get_system_status()
            required_keys = ["current_model", "tools_count", "metrics", "queue_info"]
            has_required_keys = all(key in status for key in required_keys)
            success = has_required_keys and isinstance(status.get("metrics"), dict)
            if success:
                self.log_test_result("系统状态监控", True, "状态信息结构完整")
                self.logger.info(f"📊 系统状态摘要: {status.get('summary')}")
            else:
                self.log_test_result("系统状态监控", False, "状态信息不完整")
        except Exception as e:
            self.log_test_result("系统状态监控", False, f"异常: {str(e)}")

    def print_test_summary(self):
        """打印测试总结"""
        total = self.test_results["passed"] + self.test_results["failed"]
        success_rate = (self.test_results["passed"] / total * 100) if total > 0 else 0
        print("\n" + "=" * 60)
        print("🎯 LLMClient 测试总结报告")
        print("=" * 60)
        print(f"📊 总测试数: {total}")
        print(f"✅ 通过: {self.test_results['passed']}")
        print(f"❌ 失败: {self.test_results['failed']}")
        print(f"📈 成功率: {success_rate:.1f}%")
        if self.test_results["errors"]:
            print("\n❌ 失败详情:")
            for error in self.test_results["errors"]:
                print(f"  - {error}")
        print("\n" + "=" * 60)

    async def run_all_tests(self):
        """运行所有测试"""
        self.logger.info("🚀 开始 LLMClient 全面功能测试")
        print("🔍 LLMClient 功能测试开始...")
        test_functions = [
            self.test_basic_chat,
            self.test_streaming_chat,
            self.test_structured_output,
            self.test_continuous_conversation,
            self.test_conversation_compression,
            self.test_tool_calling,
            self.test_error_handling,
            self.test_system_monitoring,
        ]
        start_time = time.time()
        for test_func in test_functions:
            try:
                await test_func()
            except Exception as e:
                self.logger.error(f"测试函数 {test_func.__name__} 执行失败: {e}", exc_info=True)
            await asyncio.sleep(1)

        total_time = time.time() - start_time
        self.logger.info(f"🏁 测试完成，总耗时: {total_time:.2f} 秒")
        self.print_test_summary()


async def main():
    """主函数"""
    tester = TestLLMClient()
    await tester.run_all_tests()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️  测试被用户中断")
    except Exception as e:
        print(f"\n❌ 测试执行失败: {e}")
        import traceback

        traceback.print_exc()
