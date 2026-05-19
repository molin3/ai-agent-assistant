import ast
import math
import sys
import subprocess
import os
from datetime import datetime
from langchain_core.tools import tool

# Security: Blocked paths for file operations
BLOCKED_PATHS = [
    "c:\\windows",
    "c:\\program files",
    "c:\\program files (x86)",
    "/etc",
    "/usr",
    "/bin",
    "/sbin",
    "/var",
    "/root",
]

# Security: Blocked Python operations (string-level quick check)
BLOCKED_PYTHON_KEYWORDS = [
    "os.system",
    "os.popen",
    "subprocess",
    "shutil",
    "open(",
    "file(",
    "input(",
]

# Security: Dangerous AST node types and names
FORBIDDEN_AST_NAMES = {
    "__builtins__", "__import__", "__subclasses__", "__bases__",
    "__mro__", "__globals__", "__code__", "__closure__",
    "__class__", "__self__", "__dict__", "__name__",
}

FORBIDDEN_AST_FUNCS = {
    "eval", "exec", "compile", "__import__",
    "getattr", "setattr", "delattr",
    "globals", "locals", "vars",
    "open", "input",
}

FORBIDDEN_AST_MODULES = {
    "os", "sys", "subprocess", "shutil", "socket",
    "requests", "urllib", "http", "ftplib", "telnetlib",
    "ctypes", "multiprocessing", "signal", "pty",
}

# Tool call tracking - dedup per task based on tool name + args
_tool_call_history = set()


def reset_tool_history():
    """Reset tool call history for new task."""
    global _tool_call_history
    _tool_call_history = set()


def check_tool_limit(tool_name: str, args: dict = None) -> bool:
    """Check if this exact tool call has been made before. Returns True if allowed."""
    call_key = f"{tool_name}:{str(args)}"
    if call_key in _tool_call_history:
        return False
    _tool_call_history.add(call_key)
    return True


def get_current_time_info() -> str:
    """Get current real time information."""
    now = datetime.now()
    return now.strftime("%Y年%m月%d日 %H:%M:%S")


def get_current_date() -> str:
    """Get current real date."""
    now = datetime.now()
    return now.strftime("%Y-%m-%d")


def is_path_allowed(filepath: str) -> bool:
    """Check if a file path is in an allowed directory (whitelist approach)."""
    try:
        resolved = os.path.realpath(os.path.normpath(filepath)).lower()
    except (ValueError, OSError):
        return False

    # Get safe directories: CWD, project root (2 levels up from backend), temp
    cwd = os.path.realpath(os.getcwd())
    project_root = os.path.realpath(os.path.join(cwd, "..", ".."))
    safe_dirs = [
        cwd.lower(),
        project_root.lower(),
        os.path.realpath(os.environ.get("TEMP", os.environ.get("TMP", "/tmp"))).lower(),
    ]

    for safe in safe_dirs:
        if resolved.startswith(safe + os.sep) or resolved == safe:
            return True
    return False

# Keep old function for backward compat
def is_path_blocked(filepath: str) -> bool:
    return not is_path_allowed(filepath)


def is_code_dangerous(code: str) -> bool:
    """Check Python code for dangerous operations using AST + string checks."""
    # Quick string-level check first
    code_lower = code.lower()
    for keyword in BLOCKED_PYTHON_KEYWORDS:
        if keyword in code_lower:
            return True

    # AST-level deep check
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            # Block import of dangerous modules
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                module_name = getattr(node, "module", "") or ""
                for name in node.names:
                    full = f"{module_name}.{name.name}".lstrip(".").lower()
                    for forbidden in FORBIDDEN_AST_MODULES:
                        if full.startswith(forbidden):
                            return True

            # Block dangerous function calls
            if isinstance(node, ast.Call):
                func_name = _get_func_name(node.func)
                if func_name in FORBIDDEN_AST_FUNCS:
                    return True
                # Block getattr/setattr with dunder attributes
                if func_name in ("getattr", "setattr", "delattr"):
                    if len(node.args) >= 2:
                        arg = node.args[1]
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                            if arg.value.startswith("__") and arg.value.endswith("__"):
                                return True

            # Block access to dangerous attributes
            if isinstance(node, ast.Attribute):
                if node.attr in FORBIDDEN_AST_NAMES:
                    return True

            # Block access to dangerous names
            if isinstance(node, ast.Name):
                if node.id in FORBIDDEN_AST_NAMES:
                    return True
    except SyntaxError:
        # If code can't be parsed, block it
        return True

    return False


def _get_func_name(node: ast.AST) -> str:
    """Extract function name from AST node."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def search_with_tavily(query: str, api_key: str) -> str:
    """Search using Tavily API."""
    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=api_key)
        response = client.search(query=query, max_results=3)
        if not response.get("results"):
            return "未找到相关结果。"
        output = []
        for i, r in enumerate(response["results"][:3], 1):
            title = r.get("title", "")[:50]
            content = r.get("content", "")[:100]
            output.append(f"{i}. {title}\n   {content}")
        return "\n".join(output)
    except Exception as e:
        return f"搜索失败: {str(e)}"


def search_with_serper(query: str, api_key: str) -> str:
    """Search using Serper.dev API."""
    try:
        import requests
        headers = {
            "X-API-KEY": api_key,
            "Content-Type": "application/json"
        }
        data = {"q": query, "gl": "cn", "hl": "zh-cn"}
        response = requests.post(
            "https://google.serper.dev/search",
            headers=headers,
            json=data,
            timeout=10
        )
        response.raise_for_status()
        results = response.json()
        if not results.get("organic"):
            return "未找到相关结果。"
        output = []
        for i, r in enumerate(results["organic"][:3], 1):
            title = r.get("title", "")[:50]
            snippet = r.get("snippet", "")[:100]
            output.append(f"{i}. {title}\n   {snippet}")
        return "\n".join(output)
    except Exception as e:
        return f"搜索失败: {str(e)}"


@tool
def web_search(query: str) -> str:
    """搜索互联网获取实时信息（天气、新闻、金融、热点等）。"""
    # Dedup based on tool name + args
    if not check_tool_limit("web_search", {"query": query}):
        return "该搜索已执行过，请使用之前的结果。"

    # Get search configuration
    search_provider = os.getenv("SEARCH_PROVIDER", "")

    # Check if API Key is configured
    if search_provider == "tavily":
        api_key = os.getenv("TAVILY_API_KEY", "")
        if not api_key:
            return "请先填写并连接对应搜索服务商的API Key"
        # Get real system time and append to query
        current_date = get_current_date()
        enhanced_query = f"{query} {current_date}"
        return search_with_tavily(enhanced_query, api_key)
    elif search_provider == "serper":
        api_key = os.getenv("SERPER_API_KEY", "")
        if not api_key:
            return "请先填写并连接对应搜索服务商的API Key"
        # Get real system time and append to query
        current_date = get_current_date()
        enhanced_query = f"{query} {current_date}"
        return search_with_serper(enhanced_query, api_key)
    else:
        return "请先填写并连接对应搜索服务商的API Key"


@tool
def python_exec(code: str) -> str:
    """执行Python代码并返回输出。"""
    # Dedup based on tool name + args
    if not check_tool_limit("python_exec", {"code": code}):
        return "该代码已执行过，请使用之前的结果。"

    # Security check
    if is_code_dangerous(code):
        return "代码包含危险操作，已拒绝执行。"

    try:
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = ""
        if result.stdout:
            output += result.stdout.strip()
        if result.stderr:
            output += "\n[错误] " + result.stderr.strip()
        if result.returncode != 0 and not output:
            output = f"进程退出码: {result.returncode}"
        return output if output else "代码执行成功（无输出）。"
    except subprocess.TimeoutExpired:
        return "代码执行超时（10秒限制）。"
    except Exception as e:
        return f"执行错误: {str(e)}"


@tool
def calculator(expression: str) -> str:
    """计算数学表达式。"""
    # Dedup based on tool name + args
    if not check_tool_limit("calculator", {"expression": expression}):
        return "该计算已执行过，请使用之前的结果。"

    try:
        allowed_names = {
            "abs": abs, "round": round, "min": min, "max": max,
            "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
            "tan": math.tan, "log": math.log, "log10": math.log10,
            "pi": math.pi, "e": math.e, "pow": pow,
        }
        result = eval(expression, {"__builtins__": {}}, allowed_names)
        return str(result)
    except Exception as e:
        return f"计算错误: {str(e)}"


@tool
def file_read(filepath: str) -> str:
    """读取文本文件内容。"""
    # Dedup based on tool name + args
    if not check_tool_limit("file_read", {"filepath": filepath}):
        return "该文件已读取过，请使用之前的结果。"

    # Security check
    if not is_path_allowed(filepath):
        return "禁止访问该路径，仅允许操作项目目录和临时目录中的文件。"

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        if len(content) > 2000:
            return content[:2000] + f"\n...（共{len(content)}字符）"
        return content if content else "（空文件）"
    except FileNotFoundError:
        return f"文件 '{filepath}' 不存在。"
    except Exception as e:
        return f"读取错误: {str(e)}"


@tool
def file_write(filepath: str, content: str) -> str:
    """写入内容到文本文件。"""
    # Dedup based on tool name + args
    if not check_tool_limit("file_write", {"filepath": filepath, "content": content}):
        return "该文件已写入过，请使用之前的结果。"

    # Security check
    if not is_path_allowed(filepath):
        return "禁止写入该路径，仅允许操作项目目录和临时目录中的文件。"

    try:
        parent = os.path.dirname(filepath)
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return f"已写入{len(content)}字符到 '{filepath}'。"
    except Exception as e:
        return f"写入错误: {str(e)}"


# All available tools
ALL_TOOLS = [web_search, python_exec, calculator, file_read, file_write]

# Tool descriptions for display
TOOL_INFO = [
    {"name": "web_search", "description": "搜索互联网获取实时信息"},
    {"name": "python_exec", "description": "执行 Python 代码"},
    {"name": "calculator", "description": "数学计算"},
    {"name": "file_read", "description": "读取文件内容"},
    {"name": "file_write", "description": "写入文件"},
]
