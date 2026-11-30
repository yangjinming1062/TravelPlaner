# 规划模型

`backend.modules.llm.LanguageModel` 使用 OpenAI 兼容 Chat Completions。配置 `llm_base_url`、`llm_api_key` 和 `llm_model` 后，四个规划模式都可以提交结构化请求。模型支持 `tools` 函数调用和 `response_format: json_object`。

1. 规划服务先查询目标地区、地图地点、交通和网页资料。沿途游玩与智能推荐会先让模型从查询到的资料中筛选候选。
2. 模型编排行程时可以补充地图与网页查询。工具调用次数和轮数由 `llm_tool_call_limit`、`llm_tool_rounds` 控制。
3. 后端验证地点编号、时间冲突、跨城耗时、费用依据及各模式的约束。模型可在 `llm_validation_attempts` 范围内根据校验消息修正结果。
4. 任务保存通过校验的行程或可供轮询的失败原因。

工具参数和最终结果都经过 Pydantic 校验。模型只接收与当前任务有关的出行条件、偏好和查询结果。服务调用使用各自的超时，任务总时限可通过 `planning_timeout` 配置。

工具列表和输出约定见 [模型工具指南](llm_tools_guide.md)。
