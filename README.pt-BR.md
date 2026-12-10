<p align="right">
  <a href="./README.md"><img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> EN</a>
  &nbsp;·&nbsp;
  <img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> <strong>PT-BR</strong>
  &nbsp;·&nbsp;
  <a href="./README.ja.md"><img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> 日本語</a>
  &nbsp;·&nbsp;
  <a href="./README.zh-CN.md"><img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> 中文</a>
</p>

# everything-mft-mcp

**Busca de arquivos em ~15 ms em todo o Windows, cálculo instantâneo de tamanho de pastas e mapeamento de workspace para agentes de IA via índice NTFS MFT do Voidtools Everything.**

Pare de deixar agentes de código queimando minutos de disco e milhares de tokens rodando `Get-ChildItem -Recurse`, `find` ou `grep` recursivo. O **`everything-mft-mcp`** dá ao Claude Desktop, Cursor, Windsurf e Antigravity acesso direto em UTF-8 sem perdas ao índice MFT em memória via IPC (`WinSta0\Default`).

![everything-mft-mcp preview](assets/preview.png)

---

## Por que NTFS MFT vence buscas recursivas

| Operação | `Get-ChildItem` / `find` / `grep` | `everything-mft-mcp` (NTFS MFT) | Ganho |
| :--- | :---: | :---: | :---: |
| Busca global por nome/extensão (`ext:pdf`) | 18 s – 90 s | **~15 ms** | **~1.200x – 6.000x** |
| Tamanho total de pasta (100k+ arquivos) | 8 s – 45 s | **~12 ms** | **~650x – 3.700x** |
| Arquivos modificados hoje (`dm:today`) | 25 s – 120 s | **~18 ms** | **~1.300x – 6.600x** |
| Descobrir todos os repos Git (`exact:.git`) | 30 s – 110 s | **~20 ms** | **~1.500x – 5.500x** |

---

## Instalação Rápida (Windows)

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configuração MCP (Claude Desktop / Cursor / Windsurf / Antigravity)

```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\caminho\para\everything-mft-mcp\.venv\Scripts\python.exe",
      "args": ["C:\caminho\para\everything-mft-mcp\server.py"]
    }
  }
}
```

### Ferramentas Expostas (7 Tools)
`search_files` · `get_search_stats` · `get_folder_size` · `get_recent_changes` · `scan_workspace_map` · `get_everything_status` · `manage_everything_index`

## Licença

[MIT](LICENSE)
