# Claude Code-plugins

Installerer pluginsene fra @theromanknox' opslag i Claude Code på din computer.

## Kør det

Kræver [Claude Code](https://code.claude.com/docs/en/setup) og [Git](https://git-scm.com/).

    git clone -b claude/wizardly-clarke-l599az https://github.com/Flaurits/LE-.git
    cd LE-/claude-plugins

- Windows: `powershell -ExecutionPolicy Bypass -File install.ps1`
- Mac/Linux: `./install.sh`

Genstart derefter Claude Code. `claude plugin list` viser, hvad der er installeret.

## Til og fra

`plugins.txt` bestemmer, hvad der er slået til. Dem, der er sat til `off`, installeres også,
men de styrer enten hele arbejdsgangen (gstack, BMAD, GSD, ECC), svarstilen (Ponytail, Caveman)
eller kører i baggrunden (Claude-Mem, Headroom). Slå dem til én ad gangen:

    claude plugin enable ponytail@ponytail

Kører du scriptet igen, slås alt med `off` fra igen. Ret `plugins.txt`, hvis et valg skal holde.

## Ekstra opsætning

| Plugin | Kræver |
| --- | --- |
| REA | Node.js |
| Graphify, BMAD | [uv](https://docs.astral.sh/uv/) |
| Last 30 Days | Python 3.12+. Nogle kilder kræver API-nøgler |
| Agent Reach | `uv tool install https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip`. Brug ikke `pip install agent-reach`; det er et andet projekt |
| Career Ops | `npx @santifer/career-ops init` laver en projektmappe til jobsøgningen |
| gstack | Bun, og Node.js på Windows. Kør `/gstack:gstack-setup` i Claude Code |
| Headroom | `uv tool install --python 3.13 "headroom-ai[all]"` |
| Claude-Mem | Node.js. Kør `npx claude-mem install`. Sender anonym statistik; slå det fra med `npx claude-mem telemetry disable` |

"Agent Skills" er en specifikation og ikke et plugin, så der er intet at installere: <https://agentskills.io>
