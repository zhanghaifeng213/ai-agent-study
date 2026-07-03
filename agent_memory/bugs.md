# 问题与风险记录

## 已知问题

- Windows 终端默认 GBK 编码输出 UTF-8 会乱码/报错;已在 agent.py 中
  对 stdout 与 stderr 都 reconfigure(encoding=utf-8, errors=replace)。
- memory.py 的 token 估算是粗略的(1 token ≈ 3 字符),仅用于触发压缩阈值,
  不做精确计费;若需精确可后续引入 tiktoken 类库。

## 已解决的经验(保留备查)

- 上下文压缩会破坏对话结构:仅保留最近工具交互单元、丢掉原始 user 后,
  messages 变成 [system, assistant(tool_calls), tool],GLM 端点会返回
  400 "messages 参数非法"。修复:压缩后若 system 之后第一条不是 user,
  补一条占位 user。教训:压缩不仅要保证 tool_call 配对完整,
  还要保证对话有合理起始。

## 风险项

- 当前工具能力仅限项目内文件读写与目录列出,复杂任务需要扩展工具集。
- 真实运行依赖 `API_KEY`、`BASE_URL`、`MODEL`,缺失会直接退出。
- `--reflect` 当前基于工具返回文本中的失败标记判断,属于教学用最小实现;
  后续若工具返回结构化 JSON(status/error/data),反思判断会更稳。
- `search_project` 当前是关键词检索,不是语义向量检索;同义词、复杂自然语言
  问题和跨文件综合的召回能力有限。

## 待确认

- 第 4 级框架重写优先选 OpenAI Agents SDK 还是 LangGraph。
