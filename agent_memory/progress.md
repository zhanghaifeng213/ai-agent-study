# 当前任务进度

## 进行中

- (无)

## 已完成

- 第 1 级:lesson01/lesson02 跑通 API + 单步 tool calling
- 第 2 级:mini_agent/agent.py 最小 agent loop(自主连续调工具)
- 第 3 级(部分):会话内记忆/上下文管理
  - 新增 mini_agent/memory.py(token 估算 + 滑动窗口压缩)
  - agent.py 每轮调模型前压缩,新增 --max-context-tokens 参数
  - 解决压缩破坏对话结构的问题(system 后补占位 user)

## 下一步候选

- 第 3 级其余:规划(plan→execute→verify)、反思(失败重试)、RAG

## 阻塞项

- (无)
