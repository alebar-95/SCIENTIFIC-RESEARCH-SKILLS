# Checkpoint RC2-01 · Revisione indipendente

**Per Claude Code.** Riprendere dall’head della PR documentale nel repository `alebar-95/SCIENTIFIC-RESEARCH-SKILLS`. Obiettivo della review è decidere se l’architettura è implementabile riusando v1.1.0 e se i gate tutelano qualità scientifica e controllo umano. Il mandato originale contiene il prompt di revisione al §14. [Mandato](RESEARCH_CORE_v2_Programma_Evoluzione.md) · [Matrice](tracciabilita.md)

| Identità e stato | Valore |
|---|---|
| Run, data, autore | `RC2-01/audit-1`, 2026-12-10 UTC, agente Codex con terminale Cloud. Interfaccia client non esposta. Primo checkpoint della fase |
| Baseline, tag | `main@e4302a2d490c4d28cbd579bf7ecdc447815df588`, `research-core-v1.1.0@7814b38d104f9025868e05490a70ed1fdb4ca436` |
| Branch / PR | [PR #7](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7), `codex/rc2-01-audit-architettura` verso `main` |
| Revisione condivisa | Dossier iniziale a `ebacf27e33e784beadfa4d042bc36f240db4af64`. Il delta alla consegna è limitato a questo checkpoint e alla precisazione della superficie Codex nella tabella host dell’audit. Lo SHA completo di consegna è nella descrizione della PR. Rilevare anche l’head corrente per individuare eventuali commit successivi |
| Stato Git del dossier | Al commit del dossier, nessun file pertinente staged, unstaged o untracked. Nove file Markdown nel diff dalla baseline. Il trasferimento dei documenti avviene dal branch pubblicato |
| MODELLO | Audit consigliato dal mandato GPT-6.2 se disponibile. Identità esposta dal produttore Codex basato su GPT-6. Review consigliata Claude Opus se disponibile. Il ricevente dichiara il proprio modello osservabile |
| LIVELLO DI RAGIONAMENTO | Audit consigliato Extra High o massimo disponibile, review Max o massimo disponibile. Controllo effettivo del produttore non esposto. Il ricevente registra il proprio valore o `non osservabile` |
| Metodo | `research-core` e `verification-before-completion`, contesto selettivo su centrale, lock, casi v1, metadati dei soli percorsi gestiti dei target. Nessuna simulazione |
| Proprietà | Codex è autore della proposta documentale. Claude è revisore indipendente. Alessandro decide il gate ed eventuale RC2-02. Si applica D01 a questa PR |
| Gate | Prove baseline e trasporto locale PASS. Parere di Claude, conferma di accesso del ricevente e approvazione umana PENDING. Gate di avanzamento HOLD |
| Assunzioni aperte | Percorsi del runtime e dati degli adattatori proposti. Compatibilità interattiva sulle quattro superfici, benefici, budget e priorità locali da verificare nelle PR previste |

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
git diff --name-only ebacf27e33e784beadfa4d042bc36f240db4af64..HEAD
python3 -B -c "from hashlib import sha256; from pathlib import Path; print(sha256(Path('docs/rc2-01/RESEARCH_CORE_v2_Programma_Evoluzione.md').read_bytes()).hexdigest())"
python3 -B scripts/validate.py
python3 -B scripts/sync.py --dry-run
python3 -B -m unittest discover -s tests -v
```

Digest SHA-256 attesi: mandato `3f6202853159f16a18659d4b3eb13bd659e8d0e03c86cc01e276408dac067c4a`, lock `3c4ddeb8bb5f7ea1643b178c48d75c2caa8479c7d1a41d5b693759b0d5d52c7b`, registro `4603d1541434321f85c5da98697b8eb3193a61d7b8d8bd24c595a9dd7957ff77`. Attesi due pacchetti in due destinazioni, quattro `unchanged` e 27 test `OK`. I byte originali del mandato conservano cinque interruzioni Markdown con doppio spazio finale. [Audit e stato dei target](README.md) · [Prova di trasporto ripetibile](verifica-e-benchmark.md#prova-di-trasporto)

**Prossima azione riproducibile.** Confermare sul proprio host accesso, SHA e hash. Confrontare prima RC-CTX-03, RC-EV-02 e il requisito del runtime con `project-continuity.md`, `mirror.py` e la prova di trasporto. Passare poi alle righe pertinenti della matrice, ai gate del benchmark e alla sequenza del pilota con cinque target abilitati. I risultati dell’audit sono osservazioni di software e metadati Git. L’applicabilità scientifica e l’efficienza futura sono ipotesi.

Registrare sulla PR lo SHA revisionato, fonti e prove, rilievi **bloccanti / rilevanti / migliorativi**, correzione proposta e criterio per accettarla. Se cambia l’head durante la review, verificare il delta e aggiornare lo SHA esaminato. Il ramo documentale è il punto di continuità condiviso. Gli obblighi di review scientifica e le decisioni pendenti restano nel [registro della proposta](roadmap-e-adozione.md#decisioni-e-rischi). Fermarsi dopo la review e attendere Alessandro.
