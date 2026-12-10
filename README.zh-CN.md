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

**基于 Voidtools Everything NTFS 主文件表 (MFT) 索引的 ~15ms Windows 全盘搜索 MCP 服务器。**

告别 AI 编程代理执行递归 `find` / `grep` / `Get-ChildItem -Recurse` 造成的磁盘卡顿与 Token 浪费。支持 `WinSta0\Default` 桌面 IPC 绑定与无损 UTF-8 JSON 导出，开箱适配 Claude Desktop、Cursor、Windsurf 与 Antigravity。

![everything-mft-mcp preview](assets/preview.png)

---

## 性能对比（约 150 万文件 NTFS 索引）

| 操作 | 传统递归扫描 | `everything-mft-mcp` (NTFS MFT) | 提速倍率 |
| :--- | :---: | :---: | :---: |
| 全盘文件名/后缀搜索 (`ext:pdf`) | 18 s – 90 s | **~15 ms** | **1,200x – 6,000x** |
| 目录总大小统计（10 万+ 文件） | 8 s – 45 s | **~12 ms** | **650x – 3,700x** |
| 今日修改文件 (`dm:today`) | 25 s – 120 s | **~18 ms** | **1,300x – 6,600x** |
| 扫描全盘 Git 仓库 (`exact:.git`) | 30 s – 110 s | **~20 ms** | **1,500x – 5,500x** |

---

## 快速安装与 MCP 配置

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\path\to\everything-mft-mcp\.venv\Scripts\python.exe",
      "args": ["C:\path\to\everything-mft-mcp\server.py"]
    }
  }
}
```

**内置 7 个工具：** `search_files` · `get_search_stats` · `get_folder_size` · `get_recent_changes` · `scan_workspace_map` · `get_everything_status` · `manage_everything_index`

## 开源协议

[MIT](LICENSE)
