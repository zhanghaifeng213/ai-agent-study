# AI Agent 学习项目

从零手搓 AI Agent 的学习仓库。核心目标:**亲手写通 agent 的核心 while 循环**。
打通它之后,所有框架对你来说都只是"对这个内核的不同封装"。

## 技术栈

- Python 3.12+(uv 管理)
- `openai` SDK(连接 OpenAI 兼容模型端点)
- `python-dotenv`(读取本地 `.env`)

## 准备:配置模型服务

1. 准备一个兼容 OpenAI Chat Completions 的模型服务。
2. 复制 `.env.example` 为 `.env`,填入 API key、端点和模型名:
   ```
   cp .env.example .env
   # 然后编辑 .env:
   # API_KEY=...
   # BASE_URL=...
   # MODEL=...
   ```

## 目录结构

```
ai-agent-study/
  lessons/          # 第1级:打地基(API + tool calling)
  mini_agent/       # 第2级:手搓最小 agent loop(项目核心)
  agent_memory/     # 学习笔记与进度
  work/             # 实验、笔记、临时文件
  outputs/          # 第5级之后的可交付成品
```

## 学习路线(五级阶梯)

### 第 1 级 · 地基

跑通 LLM API 与单步 tool calling。

```bash
uv run lessons/lesson01_hello_chat.py
uv run lessons/lesson02_tool_call.py
```

### 第 2 级 · 手搓最小 agent loop(核心)

agent 自主连续调用工具完成任务。

```bash
uv run mini_agent/agent.py
uv run mini_agent/agent.py --plan "先列目录再总结 README"
uv run mini_agent/agent.py --reflect "读取一个不存在的文件,然后尝试自行修正"
uv run mini_agent/agent.py "检索项目里关于 agent loop 的内容,并总结证据"
```

### 第 3~5 级(后续迭代)

- 第 3 级:记忆 / 规划 / 反思 / RAG(当前已实现会话内记忆、规划、最小反思、最小本地检索)
  - 收尾笔记: [work/level3_notes.md](work/level3_notes.md)
- 第 4 级:用框架(OpenAI Agents SDK / LangGraph)重写
- 第 5 级:做一个你自己会真实使用的 agent

## 每级完成判定

| 级别 | 完成判定 |
|------|---------|
| 第1级 | 不用框架,跑通"调用工具→拿到结果→自然语言回答"闭环 |
| 第2级 | agent 能自主连续多步调用工具完成任务,无需手动接力 |
| 第3级 | 能说清记忆/规划/反思/RAG 各自解决裸 loop 的什么问题 |
| 第4级 | 能说出手搓版与框架版的取舍 |
| 第5级 | 你真的在用它 |

贯穿信念:**动手 > 理论,最小可跑 > 完美设计,真实项目 > 教程练习。**
