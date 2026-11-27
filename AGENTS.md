# AGENTS.md — Regole comuni agli agenti di SCIENTIFIC-RESEARCH-SKILLS

Regole condivise da Claude Code, Codex e ogni altro agente che lavora su questa repository. Le istruzioni specifiche di un agente stanno nel suo file, per esempio `CLAUDE.md`. Le decisioni del responsabile della ricerca sono in [docs/decisions.md](docs/decisions.md).

## Branch e pull request

- Ogni agente lavora su un proprio branch: `claude/<slug>` per Claude, `codex/<slug>` per Codex (D01).
- Gli agenti non approvano né uniscono le PR: il merge su `main` spetta al responsabile della ricerca (D01).
- Su un branch condiviso fra agenti sono vietati force push, rebase e riscrittura della storia (D01).

## Modifica diretta delle PR di Codex (D01)

- Claude legge le PR aperte da Codex e può aggiungere commit al loro branch senza richiesta caso per caso.
- Limiti: solo l'obiettivo e i file della PR. Un cambio di architettura o di ambito va in una PR separata.
- Prima di modificare, Claude legge commit e commenti recenti. Se Codex sta lavorando sul branch, Claude si coordina con un commento nella PR. Se il push è rifiutato perché Codex ha pushato nel frattempo, Claude fa il merge del remoto, mai un rebase.
- Ogni commit di Claude chiude con `Agent: Claude`. Dopo il push, Claude lascia nella PR un commento con le modifiche, i comandi eseguiti e gli esiti.
- I rilievi restano nella review della PR. I commit di Claude li rivede Codex prima del merge. Nessun agente approva le proprie modifiche.
- Codex aggiorna il branch con `git pull` prima di riprendere il lavoro.
