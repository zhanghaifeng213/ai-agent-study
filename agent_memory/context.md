# 项目上下文

## 技术栈

- Python 3.12(uv 管理虚拟环境与依赖)
- openai SDK 2.42.0(指向智谱 GLM 官方 OpenAI 兼容端点)
- python-dotenv(读取本地 .env)

## 项目结构

- lessons/       第1级:API + 单步 tool calling
- mini_agent/    第2~3级:agent loop + 会话内记忆管理(当前核心)
  - agent.py     最小 agent loop,每轮调模型前压缩上下文
  - tools.py     沙箱文件读写/列目录工具
  - memory.py    第3级记忆:token 估算 + 滑动窗口压缩
- agent_memory/  学习笔记与任务状态
- work/          实验、笔记、临时文件

## 关键约定

- base_url: https://open.bigmodel.cn/api/paas/v4(不带 /coding)
- 默认模型: glm-4-flash
- 默认执行方式: `uv run`
- API key 从 `.env` 读取 `ZHIPU_API_KEY`,不提交真实 key
- memory.py 压缩规则:保留 system 全部 + 最近 keep_recent 个原子单元
  (assistant(tool_calls)+其 tool 结果不可拆分),超预算从最旧非 system 消息丢弃;
  丢失 user 起点时补占位 user,保证对话结构合法。

## 外部依赖

- 智谱 GLM API key(用户自申,放 `.env`)
