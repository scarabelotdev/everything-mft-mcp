<p align="right">
  <img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> <strong>EN</strong>
  &nbsp;·&nbsp;
  <a href="./README.pt-BR.md"><img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> PT-BR</a>
  &nbsp;·&nbsp;
  <a href="./README.ja.md"><img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> 日本語</a>
  &nbsp;·&nbsp;
  <a href="./README.zh-CN.md"><img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> 中文</a>
</p>

# everything-mft-mcp

**~15 ms system-wide Windows file search, instant folder sizing, and workspace mapping for AI agents via Voidtools Everything's NTFS Master File Table (MFT) index.**

Stop letting coding agents burn minutes of disk I/O and thousands of context tokens running recursive `Get-ChildItem -Recurse`, `find`, or `grep` walks across Windows drives. `everything-mft-mcp` gives Claude Desktop, Cursor, Windsurf, and Antigravity direct, lossless UTF-8 access to Everything's in-memory NTFS MFT index over `WinSta0\Default` IPC.

![everything-mft-mcp preview](assets/preview.png)

---

## Why MFT Index Beats Recursive Walks

Typical wall-clock latency on a Windows workstation with ~1.5M indexed files across NTFS volumes:

| Operation | Recursive `Get-ChildItem` / `find` / `grep` | `everything-mft-mcp` (NTFS MFT) | Speedup |
| :--- | :---: | :---: | :---: |
| System-wide filename / extension search (`ext:pdf`) | 18 s – 90 s | **~15 ms** | **~1,200x – 6,000x** |
| Folder total size & file count (100k+ files) | 8 s – 45 s | **~12 ms** | **~650x – 3,700x** |
| Files modified today (`dm:today`, noise-filtered) | 25 s – 120 s | **~18 ms** | **~1,300x – 6,600x** |
| Discover all local Git repos (`exact:.git`) | 30 s – 110 s | **~20 ms** | **~1,500x – 5,500x** |
| Context payload returned to LLM | Raw noisy stdout (10k–100k tokens) | Paginated JSON (compact, sorted) | **15x – 1,500x fewer tokens** |

---

## Architecture

Headless MCP stdio servers launched by IDEs often inherit non-interactive window stations or restrictive Job Objects where a naive `subprocess.run(["es.exe", ...])` silently fails with IPC errors or mangles Unicode paths via OEM codepages.

`everything-mft-mcp` handles both automatically:
1. Attaches to `WinSta0\Default` via `pywin32` (`OpenWindowStation` / `OpenDesktop` / `CreateProcess` with `lpDesktop = "WinSta0\\Default"`).
2. Auto-starts `Everything.exe -startup` outside temporary Job Objects when IPC is offline and waits for the in-memory DB to finish loading.
3. Exports results with `es.exe -utf8-bom -export-json` for 100% lossless Unicode filenames, sizes, timestamps, and NTFS attributes.

```mermaid
flowchart LR
    Client["MCP Client (Claude / Cursor / Windsurf / Antigravity)"]
    Server["everything-mft-mcp (server.py via stdio)"]
    WinSta["WinSta0/Default Desktop Attachment (pywin32)"]
    ES["ES CLI (es.exe -utf8-bom -export-json)"]
    IPC["Everything.exe IPC (EVERYTHING_TASKBAR_NOTIFICATION)"]
    MFT["NTFS Master File Table Index (In-Memory RAM)"]

    Client <-->|"JSON-RPC over stdio"| Server
    Server --> WinSta
    WinSta --> ES
    ES <-->|"WM_COPYDATA IPC (~15ms)"| IPC
    IPC <--> MFT
```

---

## Prerequisites & Installation

### 1. Install Voidtools Everything + ES CLI (Windows)

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
```

Launch **Everything** once so it builds its initial NTFS index (usually 2–5 seconds).

### 2. Clone and install Python dependencies (Python 3.10+)

```powershell
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Or install as an editable package with a console entry point (`everything-mft-mcp`):

```powershell
pip install -e .
```

### 3. Optional Environment Variables

`server.py` automatically discovers `es.exe` (via `EVERYTHING_ES_PATH`, `PATH`, local folder, WinGet Links/Packages, and Everything's install dir) and defaults search roots to `~` (`os.path.expanduser("~")`). Override if needed:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `EVERYTHING_ES_PATH` | Auto-detected | Explicit path to `es.exe` (file or directory) |
| `EVERYTHING_EXE_PATH` | `C:\Program Files\Everything\Everything.exe` | Explicit path to `Everything.exe` |
| `EVERYTHING_DEFAULT_ROOT` | User home directory (`~`) | Default root for `get_recent_changes` and `scan_workspace_map` |

---

## MCP Client Configuration

Replace `C:\\path\\to\\everything-mft-mcp` with your local clone path.

### Claude Desktop

Add to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\\path\\to\\everything-mft-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\everything-mft-mcp\\server.py"]
    }
  }
}
```

### Cursor

Add to `.cursor/mcp.json` (workspace) or `%USERPROFILE%\.cursor\mcp.json` (global):

```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\\path\\to\\everything-mft-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\everything-mft-mcp\\server.py"]
    }
  }
}
```

### Windsurf

Add to `%USERPROFILE%\.codeium\windsurf\mcp_config.json`:

```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\\path\\to\\everything-mft-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\everything-mft-mcp\\server.py"]
    }
  }
}
```

### Antigravity

Add to `%USERPROFILE%\.gemini\antigravity\mcp_config.json`:

```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\\path\\to\\everything-mft-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\everything-mft-mcp\\server.py"]
    }
  }
}
```

---

## Tool Reference

| Tool | Description | Key Parameters |
| :--- | :--- | :--- |
| `search_files` | Instant lossless UTF-8 search with full Everything syntax, pagination, filtering, and sorting | `query`, `path`, `max_results` (1–500), `offset`, `files_only`, `folders_only`, `regex`, `match_case`, `whole_word`, `match_path`, `sort_by` |
| `get_search_stats` | Total match count and combined size in bytes/human units without returning file lists | `query`, `path`, `files_only`, `folders_only` |
| `get_folder_size` | Instant recursive byte size, file count, and subfolder count for any folder on NTFS | `folder_path` |
| `get_recent_changes` | Most recently modified files sorted newest-first, with built-in cache/build noise exclusions | `filename_filter`, `path`, `max_results`, `changed_today_only`, `exclude_system_noise` |
| `scan_workspace_map` | High-level machine/workspace map: active `.git` repos, local knowledge graphs, PDF directory clusters, and today's activity | `root_path`, `scope_to_root` |
| `get_everything_status` | Live diagnostics: IPC HWND state, Everything & ES CLI versions, binary paths, and `.ini` highlights | *(none)* |
| `manage_everything_index` | Index lifecycle operations: ensure daemon is running, flush DB to disk, or force reindex | `action` (`"start"`, `"save_db"`, `"reindex"`) |

### Example Queries for `search_files`

- `ext:pdf dm:today` — PDFs modified today across all drives
- `*.cs size:>50kb` — C# source files larger than 50 KB
- `Player ext:cs;prefab` — files matching `Player` with `.cs` or `.prefab` extension
- `docker-compose.yml` with `files_only=True` — locate every Compose file on disk in ~15 ms

---

## SDK Compatibility

`server.py` works seamlessly across standard `mcp` Python SDK versions by importing `mcp.server.fastmcp.FastMCP` with automatic fallback to `mcp.server.mcpserver.MCPServer`.

---

## License

MIT — see [LICENSE](LICENSE).
