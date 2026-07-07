# AI Agent 学习项目

从零手搓 AI Agent 的学习仓库。核心目标:**亲手写通 agent 的核心 while 循环**。
打通它之后,所有框架对你来说都只是"对这个内核的不同封装"。

## 技术栈

- Python 3.12+(uv 管理)
- `openai` SDK(连接 OpenAI 兼容模型端点)
- `python-dotenv`(读取本地 `.env`)
- FastAPI + Uvicorn(3D 模型上传、RAG 与 Agent 对话接口)
- Vue 3 + Vite + Element-Plus + Three.js(3D 模型展示与交互控制)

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
  backend/          # FastAPI 接口层:模型上传、metadata、RAG、SSE 对话
  frontend/         # Vue3 3D 模型上传与展示界面
  data/             # 本地运行数据说明;上传文件和生成索引不提交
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

## 3D 模型上传 + Agent/RAG Demo

当前仓库已新增一个前后端分离 demo，用于验证“自然语言驱动三维模型交互”的主链路:

1. 前端上传 `.glb` 或 `.gltf` 资源包。
2. 后端保存到 `data/uploads/models/{model_id}/`。
3. 前端用 Three.js 加载模型并提取节点、网格、材质、动画、相机、包围盒和统计信息。
4. 后端保存 metadata JSON，并生成关键词 RAG chunk。
5. 用户通过 SSE 对话接口发送自然语言指令。
6. 后端返回文本 token，并在最终返回结构化 3D 控制命令。
7. 前端执行旋转、缩放、平移、播放/暂停/停止动画、相机适配等动作。

启动后端:

```bash
uv run uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

后端检查地址:

- http://127.0.0.1:8000/api/health
- http://127.0.0.1:8000/docs

启动前端:

```bash
cd frontend
npm install
npm run dev
```

前端默认地址: http://127.0.0.1:5173

常用测试指令:

```text
把模型绕 Y 轴旋转 45 度。
放大到 1.5 倍。
向左移动一点。
播放第一个动画。
暂停动画。
根据这个模型的信息，它有哪些动画？
```

说明:

- 模型格式限定为 glTF 2.0 体系: `.glb`、`.gltf` 及其 `.bin`、贴图等外部资源;不支持 OBJ/FBX/STL。
- 第一版存储使用本地文件 + JSON，不接数据库、对象存储或向量库。
- RAG 第一版是关键词检索;复杂语义检索可后续升级为 embedding + 向量库。
- 简单控制指令优先走规则解析;若 `.env` 配置了 `API_KEY`、`BASE_URL`、`MODEL`，复杂问题可尝试走 OpenAI 兼容 LLM fallback。

## 每级完成判定

| 级别 | 完成判定 |
|------|---------|
| 第1级 | 不用框架,跑通"调用工具→拿到结果→自然语言回答"闭环 |
| 第2级 | agent 能自主连续多步调用工具完成任务,无需手动接力 |
| 第3级 | 能说清记忆/规划/反思/RAG 各自解决裸 loop 的什么问题 |
| 第4级 | 能说出手搓版与框架版的取舍 |
| 第5级 | 你真的在用它 |

贯穿信念:**动手 > 理论,最小可跑 > 完美设计,真实项目 > 教程练习。**
