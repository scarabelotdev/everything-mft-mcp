<p align="right">
  <a href="./README.md"><img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> EN</a>
  &nbsp;·&nbsp;
  <a href="./README.pt-BR.md"><img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> PT-BR</a>
  &nbsp;·&nbsp;
  <a href="./README.ja.md"><img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> 日本語</a>
  &nbsp;·&nbsp;
  <img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> <strong>中文</strong>
</p>

# everything-mft-mcp

**基于 Voidtools Everything NTFS 主文件表（MFT）的 15 毫秒全盘文件搜索 MCP 服务器，彻底终结 AI 代理的慢速递归扫描与 Token 浪费。**

让 Claude Desktop、Cursor、Windsurf 与 Antigravity 通过 `WinSta0\Default` IPC 毫秒级无损 UTF-8 检索百万级本地文件、统计目录体积与测绘全机工作区。

![everything-mft-mcp preview](assets/preview.png)

---

## 为什么 MFT 索引碾压递归遍历？

在约 150 万文件的 Windows 工作站上的典型耗时对比：

| 操作 | 递归 `Get-ChildItem` / `find` | `everything-mft-mcp`（MFT） | 提速倍数 |
| :--- | :---: | :---: | :---: |
| 全盘按扩展名搜索（`ext:pdf`） | 18 s – 90 s | **~15 ms** | **~1,200x – 6,000x** |
| 目录总大小统计（10 万+文件） | 8 s – 45 s | **~12 ms** | **~650x – 3,700x** |
| 今日修改文件（`dm:today`） | 25 s – 120 s | **~18 ms** | **~1,300x – 6,600x** |
| 返回给 LLM 的上下文体积 | 原始噪点输出（数万 Token） | 分页紧凑 JSON | **节省 15x – 1,500x** |

---

## 架构原理

```mermaid
flowchart LR
    Client["MCP Client (Claude / Cursor / Windsurf / Antigravity)"] <-->|"JSON-RPC stdio"| Server["everything-mft-mcp (server.py)"]
    Server --> WinSta["WinSta0/Default Attachment (pywin32)"]
    WinSta --> ES["es.exe -utf8-bom -export-json"]
    ES <-->|"WM_COPYDATA IPC (~15ms)"| IPC["Everything.exe IPC"]
    IPC <--> MFT["NTFS Master File Table Index (RAM)"]
```

- 自动通过 `pywin32` 附着到 `WinSta0\Default`，解决无头 MCP 子进程调用 `es.exe` IPC 失败的顽疾。
- 使用 `es.exe -utf8-bom -export-json` 保证中文与 Unicode 路径 100% 无乱码。

---

## MCP 工具列表

| 工具 | 说明 |
| :--- | :--- |
| `search_files` | 完整 Everything 语法、正则、分页与排序的瞬时搜索 |
| `get_search_stats` | 仅返回匹配数与总字节数，不浪费上下文 |
| `get_folder_size` | 12 毫秒级递归目录大小与文件计数 |
| `get_recent_changes` | 自动过滤缓存与构建噪点的最新改动列表 |
| `scan_workspace_map` | 一键测绘本机 Git 仓库、知识图谱与文档目录 |
| `get_everything_status` | IPC 句柄与版本诊断 |
| `manage_everything_index` | 守护进程启动、落盘与重建索引 |

---

## 快速开始

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## MCP 客户端配置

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

## 常见问题

- **IPC 未就绪：** 请先启动一次 Everything 客户端完成 NTFS 首次建索引（约 2–5 秒）。

---

## 许可证

MIT 协议 — 详见 [LICENSE](LICENSE)。
