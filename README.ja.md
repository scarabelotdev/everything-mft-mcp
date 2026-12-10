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

**Voidtools Everything の NTFS MFT インデックスを使い、Windows 全体を約 15 ms で検索・集計する AI エージェント向け超高速 MCP サーバー。**

AI エージェントが再帰 `find` / `grep` で数分間のディスク I/O と数万トークンを浪費する問題を解決します。`WinSta0\Default` IPC 経由で UTF-8 完全対応の検索結果を返します。

![everything-mft-mcp preview](assets/preview.png)

---

## なぜ NTFS MFT が再帰走査を圧倒するのか

約 150 万ファイルをインデックス済みの Windows 環境での実測比較：

| 操作 | 再帰 `Get-ChildItem` / `find` | `everything-mft-mcp`（MFT） | 高速化倍率 |
| :--- | :---: | :---: | :---: |
| PC 全体拡張子検索（`ext:pdf`） | 18〜90 秒 | **約 15 ms** | **約 1,200〜6,000 倍** |
| フォルダ総容量（10 万ファイル超） | 8〜45 秒 | **約 12 ms** | **約 650〜3,700 倍** |
| 今日更新されたファイル（`dm:today`） | 25〜120 秒 | **約 18 ms** | **約 1,300〜6,600 倍** |
| LLM 返却ペイロード | 生ログ（1万〜10万トークン） | ページング済 JSON | **15〜1,500 倍削減** |

---

## アーキテクチャ

```mermaid
flowchart LR
    Client["MCP Client (Claude / Cursor / Windsurf / Antigravity)"] <-->|"JSON-RPC stdio"| Server["everything-mft-mcp (server.py)"]
    Server --> WinSta["WinSta0/Default Attachment (pywin32)"]
    WinSta --> ES["es.exe -utf8-bom -export-json"]
    ES <-->|"WM_COPYDATA IPC (~15ms)"| IPC["Everything.exe IPC"]
    IPC <--> MFT["NTFS Master File Table Index (RAM)"]
```

- `pywin32` で `WinSta0\Default` に自動アタッチし、ヘッドレス IDE からの IPC 失敗を回避します。
- `es.exe -utf8-bom -export-json` により日本語・記号パスも文字化けゼロで取得します。

---

## MCP ツール一覧

| ツール | 機能 |
| :--- | :--- |
| `search_files` | Everything 構文・正規表現・ページング対応の高速 UTF-8 検索 |
| `get_search_stats` | ファイル一覧を返さず件数・総サイズのみ集計 |
| `get_folder_size` | 任意フォルダの総容量とファイル数を ~12 ms で計測 |
| `get_recent_changes` | キャッシュノイズ除外付きの最新更新ファイル取得 |
| `scan_workspace_map` | Git リポジトリ・グラフ・PDF 群の全体マップ生成 |
| `get_everything_status` | IPC 状態とバイナリ診断 |
| `manage_everything_index` | 起動・DB 保存・再インデックス実行 |

---

## クイックスタート

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## MCP 設定例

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

## トラブルシューティング

- **IPC 応答なし:** Everything 本体を一度起動して初回インデックス作成を完了させてください。

---

## ライセンス

MIT License — 詳細は [LICENSE](LICENSE) を参照してください。
