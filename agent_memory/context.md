# 项目上下文

## 技术栈

- Python 3.12(uv 管理虚拟环境与依赖)
- openai SDK 2.42.0(连接 OpenAI 兼容模型端点)
- python-dotenv(读取本地 .env)
- FastAPI + Uvicorn(后端接口层)
- Vue 3 + Vite + Element-Plus + Three.js(前端 3D 模型上传与展示)

## 项目结构

- lessons/       第1级:API + 单步 tool calling
- mini_agent/    第2~3级:agent loop + 记忆 + 规划 + 反思 + RAG(当前核心)
  - agent.py     agent loop;支持 --dry-run/--plan/--reflect/--max-context-tokens
  - config.py    通用模型配置;从环境变量读取 API_KEY/BASE_URL/MODEL
  - tools.py     沙箱文件读写/列目录工具
  - memory.py    token 估算 + 滑动窗口压缩(会话内记忆)
  - planner.py   规划:一次 LLM 调用拆步骤,JSON object 模式
  - reflector.py 反思:识别工具失败,给下一轮追加失败分析/修正提示
  - retriever.py RAG:无依赖关键词检索,返回路径/行号/上下文片段
- backend/       FastAPI 接口层;保留 mini_agent/ 为 Agent 学习内核,不迁入 backend
  - main.py      /api/health、模型上传/列表/文件、metadata、RAG 搜索、SSE 对话
  - storage.py   本地文件 + JSON 存储;支持 .glb、.gltf、资源文件与 zip
  - rag.py       基于模型 metadata 生成关键词 chunk 并检索
  - commands.py  规则解析 3D 控制命令:旋转/缩放/平移/动画/相机
  - agent_service.py 可选 LLM fallback;读取 API_KEY/BASE_URL/MODEL,失败时退回本地逻辑
- frontend/      Vue3 + Vite + Element-Plus 前端
  - src/components/ModelViewer.vue Three.js glTF viewer;使用 GLTFLoader、DRACOLoader、
    KTX2Loader、MeshoptDecoder、OrbitControls、AnimationMixer
  - src/App.vue  上传、metadata 入库、SSE 对话与命令执行 UI
- data/          本地运行数据说明;实际上传文件、metadata JSON、RAG 索引被 .gitignore 忽略
- agent_memory/  学习笔记与任务状态
- work/          实验、笔记、临时文件

## 关键约定

- 默认执行方式: `uv run`
- 模型服务配置从 `.env` 读取 `API_KEY`、`BASE_URL`、`MODEL`;
  不提交真实 key,不在代码中绑定具体供应商或模型。
- memory.py:保留 system 全部 + 最近 keep_recent 个原子单元
  (assistant(tool_calls)+其 tool 结果不可拆分),超预算丢弃旧消息;
  丢失 user 起点时补占位 user 保证结构合法。
- planner.py:用 response_format=json_object 产出 {"steps":[...]},
  不走 tool calling(规划是"产出思考"而非"触发动作")。
- reflector.py:不做复杂状态机,只在 `--reflect` 开启时识别工具失败
  (文件/目录不存在、拒绝访问、未知工具、参数解析错误等),然后追加 user
  反思提示,要求模型分析原因、调整参数或说明限制。
- retriever.py:当前是教学用最小 RAG,不接 embedding/向量库;`search_project`
  扫描项目内常见文本文件,跳过 `.git`/`.venv`/`.env`/`uv.lock`,按关键词
  命中返回证据片段。
- 3D demo 后端默认启动命令:
  `uv run uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000`
- 3D demo 前端默认启动命令:
  `cd frontend && npm install && npm run dev`
- 3D demo 模型格式仅支持 glTF 2.0 体系: `.glb`、`.gltf`、`.bin`、常见贴图、
  `.ktx2`、`.basis`、`.zip`;不支持 OBJ/FBX/STL。
- 3D demo 第一版使用本地文件 + JSON + 关键词 RAG,不接数据库、对象存储或向量库。

## 外部依赖

- OpenAI 兼容模型服务的 API key、base_url 与 model(用户自配,放 `.env`)
- 前端依赖通过 `frontend/package.json` 管理;Three.js 类型依赖 `@types/three`。

## 长期目标(用户)

- 做"基于大语言模型的自然语言驱动三维动画交互系统"demo
- agent 内核(本项目)是其后端大脑;另需补 FastAPI 接口层 + Three.js 前端
