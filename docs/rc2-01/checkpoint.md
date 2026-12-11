# Checkpoint RC2-01 · Esito della revisione

La review indipendente di Claude Code è stata pubblicata l’11 dicembre 2026 sul commit `457756312fe4c510126027bd6f5cb0d628451696`. Claude ha riprodotto i controlli di baseline, il trasporto da entrambi i percorsi gestiti e i vettori delle impronte. Il checkout da Claude Code Cloud attesta l’accesso del ricevente a quel commit. [Review](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7#pullrequestreview-6294715855) · [Mandato](RESEARCH_CORE_v2_Programma_Evoluzione.md)

| Identità e stato | Valore |
|---|---|
| Run, date, autore | `RC2-01/audit-1`, 10 dicembre 2026 UTC. Riscontro alla review l’11 dicembre. Agente Codex con terminale Cloud |
| Baseline, tag | `main@e4302a2d490c4d28cbd579bf7ecdc447815df588`, `research-core-v1.1.0@7814b38d104f9025868e05490a70ed1fdb4ca436` |
| Branch / PR | [PR #7](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7), `codex/rc2-01-audit-architettura` verso `main` |
| Revisione condivisa | `4577563` per il parere di Claude. Lo SHA completo della risposta documentale è nella descrizione della PR. Verificare il delta e l’head corrente |
| Stato Git del dossier | Nove file Markdown nel diff dalla baseline. Il branch pubblicato contiene i file necessari alla ripresa |
| MODELLO | Audit iniziale con Codex basato su GPT-6. Per il riscontro alla review, GPT-6.2 Sol effettivamente disponibile. Il ricevente dichiara il proprio modello secondo la policy applicabile |
| LIVELLO DI RAGIONAMENTO | Consigliato Extra High o massimo disponibile per l’audit. Livello effettivo del riscontro non esposto |
| Metodo | `research-core` e `verification-before-completion`, contesto selettivo su review, baseline, regola D31 e fixture di inventario |
| Proprietà | Codex è autore della proposta documentale. Claude è revisore indipendente. Alessandro decide il gate ed eventuale RC2-02. Si applica D01 a questa PR |
| Esito tecnico | CONDITIONAL GO. B1 trattato nel dossier e nella matrice. R1–R4 e M1–M3 tradotti in contratti, prove e limiti. P1-1, P1-3 e P2-1 richiedono le correzioni iniziali prima del Context Builder |
| Decisione | Approvazione di Alessandro in attesa. Compatibilità interattiva completa, benefici di consumo, budget e priorità locali da verificare nei gate previsti |

### Prima lettura

Da un clone della centrale con accesso alla PR, registrare l’head remoto. Se manca un checkout dedicato, i comandi seguenti ne creano uno in un percorso libero. Confrontare `git rev-parse HEAD` con `headRefOid` prima di leggere il diff. Su una superficie senza terminale aprire in GitHub **Commits** e **Files changed** allo stesso SHA. Se branch o oggetti richiesti sono inaccessibili, registrare `BLOCKED` e il locator mancante.

```sh
gh pr view 7 --repo alebar-95/SCIENTIFIC-RESEARCH-SKILLS --json number,url,baseRefName,headRefOid
git fetch origin refs/pull/7/head
git worktree add --detach ../rc2-01-review FETCH_HEAD
cd ../rc2-01-review
git rev-parse HEAD
git status --short --branch
git diff --name-status e4302a2d490c4d28cbd579bf7ecdc447815df588...HEAD
git diff --name-status 457756312fe4c510126027bd6f5cb0d628451696..HEAD
python3 -B -c "from hashlib import sha256; from pathlib import Path; print(sha256(Path('docs/rc2-01/RESEARCH_CORE_v2_Programma_Evoluzione.md').read_bytes()).hexdigest())"
python3 -B scripts/validate.py
python3 -B scripts/sync.py --dry-run
python3 -B -m unittest discover -s tests -v
```

Digest SHA-256 attesi: mandato `3f6202853159f16a18659d4b3eb13bd659e8d0e03c86cc01e276408dac067c4a`, lock `3c4ddeb8bb5f7ea1643b178c48d75c2caa8479c7d1a41d5b693759b0d5d52c7b`, registro `4603d1541434321f85c5da98697b8eb3193a61d7b8d8bd24c595a9dd7957ff77`. Attesi due pacchetti in due destinazioni, quattro `unchanged` e 27 test `OK`. I byte originali del mandato conservano cinque interruzioni Markdown con doppio spazio finale. [Audit e stato dei target](README.md) · [Prova di trasporto ripetibile](verifica-e-benchmark.md#prova-di-trasporto)

**Prossima azione.** Alessandro decide sulla PR #7 e sull’avvio di RC2-02. Dopo l’approvazione riprodurre nella centrale i casi P1-1, P1-3 e P2-1 sulla baseline accettata, introdurre le correzioni e verificare gli attesi prima del Context Builder. Portare nel profilo minimo il rispetto di D31 e lo stato del budget quando l’unità è differente. [Ingresso in RC2-02](roadmap-e-adozione.md#ingresso-in-rc2-02) · [Matrice](tracciabilita.md)
