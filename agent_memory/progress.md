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
- 3D 模型上传 + Agent/RAG demo 第一版:
  - backend/:FastAPI 接口层,支持模型上传、列表、文件访问、metadata 保存、
    关键词 RAG 搜索、SSE 对话
  - frontend/:Vue3 + Vite + Element-Plus 前端,支持模型上传、Three.js glTF 展示、
    metadata 提取、对话控制
  - ModelViewer.vue:参考 three-gltf-viewer 核心能力重写,接入 GLTFLoader、
    DRACOLoader、KTX2Loader、MeshoptDecoder、OrbitControls、AnimationMixer、
    资源释放和基础命令过渡
  - 后端 3D 控制命令 schema 校验:合法命令下发,非法命令过滤
  - RAG:由模型 metadata 生成 manifest/scene/animations/cameras/stats chunk,
    支持中文领域词检索
  - 对话:简单控制指令规则解析优先;未命中时可在配置模型环境变量后走 LLM fallback
- 3D 模型上传问题修复:
  - 修复 `.glb` 上传后保存为 0 字节仍被登记为 uploaded 的问题
  - 后端上传前重置 UploadFile 文件指针,保存后校验非空、GLB magic、glTF 2.0 版本、
    GLB 声明长度与实际长度
  - 前端上传前校验空文件和不支持扩展名,GLTFLoader 底层二进制错误转为可读提示
- 3D 前端页面样式优化:
  - 全局 body/#app 固定 100% 高度并隐藏溢出
  - App.vue 改为 100dvh 固定视口布局,左侧 viewer + 右侧三段面板不再产生页面滚动条
  - 右侧聊天区只展示最近 4 条消息,隐藏溢出而不显示滚动条
  - 移除 ModelViewer 的固定最小高度,避免撑开页面
- 3D 前端右侧布局优化:
  - 右侧列宽增加到 430~480px
  - 压缩上传区与资料区高度,Agent 对话控制卡片占用剩余主空间
  - 对话输入框调整为 3 行,按钮和消息区域完整显示
- 3D 前端对话区交互优化:
  - 去掉右侧可见的"模型资料"展示模块,保留上传后 metadata 提取与入库,
    不影响 RAG 资料生成
  - 右侧布局改为上传区 + Agent 对话区,上传区按内容高度显示,
    Agent 对话卡片占满剩余高度
  - 对话输入框按 Enter 直接发送消息,Shift+Enter 仍可换行

## 下一步候选

- 3D demo 增强:引入真实样例模型与端到端浏览器自动化测试,覆盖上传后渲染与命令执行
- 3D demo 增强:把 LLM fallback 改为真实流式模型 token,并增加会话历史
- 3D demo 增强:关键词 RAG 升级为 embedding + 向量库
- 第 4 级:用框架(OpenAI Agents SDK / LangGraph)重写当前手搓版
- 可选增强:把反思从文本提示升级为更明确的失败策略/重试计数,
  避免模型对同一失败无限重试
- 可选增强:把 RAG 从关键词检索升级为 embedding + 向量库

## 阻塞项

- (无)
