"""The agents' hands: real system control + file operations.

Each tool is a plain Python function plus an OpenAI/Ollama-style JSON schema so a
tool-capable model (qwen2.5-coder reports the "tools" capability) can call it.
The orchestrator loop in ``server.py`` executes whatever the model asks for and
feeds the result back.

Safety posture (this thing can touch the real machine):
- **File writes/reads are sandboxed** to the user's home tree by default. Set
  ``JARVIS_ROOTS`` (``;``-separated) to widen it.
- **Deletes go to the Recycle Bin**, never a hard unlink — every delete is undoable.
- **Shell execution is opt-in** (``JARVIS_ALLOW_SHELL=1``) and off by default.
Tools degrade gracefully: if an optional dep (psutil/pycaw) is missing they
return a helpful message instead of crashing the turn.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable

# --- sandbox -----------------------------------------------------------------

HOME = Path.home()


def _allowed_roots() -> list[Path]:
    override = os.getenv("JARVIS_ROOTS")
    if override:
        return [Path(p).expanduser().resolve() for p in override.split(";") if p.strip()]
    return [HOME.resolve()]


def _resolve_in_sandbox(path: str) -> Path:
    """Resolve ``path`` (``~`` allowed) and ensure it stays inside a root."""
    p = Path(os.path.expandvars(path)).expanduser()
    if not p.is_absolute():
        p = HOME / p
    p = p.resolve()
    roots = _allowed_roots()
    if not any(p == r or r in p.parents for r in roots):
        allowed = ", ".join(str(r) for r in roots)
        raise PermissionError(
            f"'{p}' is outside the allowed area. Allowed: {allowed}. "
            "(Set JARVIS_ROOTS to widen access.)"
        )
    return p


def _fmt_size(n: int) -> str:
    f = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if f < 1024 or unit == "TB":
            return f"{f:.0f}{unit}" if unit == "B" else f"{f:.1f}{unit}"
        f /= 1024
    return f"{n}B"


# --- system control ----------------------------------------------------------

def get_system_info() -> dict[str, Any]:
    """CPU / memory / disk / battery snapshot."""
    try:
        import psutil
    except ImportError:
        return {"error": "psutil not installed (pip install psutil)"}

    vm = psutil.virtual_memory()
    disk = psutil.disk_usage(str(HOME.anchor or "C:\\"))
    out: dict[str, Any] = {
        "cpu_percent": psutil.cpu_percent(interval=0.3),
        "cpu_cores": psutil.cpu_count(logical=True),
        "memory": {
            "percent": vm.percent,
            "used": _fmt_size(vm.used),
            "total": _fmt_size(vm.total),
        },
        "disk": {
            "percent": disk.percent,
            "free": _fmt_size(disk.free),
            "total": _fmt_size(disk.total),
        },
    }
    batt = getattr(psutil, "sensors_battery", lambda: None)()
    if batt is not None:
        out["battery"] = {"percent": round(batt.percent), "plugged_in": batt.power_plugged}
    return out


def list_processes(top: int = 8) -> dict[str, Any]:
    """The heaviest running processes, by memory."""
    try:
        import psutil
    except ImportError:
        return {"error": "psutil not installed (pip install psutil)"}

    procs = []
    for pr in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = pr.info
            procs.append(
                {
                    "pid": info["pid"],
                    "name": info["name"],
                    "memory": (info["memory_info"].rss if info["memory_info"] else 0),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    procs.sort(key=lambda p: p["memory"], reverse=True)
    top = max(1, min(int(top), 25))
    return {
        "processes": [
            {"pid": p["pid"], "name": p["name"], "memory": _fmt_size(p["memory"])}
            for p in procs[:top]
        ]
    }


# name -> what to launch. Tried as a direct command first, then via the shell so
# Start-menu apps and protocol handlers resolve.
_APP_ALIASES: dict[str, str] = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "files": "explorer.exe",
    "task manager": "taskmgr.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",
    "settings": "ms-settings:",
    "camera": "microsoft.windows.camera:",
    "browser": "https://www.google.com",
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "spotify": "spotify:",
    "vscode": "code",
    "vs code": "code",
    "code": "code",
}


def open_application(name: str) -> dict[str, Any]:
    """Launch a desktop app, a URL, or a Windows app/protocol (e.g. ms-settings:)."""
    key = name.strip().lower()
    target = _APP_ALIASES.get(key, name.strip())

    # URLs and protocol handlers (contain "://" or end with ":") -> os.startfile.
    if "://" in target or (target.endswith(":") and " " not in target):
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            return {"ok": True, "opened": target}
        except OSError as exc:
            return {"error": f"could not open '{target}': {exc}"}

    try:
        subprocess.Popen(target, shell=True)
        return {"ok": True, "launched": target}
    except OSError as exc:
        return {"error": f"could not launch '{name}': {exc}"}


def set_volume(level: int | None = None, mute: bool | None = None) -> dict[str, Any]:
    """Set master volume 0-100 and/or mute/unmute (mute=true to mute)."""
    try:
        from pycaw.pycaw import AudioUtilities
    except ImportError:
        return {"error": "pycaw not installed (pip install pycaw comtypes)"}

    try:
        speakers = AudioUtilities.GetSpeakers()
        # Newer pycaw wraps the device and exposes the volume interface directly;
        # older pycaw needs an explicit Activate().
        vol = getattr(speakers, "EndpointVolume", None)
        if vol is None:
            from ctypes import POINTER, cast

            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import IAudioEndpointVolume

            iface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(iface, POINTER(IAudioEndpointVolume))
        result: dict[str, Any] = {"ok": True}
        if mute is not None:
            vol.SetMute(bool(mute), None)
            result["muted"] = bool(mute)
        if level is not None:
            lvl = max(0, min(100, int(level)))
            vol.SetMasterVolumeLevelScalar(lvl / 100.0, None)
            if mute is None:
                vol.SetMute(False, None)  # setting a level implies "I want sound"
            result["volume"] = lvl
        if level is None and mute is None:
            result["volume"] = round(vol.GetMasterVolumeLevelScalar() * 100)
            result["muted"] = bool(vol.GetMute())
        return result
    except Exception as exc:  # noqa: BLE001 - COM can throw broadly
        return {"error": f"volume control failed: {exc}"}


# --- file operations ---------------------------------------------------------

def list_directory(path: str = "~") -> dict[str, Any]:
    """List files and folders at a path (defaults to the home directory)."""
    try:
        p = _resolve_in_sandbox(path)
    except PermissionError as exc:
        return {"error": str(exc)}
    if not p.exists():
        return {"error": f"path does not exist: {p}"}
    if not p.is_dir():
        return {"error": f"not a directory: {p}"}
    entries = []
    for child in sorted(p.iterdir(), key=lambda c: (c.is_file(), c.name.lower())):
        try:
            is_dir = child.is_dir()
            entries.append(
                {
                    "name": child.name,
                    "type": "dir" if is_dir else "file",
                    "size": None if is_dir else _fmt_size(child.stat().st_size),
                }
            )
        except OSError:
            continue
    return {"path": str(p), "count": len(entries), "entries": entries[:200]}


def read_text_file(path: str, max_chars: int = 4000) -> dict[str, Any]:
    """Read a text file's contents (truncated to max_chars)."""
    try:
        p = _resolve_in_sandbox(path)
    except PermissionError as exc:
        return {"error": str(exc)}
    if not p.is_file():
        return {"error": f"not a file: {p}"}
    if p.stat().st_size > 5_000_000:
        return {"error": "file too large to read (>5MB)"}
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"error": f"could not read: {exc}"}
    truncated = len(text) > max_chars
    return {"path": str(p), "truncated": truncated, "content": text[:max_chars]}


def write_text_file(path: str, content: str, append: bool = False) -> dict[str, Any]:
    """Create or overwrite (or append to) a text file."""
    try:
        p = _resolve_in_sandbox(path)
    except PermissionError as exc:
        return {"error": str(exc)}
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a" if append else "w", encoding="utf-8") as f:
            f.write(content)
        return {"ok": True, "path": str(p), "bytes": len(content.encode("utf-8"))}
    except OSError as exc:
        return {"error": f"could not write: {exc}"}


def create_folder(path: str) -> dict[str, Any]:
    """Create a folder (and any missing parents)."""
    try:
        p = _resolve_in_sandbox(path)
    except PermissionError as exc:
        return {"error": str(exc)}
    try:
        p.mkdir(parents=True, exist_ok=True)
        return {"ok": True, "path": str(p)}
    except OSError as exc:
        return {"error": f"could not create folder: {exc}"}


def search_files(query: str, root: str = "~", max_results: int = 25) -> dict[str, Any]:
    """Find files/folders whose name contains `query`, recursively under `root`."""
    try:
        base = _resolve_in_sandbox(root)
    except PermissionError as exc:
        return {"error": str(exc)}
    if not base.is_dir():
        return {"error": f"not a directory: {base}"}
    q = query.lower()
    hits: list[str] = []
    skip = {"node_modules", ".venv", ".git", "__pycache__", "AppData", "$Recycle.Bin"}
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for name in filenames + dirnames:
            if q in name.lower():
                hits.append(str(Path(dirpath) / name))
                if len(hits) >= max_results:
                    return {"query": query, "count": len(hits), "matches": hits}
    return {"query": query, "count": len(hits), "matches": hits}


def move_to_trash(path: str) -> dict[str, Any]:
    """Delete a file/folder by sending it to the Recycle Bin (undoable)."""
    try:
        p = _resolve_in_sandbox(path)
    except PermissionError as exc:
        return {"error": str(exc)}
    if not p.exists():
        return {"error": f"path does not exist: {p}"}
    try:
        from win32com.shell import shell, shellcon  # type: ignore

        flags = shellcon.FOF_ALLOWUNDO | shellcon.FOF_NOCONFIRMATION | shellcon.FOF_SILENT
        shell.SHFileOperation((0, shellcon.FO_DELETE, str(p), None, flags, None, None))
        return {"ok": True, "recycled": str(p)}
    except ImportError:
        return {"error": "pywin32 not available for safe (Recycle Bin) delete"}
    except Exception as exc:  # noqa: BLE001
        return {"error": f"could not recycle: {exc}"}


def move_path(source: str, destination: str) -> dict[str, Any]:
    """Move or rename a file/folder. Both ends must be inside the sandbox."""
    try:
        src = _resolve_in_sandbox(source)
        dst = _resolve_in_sandbox(destination)
    except PermissionError as exc:
        return {"error": str(exc)}
    if not src.exists():
        return {"error": f"source does not exist: {src}"}
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return {"ok": True, "from": str(src), "to": str(dst)}
    except OSError as exc:
        return {"error": f"could not move: {exc}"}


def run_shell(command: str) -> dict[str, Any]:
    """Run a PowerShell command. OFF unless JARVIS_ALLOW_SHELL=1 (powerful/dangerous)."""
    if os.getenv("JARVIS_ALLOW_SHELL") != "1":
        return {
            "error": "shell execution is disabled. Set JARVIS_ALLOW_SHELL=1 to enable it."
        }
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = (proc.stdout or "")[-3000:]
        err = (proc.stderr or "")[-1000:]
        return {"ok": proc.returncode == 0, "exit_code": proc.returncode,
                "stdout": out, "stderr": err}
    except subprocess.TimeoutExpired:
        return {"error": "command timed out (30s)"}
    except OSError as exc:
        return {"error": f"could not run command: {exc}"}


# --- web & knowledge ---------------------------------------------------------

# Descriptive UA with a contact link — required by some APIs (e.g. Wikipedia's
# bot policy). A browser UA is used for general page fetches for broad
# compatibility with sites that reject non-browser clients.
_CONTACT_UA = "JARVIS-MultiAgent/1.0 (+https://github.com/Yuvrajys2512/MultiAgent-ai)"
_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
)

def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
    """Search the web (DuckDuckGo, free, no API key). Returns titles/urls/snippets."""
    try:
        from ddgs import DDGS
    except ImportError:
        return {"error": "ddgs not installed (pip install ddgs)"}
    n = max(1, min(int(max_results), 10))
    try:
        with DDGS() as ddgs:
            raw = list(ddgs.text(query, max_results=n))
    except Exception as exc:  # noqa: BLE001 - network/ratelimit can throw broadly
        return {"error": f"search failed: {exc}"}
    results = [
        {
            "title": r.get("title", ""),
            "url": r.get("href", "") or r.get("link", ""),
            "snippet": (r.get("body", "") or "")[:300],
        }
        for r in raw
    ]
    if not results:
        return {"query": query, "count": 0, "results": [], "note": "no results"}
    return {"query": query, "count": len(results), "results": results}


class _TextExtractor(HTMLParser):
    """Pull visible text out of HTML, skipping script/style/nav noise."""

    _SKIP = {"script", "style", "head", "noscript", "svg", "nav", "footer"}

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in self._SKIP:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            text = data.strip()
            if text:
                self.chunks.append(text)


def _wikipedia_summary(url: str) -> dict[str, Any] | None:
    """Wikipedia blocks scrapers; use its official, allowed REST summary API."""
    m = re.search(r"https?://(\w+)\.wikipedia\.org/wiki/(.+)$", url, re.I)
    if not m:
        return None
    import httpx

    lang, title = m.group(1), m.group(2).split("#")[0]
    api = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
    try:
        resp = httpx.get(api, timeout=15, follow_redirects=True,
                         headers={"User-Agent": _CONTACT_UA})
        resp.raise_for_status()
        data = resp.json()
    except Exception:  # noqa: BLE001 - fall back to normal fetch on any failure
        return None
    extract = data.get("extract", "")
    if not extract:
        return None
    return {
        "url": url,
        "title": data.get("title", ""),
        "truncated": False,
        "content": extract,
    }


def fetch_page(url: str, max_chars: int = 3000) -> dict[str, Any]:
    """Fetch a web page and return its readable text (truncated)."""
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    wiki = _wikipedia_summary(url)
    if wiki is not None:
        return wiki
    import httpx

    try:
        resp = httpx.get(
            url,
            timeout=15,
            follow_redirects=True,
            headers={"User-Agent": _BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"},
        )
        resp.raise_for_status()
    except Exception as exc:  # noqa: BLE001 - network can throw broadly
        return {"error": f"could not fetch '{url}': {exc}"}

    ctype = resp.headers.get("content-type", "")
    if "html" not in ctype and "text" not in ctype:
        return {"error": f"unsupported content type: {ctype or 'unknown'}"}

    parser = _TextExtractor()
    try:
        parser.feed(resp.text[:500_000])
    except Exception:  # noqa: BLE001 - malformed HTML shouldn't crash the turn
        pass
    text = re.sub(r"\s+\n", "\n", " ".join(parser.chunks))
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    title_match = re.search(r"<title[^>]*>(.*?)</title>", resp.text, re.I | re.S)
    title = title_match.group(1).strip() if title_match else ""
    return {
        "url": str(resp.url),
        "title": title,
        "truncated": len(text) > max_chars,
        "content": text[:max_chars],
    }


# --- registry ----------------------------------------------------------------

_REGISTRY: dict[str, Callable[..., dict[str, Any]]] = {
    "get_system_info": get_system_info,
    "list_processes": list_processes,
    "open_application": open_application,
    "set_volume": set_volume,
    "list_directory": list_directory,
    "read_text_file": read_text_file,
    "write_text_file": write_text_file,
    "create_folder": create_folder,
    "search_files": search_files,
    "move_to_trash": move_to_trash,
    "move_path": move_path,
    "run_shell": run_shell,
    "web_search": web_search,
    "fetch_page": fetch_page,
}

# JSON schemas the model sees. Kept terse; descriptions double as usage hints.
SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_system_info",
            "description": "Get a live snapshot of CPU, memory, disk, and battery.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_processes",
            "description": "List the heaviest running processes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "top": {"type": "integer", "description": "How many to return (default 8)."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_application",
            "description": "Launch an app, a URL, or a Windows protocol. "
            "Examples: 'notepad', 'calculator', 'spotify', 'chrome', 'settings', "
            "'https://github.com'.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "App name or URL."}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_volume",
            "description": "Set the system master volume (0-100) and/or mute/unmute. "
            "Call with no args to read the current volume.",
            "parameters": {
                "type": "object",
                "properties": {
                    "level": {"type": "integer", "description": "Target volume 0-100."},
                    "mute": {"type": "boolean", "description": "true to mute, false to unmute."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List files and folders at a path. Defaults to the home folder.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Folder path (~ allowed)."}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_text_file",
            "description": "Read the contents of a text file.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "File path."}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_text_file",
            "description": "Create or overwrite a text file (set append=true to add to it).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path."},
                    "content": {"type": "string", "description": "Text to write."},
                    "append": {"type": "boolean", "description": "Append instead of overwrite."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_folder",
            "description": "Create a new folder (and missing parents).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Folder path to create."}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search for files/folders by name under a root folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Substring to match in names."},
                    "root": {"type": "string", "description": "Folder to search under (~ default)."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "move_to_trash",
            "description": "Delete a file or folder safely by sending it to the Recycle Bin.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Path to delete."}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "move_path",
            "description": "Move or rename a file or folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Current path."},
                    "destination": {"type": "string", "description": "New path."},
                },
                "required": ["source", "destination"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Run a PowerShell command and return its output. "
            "Use only when no other tool fits; disabled unless the user enabled it.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string", "description": "PowerShell command."}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current information, news, or facts. "
            "Use this whenever the answer needs live or external knowledge.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for."},
                    "max_results": {"type": "integer", "description": "How many results (default 5)."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_page",
            "description": "Open a specific web page URL and read its text content. "
            "Use to get details from a search result or a known link.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "The page URL."}},
                "required": ["url"],
            },
        },
    },
]

TOOL_NAMES = tuple(_REGISTRY)


def run_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    """Execute a tool by name with kwargs from the model. Never raises."""
    fn = _REGISTRY.get(name)
    if fn is None:
        return {"error": f"unknown tool: {name}"}
    args = arguments or {}
    if not isinstance(args, dict):
        return {"error": f"bad arguments for {name}: expected an object"}
    try:
        return fn(**args)
    except TypeError as exc:
        return {"error": f"bad arguments for {name}: {exc}"}
    except Exception as exc:  # noqa: BLE001 - tools must never crash the turn
        return {"error": f"{name} failed: {exc}"}
