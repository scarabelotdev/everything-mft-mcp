# everything-mft-mcp

Stdio MCP server exposing Voidtools Everything's in-memory NTFS Master File Table (MFT) index to Claude Desktop, Cursor, Windsurf, and Antigravity.

## Why This Wrapper Exists

Calling `es.exe` via naive `subprocess.run()` from a headless MCP server often fails silently on Windows because IDE-spawned stdio processes inherit non-interactive window stations or restrictive Job Objects, and default console output mangles Unicode paths through OEM codepages.

`server.py` works around both:
1. Attaches to `WinSta0\Default` via `pywin32` (`OpenWindowStation` / `OpenDesktop` / `CreateProcess`).
2. Launches `Everything.exe -startup` outside temporary Job Objects if IPC is not responding.
3. Runs `es.exe -utf8-bom -export-json` so paths, sizes, and timestamps round-trip cleanly in UTF-8.

Typical query latency on a ~1.5M file NTFS workstation is ~12–20 ms.

## Prerequisites & Install

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
```

Start Everything once so it completes its initial MFT scan (~2–5s), then install the MCP server:

```powershell
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## MCP Client Config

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

Optional env overrides: `EVERYTHING_ES_PATH`, `EVERYTHING_EXE_PATH`, `EVERYTHING_DEFAULT_ROOT` (defaults to `~`).

## Tools

| Tool | Purpose |
| :--- | :--- |
| `search_files` | Full Everything query syntax (`ext:pdf dm:today`, regex, sorting, pagination) |
| `get_search_stats` | Match count and total byte size without returning file lists |
| `get_folder_size` | Recursive byte size, file count, and subfolder count for an NTFS directory |
| `get_recent_changes` | Recently modified files sorted newest-first with cache/build noise filtering |
| `scan_workspace_map` | Lists `.git` repos, local graph files, and recent activity under a root |
| `get_everything_status` | Reports IPC HWND state, binary paths, and Everything/ES versions |
| `manage_everything_index` | `start`, `save_db`, or `reindex` |

## Caveats

- Windows + NTFS volumes only; requires Voidtools Everything running locally.
- Searches filenames, paths, sizes, and timestamps from the MFT — it does not full-text index file contents.

## License

MIT — see [LICENSE](LICENSE).
