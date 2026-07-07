# 问题与风险记录

## 已知问题

- Windows 终端默认 GBK 编码输出 UTF-8 会乱码/报错;已在 agent.py 中
  对 stdout 与 stderr 都 reconfigure(encoding=utf-8, errors=replace)。
- memory.py 的 token 估算是粗略的(1 token ≈ 3 字符),仅用于触发压缩阈值,
  不做精确计费;若需精确可后续引入 tiktoken 类库。
- 3D demo 当前没有内置真实 glTF 样例模型,尚未做浏览器端真实 WebGL 渲染截图验证;
  已验证前端构建、后端上传/metadata/RAG/SSE 基础链路。
- 3D demo 的 glTF 资源包上传依赖浏览器提交相对路径或 zip 内部路径;
  普通多文件选择若丢失目录结构,复杂 `.gltf` 外部贴图路径仍可能无法解析。

## 已解决的经验(保留备查)

- 上下文压缩会破坏对话结构:仅保留最近工具交互单元、丢掉原始 user 后,
  messages 变成 [system, assistant(tool_calls), tool],GLM 端点会返回
  400 "messages 参数非法"。修复:压缩后若 system 之后第一条不是 user,
  补一条占位 user。教训:压缩不仅要保证 tool_call 配对完整,
  还要保证对话有合理起始。
- `.glb` 上传后前端报 `Invalid typed array length: 4`:实际保存到
  `data/uploads/models/...` 的文件是 0 字节,但后端仍返回 uploaded。
  修复:复制前 seek(0),复制后校验文件非空;GLB 额外校验 magic、版本和声明长度;
  前端上传前也拒绝 0 字节文件,并把 Three.js 底层二进制异常转成可读提示。

## 风险项

- 当前工具能力仅限项目内文件读写与目录列出,复杂任务需要扩展工具集。
- 真实运行依赖 `API_KEY`、`BASE_URL`、`MODEL`,缺失会直接退出。
- `--reflect` 当前基于工具返回文本中的失败标记判断,属于教学用最小实现;
  后续若工具返回结构化 JSON(status/error/data),反思判断会更稳。
- `search_project` 当前是关键词检索,不是语义向量检索;同义词、复杂自然语言
  问题和跨文件综合的召回能力有限。
- 3D demo 的模型 RAG 也是关键词检索,只做领域词/二字片段增强,不是语义检索。
- 3D demo 的 LLM fallback 是可选能力;只有 `.env` 中配置 `API_KEY`、`BASE_URL`、
  `MODEL` 时才会尝试调用,且当前只校验并返回最终命令,未实现真实 LLM token 流式透传。
- 前端生产构建中 Three.js 和 Element-Plus vendor chunk 体积较大;已做基础分包,
  若追求首屏性能,后续应做按需组件导入与 viewer 懒加载。

## 待确认

- 第 4 级框架重写优先选 OpenAI Agents SDK 还是 LangGraph。
