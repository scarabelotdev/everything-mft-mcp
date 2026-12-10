<p align="right">
  <a href="./README.md"><img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> EN</a>
  &nbsp;·&nbsp;
  <a href="./README.pt-BR.md"><img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> PT-BR</a>
  &nbsp;·&nbsp;
  <img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> <strong>日本語</strong>
  &nbsp;·&nbsp;
  <a href="./README.zh-CN.md"><img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> 中文</a>
</p>

# everything-mft-mcp

**Voidtools Everything の NTFS MFT インデックスを利用し、AI エージェントに約 15ms の高速ファイル検索・フォルダサイズ計測・ワークスペース可視化を提供する MCP サーバー。**

コーディングエージェントが再帰的な `find` / `grep` / `Get-ChildItem -Recurse` でディスク I/O と大量のコンテキストトークンを消費する問題を解決します。`WinSta0\Default` IPC 経由で UTF-8 ロスレス取得に対応。

![everything-mft-mcp preview](assets/preview.png)

---

## ベンチマーク比較（約 150 万ファイル環境）

| 操作 | 再帰スキャン (`find` / `grep`) | `everything-mft-mcp` | 高速化 |
| :--- | :---: | :---: | :---: |
| 拡張子・ファイル名検索 (`ext:pdf`) | 18 s – 90 s | **~15 ms** | **最大 6,000x** |
| フォルダ総容量計算 (10万+ファイル) | 8 s – 45 s | **~12 ms** | **最大 3,700x** |
| 当日更新ファイル抽出 (`dm:today`) | 25 s – 120 s | **~18 ms** | **最大 6,600x** |
| ローカル Git リポジトリ検出 (`exact:.git`) | 30 s – 110 s | **~20 ms** | **最大 5,500x** |

---

## インストール & MCP 設定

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

**提供ツール (7 種類):** `search_files` · `get_search_stats` · `get_folder_size` · `get_recent_changes` · `scan_workspace_map` · `get_everything_status` · `manage_everything_index`

## ライセンス

[MIT](LICENSE)
