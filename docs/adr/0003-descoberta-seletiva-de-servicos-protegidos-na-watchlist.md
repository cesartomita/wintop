# ADR-0003: Descoberta Seletiva de Serviços Protegidos na Watchlist via SCM

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Como consequência direta do [ADR-0002](./0002-filtro-rapido-de-permissao-e-cache-de-processos.md), processos de contas privilegiadas (`NT Service`, `SYSTEM`) que recusam `OpenProcess` são isolados em `_denied_pids` quando o usuário abre o Windows Terminal sem Administrador.

Entretanto, a seção `[watchlist]` do `config.toml` monitora executáveis de infraestrutura que frequentemente rodam como serviços do Windows (por exemplo, `sqlservr.exe`, `dockerd.exe`, `postgres.exe`). Se esses PIDs fossem simplesmente ignorados em `_denied_pids`, a Watchlist os marcaria incorretamente como **`INATIVO [0]`** mesmo com o serviço rodando em produção.

---

## 2. Decisão

Implementar a descoberta seletiva de serviços protegidos via **Service Control Manager (SCM)** do Windows (`_discover_protected_watchlist_services()`):

1. Na inicialização do `SystemCollector` (e sempre que o `config.toml` for recarregado via tecla **`r`** com mudança na `watchlist`), o coletor itera sobre `psutil.win_service_iter()`.
2. Cruza `svc.binpath()` de cada serviço ativo que possui `pid > 4` contra as chaves normalizadas de `self._config.watchlist_lookup`.
3. **Exclusivamente** para esses poucos PIDs que casarem com a `watchlist` (tipicamente 1 ou 2 processos), o coletor instancia `psutil.Process(spid)` com a flag **`use_oneshot=True`** no `_CachedProc` e remove o PID de `_denied_pids`.
4. Durante `_collect_processes()`, apenas entradas com `use_oneshot=True` executam dentro do gerenciador de contexto `with proc.oneshot():` para ler CPU%, RSS e `io_counters()` usando o fallback nativo de snapshot do kernel do `psutil`.

---

## 3. Alternativas Consideradas

- **Exigir que o usuário sempre rode o Windows Terminal como Administrador:** Rejeitado por atrito de usabilidade e por violar a conveniência esperada de uma ferramenta CLI cotidiana.
- **Ativar `use_oneshot=True` para todos os PIDs em `_denied_pids`:** Rejeitado porque faria `NtQuerySystemInformation` rodar ~150 vezes por ciclo, destruindo o orçamento de `< 0,50%` CPU.

---

## 4. Consequências

### Positivas
- Serviços críticos de banco de dados e containers configurados na Watchlist exibem número real de instâncias, `Σ CPU%`, `Σ RAM` e `Σ DISCO` mesmo sem elevação de privilégios.
- O custo extra de `_proc_info()` (~5 ms) é pago apenas para os 1–2 PIDs específicos da Watchlist, mantendo a média de CPU abaixo de `0,35%`.

### Negativas / Trade-offs
- Se um serviço da Watchlist for iniciado *após* a abertura do `wintop` sob conta protegida, será necessário pressionar **`r`** (hot-reload) caso o PID ainda esteja bloqueado para `OpenProcess` e precise ser descoberto novamente pelo SCM (ou alterar `watchlist` / reiniciar).

---

## 5. Referências e Pontos no Código

- Descoberta via SCM (`_discover_protected_watchlist_services`): [`collectors.py`](../../collectors.py)
- Configuração `[watchlist]` e normalização `_normalize_exe_key`: [`config.py`](../../config.py), [`config.toml`](../../config.toml)
