"""第 2 级 agent 的工具集合:受限的文件读写工具。

设计要点:所有路径都被限制在项目根目录之内(沙箱),agent 无法读写到目录之外。
这是真实 agent 工具设计的基本安全实践 —— 给工具划清边界。
"""
from pathlib import Path

try:
    from mini_agent.retriever import search_project as _search_project
except ImportError:
    from retriever import search_project as _search_project

# 项目根 = mini_agent 的上一级(ai-agent-study/)
ROOT = Path(__file__).resolve().parent.parent


def _resolve(path: str) -> Path:
    """把 agent 给的路径解析为项目根内的绝对路径,越界则拒绝。"""
    p = (ROOT / path).resolve()
    if not p.is_relative_to(ROOT):
        raise PermissionError(f"拒绝访问项目目录之外的路径: {path}")
    return p


def read_file(path: str) -> str:
    p = _resolve(path)
    if not p.exists():
        return f"文件不存在: {path}"
    return p.read_text(encoding="utf-8")


def write_file(path: str, content: str) -> str:
    p = _resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"已写入 {len(content)} 个字符到 {path}"


def list_dir(path: str = ".") -> str:
    p = _resolve(path)
    if not p.exists() or not p.is_dir():
        return f"目录不存在: {path}"
    entries = sorted(
        e.name + ("/" if e.is_dir() else "") for e in p.iterdir()
    )
    # 过滤掉虚拟环境等噪音,让 agent 看到真正有用的内容
    entries = [e for e in entries if e not in {".venv/", "__pycache__/"}]
    return "\n".join(entries) if entries else "(空目录)"


def search_project(query: str, path: str = ".", max_results: int = 5) -> str:
    """检索项目内文本文件,返回最相关的证据片段。"""
    return _search_project(query=query, path=path, max_results=max_results)


# OpenAI 风格的工具定义:模型只看 description 和 parameters 来决定怎么用
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取项目内某个文本文件的内容。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对项目根的路径,如 work/notes.txt"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "把文本内容写入项目内的某个文件(若存在则覆盖)。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对项目根的路径"},
                    "content": {"type": "string", "description": "要写入的完整文本内容"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "列出项目内某个目录下的文件和子目录(自动过滤 .venv 等)。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对项目根的目录路径,默认项目根"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_project",
            "description": "在项目内文本文件中检索和问题相关的片段,返回路径、行号和短上下文。适合先找资料再决定读取哪个文件。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "要检索的关键词或短问题"},
                    "path": {"type": "string", "description": "相对项目根的检索范围,默认项目根"},
                    "max_results": {"type": "integer", "description": "最多返回多少条结果,默认 5"},
                },
                "required": ["query"],
            },
        },
    },
]

# 工具名 -> 实现函数 的分发表
TOOL_FUNCTIONS = {
    "read_file": read_file,
    "write_file": write_file,
    "list_dir": list_dir,
    "search_project": search_project,
}


def execute_tool(name: str, arguments: dict) -> str:
    """根据工具名调用对应实现;捕获异常转为字符串,避免单个工具报错让整个 agent 崩掉。"""
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return f"未知工具: {name}"
    try:
        return str(fn(**arguments))
    except Exception as e:  # noqa: BLE001 - 工具层兜底,把错误交还模型自己处理
        return f"工具 {name} 执行出错: {e}"
