#!/usr/bin/env python3
"""
AY — ContexLynx Lite (cgc-lite) Portable Offline MCP Launcher & CLI Bridge
Resolves C:\\cgc-lite (or sibling ContexLynx-Lite-Offline repo) and user-local graph.db
automatically without hardcoding developer usernames in version-controlled configs.

Modes:
  python .gemini/agents/tools/cgc_lite_mcp_launcher.py
      Starts `cgc-lite serve` over stdio for Gemini CLI, Antigravity, VS Code, etc.
  python .gemini/agents/tools/cgc_lite_mcp_launcher.py --call <tool_name> ['{"key":"val"}' | key=val ...]
      Executes a single MCP tool call deterministically via JSON-RPC and prints JSON/text output.
  python .gemini/agents/tools/cgc_lite_mcp_launcher.py --stats
      Prints current graph.db index statistics.
  python .gemini/agents/tools/cgc_lite_mcp_launcher.py --ensure-indexed
      Indexes AYFrontEnd into graph.db if not already indexed.
"""

import ctypes
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Tuple


def detect_ram_gb() -> int:
    if os.name == "nt":
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return max(8, int(stat.ullTotalPhys // (1024 ** 3)))
        except Exception:
            pass
    return 16


def resolve_repo_root() -> pathlib.Path:
    here = pathlib.Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        if (parent / "angular.json").exists() or (parent / ".git").exists():
            return parent
    return pathlib.Path.cwd()


def resolve_cgc_executable(repo_root: pathlib.Path) -> pathlib.Path:
    env_exe = os.environ.get("CGC_LITE_EXE", "").strip()
    if env_exe and pathlib.Path(env_exe).exists():
        return pathlib.Path(env_exe)

    candidates = []
    if os.name == "nt":
        candidates.extend([
            pathlib.Path(r"C:\cgc-lite\runtime\cgc-lite.exe"),
            repo_root.parent / "ContexLynx-Lite-Offline" / "runtime" / "cgc-lite.exe",
            pathlib.Path.home() / "cgc-lite" / "runtime" / "cgc-lite.exe",
        ])
    else:
        candidates.extend([
            pathlib.Path.home() / "cgc-lite" / "runtime" / "cgc-lite",
            repo_root.parent / "ContexLynx-Lite-Offline" / "runtime" / "cgc-lite",
        ])

    for candidate in candidates:
        if candidate.exists():
            return candidate

    which_hit = shutil.which("cgc-lite.exe" if os.name == "nt" else "cgc-lite")
    if which_hit:
        return pathlib.Path(which_hit)

    raise FileNotFoundError(
        "cgc-lite executable not found. Clone or extract ContexLynx-Lite-Offline to C:\\cgc-lite "
        "and run .\\install-minimal.cmd (see ContexLynx-Lite-Offline/INSTALL.md)."
    )


def build_cgc_env() -> Tuple[Dict[str, str], pathlib.Path]:
    env = os.environ.copy()
    if os.name == "nt":
        local_app_data = env.get("LOCALAPPDATA") or str(pathlib.Path.home() / "AppData" / "Local")
        cgc_home = pathlib.Path(env.get("CGC_LITE_HOME") or (pathlib.Path(local_app_data) / "ContexLynxLite"))
    else:
        cgc_home = pathlib.Path(env.get("CGC_LITE_HOME") or (pathlib.Path.home() / ".cgc-lite"))

    db_path = pathlib.Path(env.get("CGC_LITE_DB") or (cgc_home / "data" / "graph.db"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    models_dir = pathlib.Path(env.get("CGC_MODEL_HOME") or (cgc_home / "models"))

    ram_gb = detect_ram_gb()
    if ram_gb >= 60:
        profile, ctx, cache_mb, workers = "64gb-performance", "65536", "1024", "8"
    elif ram_gb >= 28:
        profile, ctx, cache_mb, workers = "32gb-balanced", "32768", "512", "4"
    else:
        profile, ctx, cache_mb, workers = "16gb-conservative", "16384", "256", "2"

    defaults = {
        "CGC_DISABLE_OLLAMA": "1",
        "CGC_OFFLINE": "1",
        "CGC_LITE_HOME": str(cgc_home),
        "CGC_LITE_DB": str(db_path),
        "CGC_MODEL_HOME": str(models_dir),
        "CGC_TEXT_MODEL": "twil-lm3",
        "CGC_RAM_PROFILE": profile,
        "CGC_DETECTED_RAM_GB": str(ram_gb),
        "CGC_CONTEXT_SIZE": ctx,
        "CGC_PROMPT_CACHE_MB": cache_mb,
        "CGC_MODEL_THREADS": workers,
        "CGC_LLM_PARALLEL": "1",
        "CGC_DOC_WORKERS": workers,
        "CGC_INDEX_WORKERS": workers,
        "RAYON_NUM_THREADS": workers,
        "PARALLEL_WORKERS": workers,
    }
    for k, v in defaults.items():
        env.setdefault(k, v)

    return env, db_path


def _coerce_scalar(val: str) -> Any:
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low == "null":
        return None
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def parse_tool_arguments(tokens: List[str]) -> Dict[str, Any]:
    if not tokens:
        return {}
    if len(tokens) == 1:
        raw = tokens[0].strip()
        if not raw or raw == "{}":
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            # Handle Windows PowerShell 5.1 stripped inner double-quotes: {project:AYFrontEnd,query:AppComponent}
            if raw.startswith("{") and raw.endswith("}"):
                inner = raw[1:-1].strip()
                if not inner:
                    return {}
                parsed: Dict[str, Any] = {}
                for part in inner.split(","):
                    if ":" in part:
                        k, v = part.split(":", 1)
                        parsed[k.strip().strip("'\"")] = _coerce_scalar(v.strip().strip("'\""))
                return parsed

    # Also support key=value tokens
    kv_args: Dict[str, Any] = {}
    for tok in tokens:
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv_args[k.strip()] = _coerce_scalar(v.strip().strip("'\""))
    return kv_args


def call_tool_once(exe: pathlib.Path, db_path: pathlib.Path, env: Dict[str, str], tool_name: str, arg_tokens: List[str]) -> int:
    arguments = parse_tool_arguments(arg_tokens)
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "AY-cgc-bridge", "version": "1.0.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        },
    ]
    payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    proc = subprocess.Popen(
        [str(exe), "--db", str(db_path), "serve"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out, err = proc.communicate(payload, timeout=120)
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if msg.get("id") == 2:
            if "error" in msg:
                sys.stderr.write(json.dumps(msg["error"], indent=2) + "\n")
                return 1
            result = msg.get("result", {})
            contents = result.get("content", [])
            if contents and isinstance(contents, list):
                for item in contents:
                    if item.get("type") == "text":
                        sys.stdout.write(item.get("text", "") + "\n")
                    else:
                        sys.stdout.write(json.dumps(item, indent=2) + "\n")
            else:
                sys.stdout.write(json.dumps(result, indent=2) + "\n")
            return 0
    if err:
        sys.stderr.write(err + "\n")
    return 1


def main() -> int:
    repo_root = resolve_repo_root()
    try:
        exe = resolve_cgc_executable(repo_root)
    except FileNotFoundError as exc:
        sys.stderr.write(f"[cgc-lite] {exc}\n")
        return 1

    env, db_path = build_cgc_env()

    if len(sys.argv) >= 2 and sys.argv[1] == "--stats":
        return subprocess.call([str(exe), "--db", str(db_path), "stats"], env=env)

    if len(sys.argv) >= 2 and sys.argv[1] == "--ensure-indexed":
        stats_proc = subprocess.run(
            [str(exe), "--db", str(db_path), "stats"],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if repo_root.name not in (stats_proc.stdout or ""):
            return subprocess.call(
                [str(exe), "--db", str(db_path), "index", str(repo_root), "--name", repo_root.name],
                env=env,
            )
        sys.stdout.write(stats_proc.stdout)
        return 0

    if len(sys.argv) >= 3 and sys.argv[1] == "--call":
        tool_name = sys.argv[2]
        return call_tool_once(exe, db_path, env, tool_name, sys.argv[3:])

    return subprocess.call([str(exe), "--db", str(db_path), "serve", *sys.argv[1:]], env=env)


if __name__ == "__main__":
    sys.exit(main())
