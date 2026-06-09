"""Smoke-test the real tools (no LLM). Run: .venv\\Scripts\\python scripts\\test_tools.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import tools  # noqa: E402

ok = True


def check(label, result):
    global ok
    bad = isinstance(result, dict) and "error" in result
    print(f"[{'FAIL' if bad else 'ok'}] {label}: {result}")
    if bad:
        ok = False


check("system_info", tools.run_tool("get_system_info", {}))
check("processes", tools.run_tool("list_processes", {"top": 3}))
check("volume_read", tools.run_tool("set_volume", {}))  # read only, no change

# File ops round-trip inside a temp sandbox folder under home.
sandbox = "~/jarvis_tooltest"
check("create_folder", tools.run_tool("create_folder", {"path": sandbox}))
check("write", tools.run_tool("write_text_file",
                              {"path": f"{sandbox}/hello.txt", "content": "Hello JARVIS"}))
check("read", tools.run_tool("read_text_file", {"path": f"{sandbox}/hello.txt"}))
check("list", tools.run_tool("list_directory", {"path": sandbox}))
check("search", tools.run_tool("search_files", {"query": "hello", "root": sandbox}))
check("move", tools.run_tool("move_path",
                             {"source": f"{sandbox}/hello.txt", "destination": f"{sandbox}/bye.txt"}))
check("recycle", tools.run_tool("move_to_trash", {"path": sandbox}))

# Sandbox must reject paths outside home.
escape = tools.run_tool("read_text_file", {"path": "C:/Windows/System32/drivers/etc/hosts"})
print(f"[{'ok' if 'error' in escape else 'FAIL'}] sandbox_blocks_escape: {escape}")
if "error" not in escape:
    ok = False

print("\nRESULT:", "ALL GOOD" if ok else "SOME FAILURES")
sys.exit(0 if ok else 1)
