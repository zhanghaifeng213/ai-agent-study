# 当前任务进度

## 进行中

- (无)

## 已完成

- 第 1 级:lesson01/lesson02 跑通 API + 单步 tool calling
- 第 2 级:mini_agent/agent.py 最小 agent loop(自主连续调工具)
- 第 3 级(部分):
  - 通用模型配置:mini_agent/config.py 从环境变量读取 API_KEY/BASE_URL/MODEL,
    lessons 与 mini_agent 不再写死具体供应商端点或模型名
  - 会话内记忆/上下文管理(memory.py + --max-context-tokens)
  - 规划(plan→execute):planner.py + agent.py 的 --plan 开关
    执行前先用一次 LLM 调用拆步骤,把计划注入 system prompt 再跑 loop
  - 最小反思/失败重试:reflector.py + agent.py 的 --reflect 开关
    工具失败后追加反思提示,引导模型下一轮分析原因并修正
  - 最小 RAG/本地检索:retriever.py + tools.py 的 search_project 工具
    在项目文本文件中按关键词检索相关片段,返回路径/行号/上下文
  - 第 3 级收尾笔记:work/level3_notes.md
    对比记忆/规划/反思/RAG 分别解决裸 loop 的什么问题

## 下一步候选

- 第 4 级:用框架(OpenAI Agents SDK / LangGraph)重写当前手搓版
- 可选增强:把反思从文本提示升级为更明确的失败策略/重试计数,
  避免模型对同一失败无限重试
- 可选增强:把 RAG 从关键词检索升级为 embedding + 向量库

## 阻塞项

- (无)
