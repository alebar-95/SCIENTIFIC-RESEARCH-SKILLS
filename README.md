# RESEARCH-CORE

Agent Skill proprietaria per la ricerca scientifica e ingegneristica in Codex e Claude Code. La skill guida l'impostazione delle attività, il riuso selettivo delle evidenze, la verifica numerica, la compattazione e la ripresa della ricerca. Le istruzioni interne sono in inglese. [Skill e riferimenti](skills/research-core/SKILL.md)

I progetti di riferimento sono SOL INVICTUS COMPUTE e DIGITAL, LUX-P, LUX-N, LUX-All-in, SOLARIS, MATERIA e MES. Il nucleo metodologico si usa con i simulatori, i dati e i permessi del singolo progetto.

Il lock di questo checkout fissa RESEARCH-CORE `2.0.0`. Il pacchetto integra contesto selettivo, checkpoint e handoff, verifica delle evidenze, gestione di roadmap e task e misurazione dei consumi. [Release pubblicate](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/releases) · [Audit e architettura](docs/rc2-01/README.md) · [Checkpoint RC2-07](docs/rc2-07.md) · [Pilota RC2-08](docs/rc2-08.md) · [Preflight RC2-09](docs/rc2-09.md)

## Utilizzo dal Web

1. **GitHub Web.** Apri il branch o la revisione che contiene questa release. Le copie sono già versionate e presenti in `.agents/skills/` e `.claude/skills/`. Per distribuire a un progetto autorizzato via browser, trasferisci entrambe le directory preservando la struttura interna, i file di licenza e i byte oppure usa il checkout di questa repository come progetto. Se importi il pacchetto in un'altra repository, conserva anche `skills/`, `skills-lock.json` e `scripts/` per poterlo verificare e sincronizzare. GitHub Web consente di ispezionare e proporre modifiche. Per rigenerare le copie, usa il terminale di un task Web o trasferisci gli stessi file su tutte le destinazioni e fai eseguire la verifica a GitHub Actions.
2. **Codex Web.** Collega questa repository all'ambiente e avvia il task dalla radice sul branch desiderato. Chiedi l'attività di ricerca. Se la skill non appare nell'inventario, chiedi di leggere esplicitamente `.agents/skills/research-core/SKILL.md` dal checkout.
3. **Claude Code Web.** Collega la stessa revisione, avvia dalla radice e chiedi l'attività di ricerca. Se disponibile, invoca `/research-core`; il fallback è chiedere di leggere `.claude/skills/research-core/SKILL.md` dal checkout.
4. Se vuoi un richiamo nelle istruzioni del progetto, integra [AGENTS.md](templates/AGENTS.md) e [CLAUDE.md](templates/CLAUDE.md) nelle istruzioni esistenti alla radice. Il rilevamento implicito dipende dalla superficie, dalla configurazione e dal modello. I casi inclusi permettono di verificare il comportamento su ciascun host.

[Formato Agent Skills](https://agentskills.io/specification) · [Codex Skills](https://developers.openai.com/codex/skills) · [Claude Code Skills](https://code.claude.com/docs/en/skills)

## Distribuzione automatica

La repository centrale verifica e distribuisce le versioni approvate tramite pull request distinte per progetto. Il registro contiene i cinque progetti verificati su GitHub, tutti inizialmente disabilitati. Il flusso parte da una release stabile approvata oppure manualmente con dry-run. L'attivazione in produzione richiede un test reale su un progetto autorizzato. [Configurazione e prova interamente da GitHub Web](docs/distribuzione-github.md)

## Verifica e sincronizzazione

Richiede Python 3.10+ per gli script, dalla libreria standard. In Windows usa `python` o `py -3` se `python3` non è registrato. Nessun servizio è necessario per sviluppare questa repository.

```sh
python3 -B scripts/validate.py
python3 -B -m unittest discover -s tests -v
python3 -B scripts/install.py --dry-run
python3 -B scripts/sync.py --dry-run
```

`install.py` completa le installazioni mancanti. `sync.py` installa o aggiorna le copie che corrispondono integralmente alla release corrente o a una precedente già autorizzata. Gli script controllano tutte le destinazioni prima di scrivere, preservano le skill estranee al lockfile e segnalano divergenze, file aggiuntivi e link. Rieseguire lo stesso comando dopo un successo mantiene i file identici. Il flag `--target <directory-esistente>` permette la distribuzione a un progetto autorizzato. `validate.py` è sempre in sola lettura e accetta anche `--dry-run`.

Gli aggiornamenti sono applicati per singola copia. Dopo un errore, risolvi la causa segnalata e riesegui `sync.py`. Un'interruzione forzata può lasciare il lock `.research-core-sync.lock` e il temporaneo `.research-core-*` sotto una delle destinazioni. Verifica che il processo sia terminato e preserva eventuali copie `previous` prima di rimuovere il lock e riprovare. Per un conflitto locale, conserva le modifiche, confrontale con la fonte e sposta la copia conflittuale in un percorso di backup prima di sincronizzare.

## Preparare un aggiornamento

1. Modifica la fonte in `skills/` e committa la versione canonica. Per una skill esterna usa il commit upstream approvato ed esegui prima l'audit.
2. Sposta il record `current` approvato in `previous` e registra il nuovo `current` con origine, path upstream, commit completo, versione, licenza e digest SHA-256 di **ogni** file. Il commit della fonte precede quello del lockfile, evitando dipendenze circolari. Gli hash coprono esattamente i byte e l'insieme dei file. Git preserva LF tramite `.gitattributes`.
3. Esegui `sync.py --dry-run`, `sync.py`, `validate.py` e i test. Committa lockfile e copie nella stessa modifica. I validatori lavorano offline. La provenienza dal commit upstream si verifica in sede di revisione confrontando i file fissati.
4. Rivedi tutte e tre le copie, i testi licenza e la matrice di audit. Il protocollo di benchmark si esegue separatamente con i modelli e gli strumenti effettivamente disponibili.

**Limiti della prima release.** Le skill differite non sono distribuite e i pacchetti scientifici non sono prerequisiti della distribuzione. Lo smoke test della scoperta automatica richiede sessioni reali in entrambi gli host. Il validatore controlla il sottoinsieme di frontmatter usato dall'inventario approvato. La CI definisce una matrice Linux, macOS e Windows. I test di compattazione inclusi sono casi comportamentali da provare sugli host. I comandi e gli hook variano per superficie. La skill non installa hook. Il benchmark è un protocollo da eseguire e non contiene misure di risparmio.

[Audit delle candidate](docs/candidate-audit.md) · [Protocollo benchmark e attivazione](docs/benchmark.md) · [Changelog](CHANGELOG.md)

Per i controlli host sono stati consultati la specifica Agent Skills e i sorgenti ufficiali dei due host. [Specifica Agent Skills](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx) · [Codex CLI](https://github.com/openai/codex/blob/main/codex-rs/tui/src/slash_command.rs) · [Changelog Claude Code](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)
