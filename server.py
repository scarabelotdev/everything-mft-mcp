r"""
everything-mft-mcp — Instant Windows NTFS MFT File Search MCP Server

Provides ~15ms system-wide file and folder search, lossless UTF-8 JSON export,
instant folder size calculation, search statistics, noise-filtered recent change
tracking, and workspace mapping using Voidtools Everything and ES CLI over
WinSta0\Default IPC.
"""

from collections import Counter
import configparser
import glob
import json
import os
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional

try:
    from mcp.server.fastmcp import FastMCP as _MCPServerClass
except ImportError:
    from mcp.server.mcpserver import MCPServer as _MCPServerClass

import win32api
import win32con
import win32event
import win32file
import win32gui
import win32pipe
import win32process
import win32security
import win32service

server = _MCPServerClass("everything-mft")

DEFAULT_EVERYTHING_DIRS = [
    r"C:\Program Files\Everything",
    r"C:\Program Files (x86)\Everything",
]

EVERYTHING_USER_INI = os.path.expandvars(r"%APPDATA%\Everything\Everything.ini")
LOCAL_ES_EXE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "es.exe")
WINGET_LINKS_ES_EXE = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\es.exe")
WINGET_EXACT_ES_EXE = os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\voidtools.Everything.Cli_Microsoft.Winget.Source_8wekyb3d8bbwe\es.exe"
)
WINGET_PACKAGES_GLOB = os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\voidtools.Everything.Cli*\es.exe"
)

SYSTEM_NOISE_EXCLUSIONS = [
    r"!\AppData\Local\Google",
    r"!\AppData\Local\Temp",
    r"!\AppData\Local\Packages",
    r"!\AppData\Local\ConnectedDevicesPlatform",
    r"!\AppData\Local\Microsoft\Windows",
    r"!\.nuget\packages",
    "!\\obj\\",
    "!\\bin\\",
    r"!\__pycache__",
    r"!\node_modules",
    "!\\.git\\",
    r"!*.db-wal",
    r"!*.db-shm",
    r"!*.pyc",
]


def get_default_root() -> str:
    """Return the default search root from EVERYTHING_DEFAULT_ROOT or the user's home directory."""
    env_root = os.environ.get("EVERYTHING_DEFAULT_ROOT", "").strip()
    if env_root:
        return os.path.normpath(os.path.expanduser(os.path.expandvars(env_root)))
    return os.path.expanduser("~")


def get_everything_paths() -> Dict[str, str]:
    """Resolve Everything.exe and its sibling configuration files."""
    env_exe = os.environ.get("EVERYTHING_EXE_PATH", "").strip()
    if env_exe:
        expanded = os.path.normpath(os.path.expanduser(os.path.expandvars(env_exe)))
        if os.path.isdir(expanded):
            exe_path = os.path.join(expanded, "Everything.exe")
        else:
            exe_path = expanded
        install_dir = os.path.dirname(exe_path)
    else:
        exe_path = ""
        for candidate_dir in DEFAULT_EVERYTHING_DIRS:
            candidate = os.path.join(candidate_dir, "Everything.exe")
            if os.path.exists(candidate):
                exe_path = candidate
                break
        if not exe_path:
            which_ev = shutil.which("Everything.exe")
            if which_ev:
                exe_path = which_ev
            else:
                exe_path = os.path.join(DEFAULT_EVERYTHING_DIRS[0], "Everything.exe")
        install_dir = os.path.dirname(exe_path)

    return {
        "dir": install_dir,
        "exe": exe_path,
        "system_ini": os.path.join(install_dir, "Everything.ini"),
        "lng": os.path.join(install_dir, "Everything.lng"),
        "user_ini": EVERYTHING_USER_INI,
    }


def get_es_executable() -> str:
    """
    Locate es.exe (Voidtools Everything CLI) in priority order:
    1. EVERYTHING_ES_PATH environment variable
    2. System PATH (shutil.which("es.exe"))
    3. Local server directory (./es.exe)
    4. WinGet Links and Packages directories
    5. Everything installation directory
    """
    env_es = os.environ.get("EVERYTHING_ES_PATH", "").strip()
    if env_es:
        expanded = os.path.normpath(os.path.expanduser(os.path.expandvars(env_es)))
        if os.path.isdir(expanded):
            expanded = os.path.join(expanded, "es.exe")
        if os.path.exists(expanded):
            return expanded

    which_es = shutil.which("es.exe")
    if which_es:
        return which_es

    if os.path.exists(LOCAL_ES_EXE):
        return LOCAL_ES_EXE

    if os.path.exists(WINGET_LINKS_ES_EXE):
        return WINGET_LINKS_ES_EXE

    if os.path.exists(WINGET_EXACT_ES_EXE):
        return WINGET_EXACT_ES_EXE

    for match in sorted(glob.glob(WINGET_PACKAGES_GLOB)):
        if os.path.isfile(match):
            return match

    ev_dir_es = os.path.join(get_everything_paths()["dir"], "es.exe")
    if os.path.exists(ev_dir_es):
        return ev_dir_es

    raise FileNotFoundError(
        "es.exe (Voidtools Everything CLI) was not found. "
        "Install it with `winget install voidtools.Everything.Cli`, add it to PATH, "
        "or set the EVERYTHING_ES_PATH environment variable."
    )


def ensure_desktop_access():
    """Attach process and current thread to the interactive WinSta0\\Default desktop so Everything IPC works."""
    try:
        winsta = win32service.OpenWindowStation("WinSta0", False, win32con.MAXIMUM_ALLOWED)
        winsta.SetProcessWindowStation()
        desk = win32service.OpenDesktop("default", 0, False, win32con.MAXIMUM_ALLOWED)
        desk.SetThreadDesktop()
        return desk
    except Exception:
        return None


def is_everything_ipc_running() -> int:
    """Return the HWND of EVERYTHING_TASKBAR_NOTIFICATION on WinSta0\\Default, or 0 if not running."""
    ensure_desktop_access()
    try:
        return win32gui.FindWindow("EVERYTHING_TASKBAR_NOTIFICATION", None)
    except Exception:
        return 0


def is_everything_db_loaded() -> bool:
    """Return True only when Everything IPC is up AND the database has finished loading in RAM."""
    if not is_everything_ipc_running():
        return False
    res = run_es_command(
        ["-timeout", "1000", "-get-result-count", "Everything.exe"],
        timeout_ms=1500,
        auto_start=False,
    )
    if res["returncode"] != 0:
        return False
    try:
        return int(res["stdout"].strip()) > 0
    except ValueError:
        return False


def start_everything_background(wait_seconds: float = 10.0) -> bool:
    """Start Everything.exe in background (-startup) on WinSta0\\Default outside any temporary Job Object, and wait for DB load."""
    if is_everything_db_loaded():
        return True

    paths = get_everything_paths()
    everything_exe = paths["exe"]
    everything_dir = paths["dir"]
    if not os.path.exists(everything_exe):
        return False

    if not is_everything_ipc_running():
        # Launch via Windows Task Scheduler in interactive user session so Everything.exe is outside any Job Object
        try:
            task_name = "EverythingMftMcpIPC"
            tr = f'"{everything_exe}" -startup'
            subprocess.run(
                ["schtasks", "/Create", "/F", "/TN", task_name, "/TR", tr, "/SC", "ONCE", "/ST", "00:00"],
                capture_output=True,
                timeout=5,
            )
            subprocess.run(["schtasks", "/Run", "/TN", task_name], capture_output=True, timeout=5)
        except Exception:
            pass

    deadline = time.time() + 2.0
    while time.time() < deadline and not is_everything_ipc_running():
        time.sleep(0.2)

    if not is_everything_ipc_running():
        si = win32process.STARTUPINFO()
        si.lpDesktop = "WinSta0\\Default"
        si.dwFlags = win32process.STARTF_USESHOWWINDOW
        si.wShowWindow = win32con.SW_HIDE
        cmd = subprocess.list2cmdline([everything_exe, "-startup"])
        h_proc, h_thread, _, _ = win32process.CreateProcess(
            None, cmd, None, None, False, win32process.CREATE_NO_WINDOW, None, everything_dir, si
        )
        win32file.CloseHandle(h_proc)
        win32file.CloseHandle(h_thread)

    # Wait until Everything.db is loaded in RAM and answering queries
    db_deadline = time.time() + wait_seconds
    while time.time() < db_deadline:
        if is_everything_db_loaded():
            return True
        time.sleep(0.25)
    return is_everything_ipc_running() != 0


def run_es_command(args: List[str], timeout_ms: int = 8000, auto_start: bool = True) -> Dict[str, Any]:
    """Run es.exe on WinSta0\\Default so it can communicate with Everything IPC."""
    if auto_start and not is_everything_ipc_running():
        start_everything_background(wait_seconds=5.0)

    try:
        es_exe = get_es_executable()
    except FileNotFoundError as exc:
        return {"returncode": -1, "stdout": "", "stderr": str(exc)}

    full_args = [es_exe, "-timeout", str(timeout_ms)] + args
    cmdline = subprocess.list2cmdline(full_args)

    sa = win32security.SECURITY_ATTRIBUTES()
    sa.bInheritHandle = True
    r_stdout, w_stdout = win32pipe.CreatePipe(sa, 0)
    r_stderr, w_stderr = win32pipe.CreatePipe(sa, 0)
    win32api.SetHandleInformation(r_stdout, win32con.HANDLE_FLAG_INHERIT, 0)
    win32api.SetHandleInformation(r_stderr, win32con.HANDLE_FLAG_INHERIT, 0)

    si = win32process.STARTUPINFO()
    si.lpDesktop = "WinSta0\\Default"
    si.dwFlags = win32process.STARTF_USESTDHANDLES | win32process.STARTF_USESHOWWINDOW
    si.hStdOutput = w_stdout
    si.hStdError = w_stderr
    si.wShowWindow = win32con.SW_HIDE

    h_proc, h_thread, _, _ = win32process.CreateProcess(
        None,
        cmdline,
        None,
        None,
        True,
        win32process.CREATE_NO_WINDOW,
        None,
        None,
        si,
    )
    win32file.CloseHandle(w_stdout)
    win32file.CloseHandle(w_stderr)

    def _read_pipe(handle) -> bytes:
        chunks = []
        while True:
            try:
                _, chunk = win32file.ReadFile(handle, 65536)
                if not chunk:
                    break
                chunks.append(chunk)
            except Exception:
                break
        return b"".join(chunks)

    stdout_bytes = _read_pipe(r_stdout)
    stderr_bytes = _read_pipe(r_stderr)

    win32event.WaitForSingleObject(h_proc, max(timeout_ms + 2000, 5000))
    exit_code = win32process.GetExitCodeProcess(h_proc)

    win32file.CloseHandle(r_stdout)
    win32file.CloseHandle(r_stderr)
    win32file.CloseHandle(h_proc)
    win32file.CloseHandle(h_thread)

    return {
        "returncode": exit_code,
        "stdout": stdout_bytes.decode("utf-8", errors="replace").strip(),
        "stderr": stderr_bytes.decode("utf-8", errors="replace").strip(),
    }


def run_es_json_export(args: List[str], timeout_ms: int = 8000) -> Dict[str, Any]:
    """Run es.exe using -utf8-bom -export-json to preserve 100% lossless Unicode filenames."""
    fd, tmp_path = tempfile.mkstemp(prefix="es_mcp_", suffix=".json")
    os.close(fd)
    try:
        export_args = ["-utf8-bom", "-export-json", tmp_path] + args
        res = run_es_command(export_args, timeout_ms=timeout_ms)
        if res["returncode"] != 0:
            return {
                "status": "error",
                "returncode": res["returncode"],
                "error": res["stderr"] or res["stdout"] or "Unknown es.exe error",
            }
        if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
            return {"status": "success", "items": []}
        with open(tmp_path, "r", encoding="utf-8-sig") as f:
            raw = f.read().strip()
        if not raw:
            return {"status": "success", "items": []}
        items = json.loads(raw)
        return {"status": "success", "items": items}
    except Exception as e:
        return {"status": "error", "error": str(e)}
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def format_bytes(size: Optional[int]) -> Optional[str]:
    if size is None or size < 0:
        return None
    val = float(size)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if val < 1024.0 or unit == "TB":
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{size} B"


@server.tool()
def search_files(
    query: str,
    path: Optional[str] = None,
    max_results: int = 50,
    offset: int = 0,
    files_only: bool = False,
    folders_only: bool = False,
    regex: bool = False,
    match_case: bool = False,
    whole_word: bool = False,
    match_path: bool = False,
    sort_by: str = "name-ascending",
) -> Dict[str, Any]:
    """
    Instantaneously search files and folders across NTFS volumes using Voidtools Everything (lossless UTF-8).

    Args:
        query: Everything search syntax (e.g. 'ext:pdf', '*.py', 'Player ext:cs;prefab', 'size:>10mb', 'dm:today').
        path: Optional directory path to scope the search (searches inside path and its subfolders).
        max_results: Maximum number of items to return (1 to 500, default 50).
        offset: Result offset for pagination (default 0).
        files_only: If True, only return files (/a-d).
        folders_only: If True, only return directories (/ad).
        regex: If True, interpret query as a regular expression (-r).
        match_case: If True, match case (-i).
        whole_word: If True, match whole words (-w).
        match_path: If True, match full path (-p).
        sort_by: Sort order (e.g. 'name-ascending', 'size-descending', 'date-modified-descending',
                 'date-created-descending', 'path-ascending', 'extension-ascending', 'run-count-descending').
    """
    max_results = max(1, min(int(max_results), 500))
    offset = max(0, int(offset))

    args: List[str] = [
        "-viewport-offset",
        str(offset),
        "-n",
        str(max_results),
        "-size",
        "-size-format",
        "1",
        "-dm",
        "-dc",
        "-ext",
        "-attributes",
        "-date-format",
        "1",
    ]

    if sort_by:
        args.extend(["-sort", sort_by])
    if path:
        args.extend(["-path", path])
    if files_only:
        args.append("/a-d")
    elif folders_only:
        args.append("/ad")
    if match_case:
        args.append("-i")
    if whole_word:
        args.append("-w")
    if match_path:
        args.append("-p")

    if regex:
        args.extend(["-r", query])
    else:
        for token in query.split() if not ('"' in query or regex) else [query]:
            args.append(token)

    res = run_es_json_export(args)
    if res["status"] != "success":
        return res

    items = res["items"]
    enriched = []
    for item in items:
        attrs = item.get("attributes") or 0
        is_dir = bool(attrs & 0x10) or item.get("size") is None
        sz = item.get("size")
        enriched.append(
            {
                "filename": item.get("filename"),
                "is_folder": is_dir,
                "size_bytes": sz,
                "size_human": format_bytes(sz) if sz is not None else None,
                "date_modified": item.get("date_modified"),
                "date_created": item.get("date_created"),
                "extension": item.get("extension"),
                "attributes": attrs,
            }
        )

    return {
        "status": "success",
        "returned_count": len(enriched),
        "offset": offset,
        "results": enriched,
    }


@server.tool()
def get_search_stats(
    query: str,
    path: Optional[str] = None,
    files_only: bool = False,
    folders_only: bool = False,
) -> Dict[str, Any]:
    """
    Get the total result count and combined total size in bytes for an Everything search query.

    Args:
        query: Everything search syntax (e.g. 'ext:pdf', 'ext:png;jpg', '*.mp4', '*').
        path: Optional directory path to scope the count/size.
        files_only: Only count files (/a-d).
        folders_only: Only count folders (/ad).
    """
    base_args: List[str] = []
    if path:
        base_args.extend(["-path", path])
    if files_only:
        base_args.append("/a-d")
    elif folders_only:
        base_args.append("/ad")

    count_res = run_es_command(base_args + ["-get-result-count", query])
    size_res = run_es_command(base_args + ["-get-total-size", query])

    if count_res["returncode"] != 0:
        return {
            "status": "error",
            "error": count_res["stderr"] or count_res["stdout"],
        }

    try:
        total_count = int(count_res["stdout"].strip())
    except ValueError:
        total_count = 0

    try:
        total_size = int(size_res["stdout"].strip())
    except ValueError:
        total_size = 0

    return {
        "status": "success",
        "query": query,
        "path": path,
        "total_results": total_count,
        "total_size_bytes": total_size,
        "total_size_human": format_bytes(total_size),
    }


@server.tool()
def get_folder_size(folder_path: str) -> Dict[str, Any]:
    """
    Instantly retrieve the total byte size, human-readable size, file count, and subfolder count
    of any folder on disk using Everything's NTFS MFT index.

    Args:
        folder_path: Absolute path to the folder (e.g. 'C:\\Program Files\\Everything' or 'C:\\Projects\\my-app').
    """
    norm_path = os.path.normpath(folder_path)
    size_res = run_es_command(["-path", norm_path, "/a-d", "-get-total-size"])
    files_res = run_es_command(["-path", norm_path, "/a-d", "-get-result-count"])
    dirs_res = run_es_command(["-path", norm_path, "/ad", "-get-result-count"])

    if size_res["returncode"] != 0:
        return {
            "status": "error",
            "folder_path": norm_path,
            "error": size_res["stderr"] or size_res["stdout"],
        }

    try:
        size_bytes = int(size_res["stdout"].strip())
    except ValueError:
        size_bytes = 0

    try:
        file_count = int(files_res["stdout"].strip())
    except ValueError:
        file_count = 0

    try:
        subfolder_count = max(0, int(dirs_res["stdout"].strip()) - 1)
    except ValueError:
        subfolder_count = 0

    return {
        "status": "success",
        "folder_path": norm_path,
        "size_bytes": size_bytes,
        "size_human": format_bytes(size_bytes),
        "file_count": file_count,
        "subfolder_count": subfolder_count,
    }


@server.tool()
def get_recent_changes(
    filename_filter: str = "*",
    path: Optional[str] = None,
    max_results: int = 50,
    changed_today_only: bool = True,
    exclude_system_noise: bool = True,
) -> Dict[str, Any]:
    """
    Find the most recently modified or created files using Everything sorted by date-modified descending.

    Args:
        filename_filter: Wildcard or Everything query filter (default '*').
        path: Optional directory path to restrict results. Defaults to EVERYTHING_DEFAULT_ROOT
              or the current user's home directory. Pass an empty string '' to search all indexed volumes.
        max_results: Maximum number of results (default 50, max 500).
        changed_today_only: If True, adds 'dm:today' filter to show only files modified today.
        exclude_system_noise: If True, excludes temp, cache, obj/bin, node_modules, .git, and .db-wal files.
    """
    if path is None:
        effective_path: Optional[str] = get_default_root()
    elif path == "":
        effective_path = None
    else:
        effective_path = path

    parts = [filename_filter]
    if changed_today_only:
        parts.append("dm:today")
    if exclude_system_noise:
        parts.extend(SYSTEM_NOISE_EXCLUSIONS)
    q = " ".join(parts)
    return search_files(
        query=q,
        path=effective_path,
        max_results=max_results,
        files_only=True,
        match_path=exclude_system_noise,
        sort_by="date-modified-descending",
    )


@server.tool()
def scan_workspace_map(
    root_path: Optional[str] = None,
    scope_to_root: bool = False,
) -> Dict[str, Any]:
    """
    Scan the machine instantaneously via Everything's NTFS MFT index to build a high-level workspace map:
    - Active Git project repositories (.git roots)
    - Detected local knowledge graphs (graphify-out/graph.json & GRAPH_REPORT.md)
    - PDF document distribution by top directories
    - Recently touched user project files today

    Args:
        root_path: Base directory for recent activity (and optional full scope).
                   Defaults to EVERYTHING_DEFAULT_ROOT or the current user's home directory.
        scope_to_root: If True, restricts Git, knowledge graph, and PDF scans to root_path as well.
    """
    effective_root = os.path.normpath(root_path) if root_path else get_default_root()
    scope_args = ["-path", effective_root] if scope_to_root else []

    graphs_res = run_es_json_export(
        scope_args
        + [
            "-n",
            "50",
            "-sort",
            "dm-descending",
            "-dm",
            "-size",
            "-size-format",
            "1",
            "-date-format",
            "1",
            "/a-d",
            "-p",
            "graphify-out\\",
            "graph.json|GRAPH_REPORT.md|.graphify_root",
        ]
    )
    git_res = run_es_json_export(
        scope_args
        + [
            "-n",
            "60",
            "-sort",
            "dm-descending",
            "-dm",
            "-date-format",
            "1",
            "/ad",
            "exact:.git",
            "!path:AppData",
            "!path:.nuget",
            "!path:node_modules",
        ]
    )
    pdf_res = run_es_json_export(
        scope_args
        + [
            "-n",
            "250",
            "-sort",
            "dm-descending",
            "-dm",
            "-size",
            "-size-format",
            "1",
            "-date-format",
            "1",
            "/a-d",
            "ext:pdf",
        ]
    )
    recent_user = get_recent_changes(
        filename_filter="*",
        path=effective_root,
        max_results=25,
        changed_today_only=True,
        exclude_system_noise=True,
    )

    pdf_items = pdf_res.get("items", []) if pdf_res.get("status") == "success" else []
    pdf_by_folder: Dict[str, int] = Counter()
    for item in pdf_items:
        fn = item.get("filename", "")
        if fn:
            pdf_by_folder[os.path.dirname(fn)] += 1

    git_repos = []
    for item in (git_res.get("items", []) if git_res.get("status") == "success" else []):
        fn = (item.get("filename") or "").rstrip("\\/")
        if fn:
            git_repos.append(
                {
                    "repo_root": os.path.dirname(fn),
                    "last_modified": item.get("date_modified"),
                }
            )

    return {
        "status": "success",
        "root_path": effective_root,
        "scoped_to_root": scope_to_root,
        "knowledge_graphs": graphs_res.get("items", []),
        "git_repositories": git_repos,
        "pdf_summary": {
            "total_sampled": len(pdf_items),
            "top_folders": dict(pdf_by_folder.most_common(12)),
            "latest_pdfs": pdf_items[:15],
        },
        "recent_activity_today": recent_user.get("results", []),
    }


@server.tool()
def get_everything_status() -> Dict[str, Any]:
    """
    Inspect the status, versions, and configuration files of Everything
    (Everything.exe, Everything.ini, Everything.lng, and ES CLI).
    """
    paths = get_everything_paths()
    hwnd = is_everything_ipc_running()
    ev_ver = run_es_command(["-get-everything-version"], auto_start=False)
    es_ver = run_es_command(["-version"], auto_start=False)

    try:
        es_path: Optional[str] = get_es_executable()
        es_exists = os.path.exists(es_path)
    except FileNotFoundError:
        es_path = None
        es_exists = False

    def _read_ini_summary(ini_path: str) -> Dict[str, Any]:
        if not os.path.exists(ini_path):
            return {"exists": False, "path": ini_path}
        cp = configparser.ConfigParser(strict=False)
        try:
            cp.read(ini_path, encoding="utf-8-sig")
            sec = dict(cp["Everything"]) if "Everything" in cp else {}
            return {
                "exists": True,
                "path": ini_path,
                "keys_count": len(sec),
                "highlights": {
                    k: sec[k]
                    for k in [
                        "app_data",
                        "run_as_admin",
                        "run_in_background",
                        "show_tray_icon",
                        "allow_http_server",
                        "allow_etp_server",
                        "index_folder_size",
                        "fast_size_sort",
                        "fast_date_modified_sort",
                    ]
                    if k in sec
                },
            }
        except Exception as e:
            return {"exists": True, "path": ini_path, "error": str(e)}

    return {
        "ipc_running": hwnd != 0,
        "ipc_hwnd": hwnd,
        "default_root": get_default_root(),
        "everything_version": ev_ver["stdout"] if ev_ver["returncode"] == 0 else None,
        "es_cli_version": es_ver["stdout"] if es_ver["returncode"] == 0 else None,
        "files": {
            "everything_exe": {
                "path": paths["exe"],
                "exists": os.path.exists(paths["exe"]),
            },
            "system_ini": _read_ini_summary(paths["system_ini"]),
            "user_ini": _read_ini_summary(paths["user_ini"]),
            "language_pack": {
                "path": paths["lng"],
                "exists": os.path.exists(paths["lng"]),
            },
            "es_cli_exe": {
                "path": es_path,
                "exists": es_exists,
            },
        },
    }


@server.tool()
def manage_everything_index(action: str = "save_db") -> Dict[str, Any]:
    """
    Perform maintenance actions on Everything: 'start', 'save_db', or 'reindex'.

    Args:
        action: One of 'start' (ensure Everything is running in background),
                'save_db' (flush index database to disk), or
                'reindex' (force Everything to rebuild its file index).
    """
    action = action.strip().lower()
    if action == "start":
        started = start_everything_background(wait_seconds=5.0)
        return {
            "status": "success" if started else "error",
            "action": "start",
            "ipc_running": started,
            "ipc_hwnd": is_everything_ipc_running(),
        }
    elif action == "save_db":
        res = run_es_command(["-save-db"], timeout_ms=15000)
        return {
            "status": "success" if res["returncode"] == 0 else "error",
            "action": "save_db",
            "returncode": res["returncode"],
            "stderr": res["stderr"],
        }
    elif action == "reindex":
        res = run_es_command(["-reindex"], timeout_ms=30000)
        return {
            "status": "success" if res["returncode"] == 0 else "error",
            "action": "reindex",
            "returncode": res["returncode"],
            "stderr": res["stderr"],
        }
    else:
        return {
            "status": "error",
            "error": f"Unsupported action '{action}'. Use 'start', 'save_db', or 'reindex'.",
        }


def main() -> None:
    ensure_desktop_access()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
