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

**Busca de arquivos em ~15 ms em todo o Windows, cálculo instantâneo de pastas e mapeamento de workspaces para agentes de IA via índice NTFS MFT do Voidtools Everything.**

Pare de deixar agentes queimarem minutos de disco e milhares de tokens rodando `Get-ChildItem -Recurse` ou `find` cegos. O **everything-mft-mcp** dá ao Claude Desktop, Cursor, Windsurf e Antigravity acesso UTF-8 sem perdas ao índice NTFS MFT em memória via `WinSta0\Default` IPC.

![everything-mft-mcp preview](assets/preview.png)

---

## Por que o Índice MFT Esmaga Buscas Recursivas?

Latência real em uma estação Windows com ~1,5 milhão de arquivos indexados em volumes NTFS:

| Operação | `Get-ChildItem` / `find` Recursivo | `everything-mft-mcp` (NTFS MFT) | Ganho |
| :--- | :---: | :---: | :---: |
| Busca global por extensão (`ext:pdf`) | 18 s – 90 s | **~15 ms** | **~1.200x – 6.000x** |
| Tamanho total e contagem de pasta (100k+ arquivos) | 8 s – 45 s | **~12 ms** | **~650x – 3.700x** |
| Arquivos modificados hoje (`dm:today`) | 25 s – 120 s | **~18 ms** | **~1.300x – 6.600x** |
| Localizar todos os repos Git (`exact:.git`) | 30 s – 110 s | **~20 ms** | **~1.500x – 5.500x** |
| Payload devolvido ao LLM | Stdout bruto (10k–100k tokens) | JSON paginado e limpo | **15x – 1.500x menos tokens** |

---

## Arquitetura

```mermaid
flowchart LR
    Client["MCP Client (Claude / Cursor / Windsurf / Antigravity)"] <-->|"JSON-RPC stdio"| Server["everything-mft-mcp (server.py)"]
    Server --> WinSta["WinSta0/Default Attachment (pywin32)"]
    WinSta --> ES["es.exe -utf8-bom -export-json"]
    ES <-->|"WM_COPYDATA IPC (~15ms)"| IPC["Everything.exe IPC"]
    IPC <--> MFT["NTFS Master File Table Index (RAM)"]
```

1. Conecta automaticamente à estação `WinSta0\Default` via `pywin32`, evitando falhas silenciosas de IPC em processos stdio headless de IDEs.
2. Sobe `Everything.exe -startup` automaticamente caso o serviço esteja offline.
3. Exporta via `es.exe -utf8-bom -export-json` garantindo 100% de fidelidade em acentos, tamanhos e timestamps.

---

## Referência de Ferramentas MCP

| Ferramenta | Descrição |
| :--- | :--- |
| `search_files` | Busca UTF-8 instantânea com sintaxe completa do Everything, regex e paginação |
| `get_search_stats` | Contagem e tamanho total sem inflar contexto com listas longas |
| `get_folder_size` | Tamanho recursivo em bytes e contagem de subpastas em ~12 ms |
| `get_recent_changes` | Arquivos modificados recentemente com filtros automáticos contra ruído de cache/build |
| `scan_workspace_map` | Mapa de alto nível do PC: repositórios `.git`, grafos locais e pastas de PDFs |
| `get_everything_status` | Diagnóstico completo do HWND IPC, versões e binários |
| `manage_everything_index` | Controle do ciclo de vida (`start`, `save_db`, `reindex`) |

---

## Pré-requisitos e Instalação

```powershell
winget install voidtools.Everything voidtools.Everything.Cli
git clone https://github.com/scarabelotdev/everything-mft-mcp.git
cd everything-mft-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## Configuração nos Clientes MCP

Adicione no Claude Desktop, Cursor, Windsurf ou Antigravity:
```json
{
  "mcpServers": {
    "everything": {
      "command": "C:\\caminho\\para\\everything-mft-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\caminho\\para\\everything-mft-mcp\\server.py"]
    }
  }
}
```

---

## Solução de Problemas

- **IPC offline:** Abra o Everything uma vez para criar o índice inicial (~3 segundos) ou rode `manage_everything_index("start")`.
- **Caminho customizado do `es.exe`:** Defina `EVERYTHING_ES_PATH` ou `EVERYTHING_EXE_PATH` nas variáveis de ambiente.

---

## Licença

Licença MIT — veja [LICENSE](LICENSE).
