# 本地运行数据目录

FastAPI 后端会在此目录下保存上传的模型资源、前端提取的 metadata，以及由 metadata 生成的关键词 RAG 索引。

运行时结构:

```text
data/
  uploads/
    models/{model_id}/
  metadata/
    models/{model_id}.json
  rag/
    model_chunks.json
```

Git 忽略以下生成内容:

- `uploads/models/`
- `metadata/models/`
- `rag/model_chunks.json`

这些文件是本地运行产物，不应提交真实模型资源或生成索引。
