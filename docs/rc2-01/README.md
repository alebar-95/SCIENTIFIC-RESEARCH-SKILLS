# RC2-01 · Audit della baseline e proposta v2.0

**Decisione richiesta ad Alessandro.** La revisione indipendente ha confermato il trasporto di codice e dati nei due percorsi gestiti. Il parere tecnico è **CONDITIONAL GO** per avviare RC2-02 dalle correzioni di baseline, dopo approvazione esplicita. I contratti operativi e il Context Builder dipendono dai criteri di ingresso riportati nella roadmap. [Review di Claude Code](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7#pullrequestreview-6294715855) · [Ingresso in RC2-02](roadmap-e-adozione.md#ingresso-in-rc2-02)

| Lettura per decisione | Documento |
|---|---|
| Mandato originale del 10 dicembre 2026, 43.612 byte | [Programma di evoluzione](RESEARCH_CORE_v2_Programma_Evoluzione.md) |
| Confini, interfacce, esempi sintetici, compatibilità, alternative | [Architettura e contratti](architettura-e-contratti.md) |
| Stato alla baseline, componente, prova, gate e PR per requisito | [Matrice di tracciabilità](tracciabilita.md) |
| Prove eseguite, ricetta di trasporto, test futuri e benchmark | [Verifica e benchmark](verifica-e-benchmark.md) |
| WBS, adozioni, autorizzazioni, rischi e decisioni aperte | [Roadmap e adozione](roadmap-e-adozione.md) |
| Esito della review e ripresa dall’ultima revisione | [Checkpoint](checkpoint.md) |

## Revisione esaminata

Il 10 dicembre 2026 il checkout centrale pulito sul branch locale `work` e la HEAD remota `main` coincidevano a `e4302a2d490c4d28cbd579bf7ecdc447815df588`. Il branch di questa PR è `codex/rc2-01-audit-architettura`. La release stabile `research-core-v1.1.0` è stata pubblicata il 30 novembre sul commit `7814b38d104f9025868e05490a70ed1fdb4ca436`. Dal tag a `main` sono cambiati workflow, registro, mirror, rollout, relativi test e istruzioni di distribuzione. Gli alberi delle skill e il lockfile coincidono. [Baseline centrale](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/tree/e4302a2d490c4d28cbd579bf7ecdc447815df588) · [Release](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/releases/tag/research-core-v1.1.0)

Le PR centrali pertinenti erano già integrate. La #1 introduce il nucleo, la #2 formalizza D01 e la #3 introduce continuità e distribuzione v1.1.0. Le #4 e #5 intervengono sul registro. La #6 ripara le PR di distribuzione verificando anche il mirror già installato. All’avvio non risultavano PR centrali aperte per RC2-01. [#1](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/1) · [#2](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/2) · [#3](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/3) · [#4](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/4) · [#5](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/5) · [#6](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/6)

Il lock di schema 2 fissa RESEARCH-CORE 1.1.0 a `119a77045e194cbe8e49b3b43113b4303ccdf1f7`, con la 1.0.0 in `previous`. I 13 file correnti sono `SKILL.md`, la licenza proprietaria e 11 riferimenti. La seconda skill, `verification-before-completion` 7.0.2, contiene due file, MIT, all’upstream `obra/superpowers@22f0b463e7a5e579904dd6211a520321035526f7`. La verifica di provenienza ha confrontato inventari, byte, modi Git e revisioni fissate. Il validatore offline ha confermato entrambe le copie di entrambe le skill. Le altre candidate restano differite. [Lock](../../skills-lock.json) · [Fonte](../../skills/research-core/SKILL.md) · [Licenza](../../skills/research-core/LICENSE.txt) · [Audit delle candidate](../candidate-audit.md)

## Cosa si può riusare

Le priorità qui indicano ordine di dipendenza e impatto di un errore. Le prove e i criteri osservabili per ciascun ID sono nella [matrice](tracciabilita.md).

| Componente | Evidenza nella v1.1.0 | Lacuna osservata e riuso proposto | Priorità e rischio |
|---|---|---|---|
| Context Builder | `SKILL.md` instrada 11 riferimenti. `context-management` e `resource-management` regolano lettura e soglie | Manca una selezione eseguibile per task e revisione. Proiettare L0–L3 dalle fonti locali | Prima dipendenza. Omettere un dato essenziale falsa una decisione |
| Checkpoint Validator | `project-continuity` definisce identità, Git, evidenze, criteri e stato. Esiste una fixture LUX-P | `validate.py` valida pacchetti di skill. Un lettore dei checkpoint esistenti deve verificare campi, revisioni e riferimenti | Prima del riuso. Un checkpoint stantio può apparire valido |
| Handoff Builder | `cross-agent-handoff` e i template dei due host definiscono processo e fallback | Manca una vista derivata col prossimo passo e un riscontro del ricevente sullo SHA esatto | Insieme al validator. Rischio di perdita delle modifiche solo locali |
| Evidence Registry | Classi epistemiche, fonti, limiti e controlli in `scientific-audit`, `source-validation`, `simulation-validation` | Manca un indice interrogabile di claim, artefatti, dipendenze e supersessioni. Indicizzare ID locali | Prima del riuso. Rischio di promozione scientifica indebita |
| Run Fingerprint | `project-continuity` definisce i fattori. Il lock implementa SHA-256 per i file distribuiti | Manca la serializzazione del run e il confronto tra dominio, criteri e dipendenze. Riutilizzare la convenzione dei digest | Prima della cache. Rischio di riuso fuori dominio |
| Research Verify | `validate.py`, unit test e skill MIT forniscono controlli e disciplina di chiusura | Manca un report scientifico per controlli configurati nel progetto. Incapsulare comandi esistenti | Dopo i contratti. Uno skip interpretato come successo è bloccante |
| Task Router | `skill-routing`, `model-selection` e D01 definiscono ruoli e giudizio | Manca il controllo meccanico di ownership, dipendenze e percorsi in conflitto. Solo proposta di assegnazione | Con la roadmap. Rischio di doppia scrittura o autorevisione |
| Usage Tracker | `docs/benchmark.md` contiene rubriche e CSV appaiato. `resource-management` chiede misure osservabili | Manca la raccolta per run e il collegamento ai gate accettati. Estendere le colonne esistenti | Dopo i gate. Contatori mancanti o eterogenei distorcono il confronto |
| Research Roadmap Manager | Obiettivi e acceptance gate sono già nell’intake. D01 riserva il merge al responsabile | Manca un grafo requisito–WBS–gate–evidenza con controlli e vista derivata. Mappare roadmap e code canoniche | Con il router. Rischio di una seconda roadmap o di GO automatico |

L’inventario degli eseguibili versionati comprende `_cli.py`, `distribution.py`, `install.py`, `sync.py`, `validate.py`, `mirror.py` e `rollout.py`. La ricerca di implementazioni ha incluso i file gestiti, le suite e i due workflow della centrale. “Manca” indica assenza di quella funzione eseguibile in questo perimetro. I protocolli scientifici locali sono materia delle singole adozioni. [Script](../../scripts) · [Test](../../tests) · [Riferimenti](../../skills/research-core/references)

## Difetti aperti della baseline

I rilievi del 26–27 novembre, ripresi da Claude l’11 dicembre, riguardavano in origine l’adozione in MATERIA. Il controllo sulla v1.1.0 a `e4302a2` conferma tre lacune e una correzione parziale. Le prove indicate per RC2-02 sono criteri futuri. [Review indipendente, B1 e R1–R2](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7#pullrequestreview-6294715855)

| Rilievo | Stato alla baseline e riscontro | Copertura e prova richiesta |
|---|---|---|
| P1-1 · tipo di evidenza | **Aperto.** `SKILL.md` elenca quattro classi. Assunzione, stima, fatto attribuito a fonte e misura non hanno un tipo esplicito, e la lista include la validazione sperimentale come classe. [Evidence and closeout](../../skills/research-core/SKILL.md#evidence-and-closeout) | RC2-02 prima del Context Builder. V07 con tipi, stato di verifica ed esito del criterio separati. RC2-04 verifica la mappatura nel registro |
| P1-2 · identificativi di modello | **Parziale.** Continuità e handoff subordinano la persistenza alla policy locale. La regola non è esplicita nell’intake di `model-selection.md` e nei record generati. D31 di MATERIA prescrive `model_tier` e `reasoning_effort` nelle schede ed esclude che Claude scriva nomi o ID di modello nei file o nelle PR, salvo l’attribuzione nei commit richiesta dalla piattaforma. [Intake](../../skills/research-core/references/model-selection.md) · [Continuità](../../skills/research-core/references/project-continuity.md) · [D31](https://github.com/alebar-95/MATERIA/blob/d87ebdcd8f7d26bf1b1e7365cc5906acc6f41433/DOCUMENTATION/DECISIONS.md#d31--modello-negli-artefatti-della-repository) | RC2-02 per l’intake e il contratto. Fixture V12/V14 senza ID, da riusare per handoff, router, tracker e adozioni |
| P1-3 · verifica corrente e riuso | **Aperto nel corpo della skill.** `scientific-audit.md` già richiede freschezza quando prevista dal gate. Il corpo di `SKILL.md` invita al riuso e l’upstream MIT richiede una verifica fresca prima delle dichiarazioni di completamento. Manca una regola operativa comune. [Skill](../../skills/research-core/SKILL.md) · [Audit](../../skills/research-core/references/scientific-audit.md) · [Verifica MIT](../../skills/verification-before-completion/SKILL.md) | RC2-02 prima del Context Builder. V08 con verifica fresca obbligatoria anche a impronta identica. RC2-04/05 provano il riuso e la provenienza del check |
| P2-1 · copertura dell’inventario | **Aperto fuori dagli alberi gestiti.** Su una copia temporanea, `validate.py` ha restituito exit 0 con una skill estranea nelle tre radici esaminate e in una `.agents/skills` annidata. Un file estraneo dentro la copia gestita ha già prodotto exit 1. [Validatore](../../scripts/validate.py) · [Riproduzione](verifica-e-benchmark.md#controllo-dellinventario) | RC2-02 prima del runtime. V02/V15 verificano errore nella centrale, avviso per le skill locali estranee nei target ed errore per difformità nei file gestiti |

## Distribuzione osservata

`install.py` e `sync.py` usano `distribution.py`, la cui pianificazione confronta tutti i file con `current/previous` prima di scrivere. Controlla collisioni di nomi, link, copie locali divergenti e concorrenza. La sostituzione è atomica **per copia**. `rollout.py` distingue commit di automazione e di release, verifica provenienza, modi e byte nell’indice Git e limita il diff della PR. `mirror.py::TOOLKIT` gestisce soltanto `skills-lock.json` e `scripts/{_cli,distribution,install,sync,validate}.py`, oltre alle fonti delle skill riconosciute. Questo mirror viene aggiornato esclusivamente se già presente e verificabile. In un target vuoto sono arrivate soltanto `.agents/skills` e `.claude/skills`. Workflow centrale, test centrali e script di rollout restano nella centrale. [Distribuzione](../../scripts/distribution.py) · [Mirror](../../scripts/mirror.py) · [Rollout](../../scripts/rollout.py) · [Prova di trasporto](verifica-e-benchmark.md#prova-di-trasporto)

Il README descrive i cinque target come *inizialmente* disabilitati. Alla baseline il registro contiene cinque `enabled: true`. Abbiamo letto esclusivamente i metadati degli oggetti Git del pacchetto sui branch predefiniti. Per ogni SHA in tabella coincidono con la centrale i quattro alberi host, i due alberi canonici, il blob del lock e i cinque blob Python del toolkit. È un riscontro della versione presente a quei commit. La scoperta della skill, l’esecuzione nei due agenti e lo stato scientifico dei progetti richiedono altre prove. [Registro](../../distribution-targets.json) · [Procedura](../distribuzione-github.md)

| Target (branch `main`) | Commit interrogato | Codex, 10 dicembre · OID via API GitHub | Claude, 11 dicembre · riscontro indipendente |
|---|---|---|---|
| LUX-B4-WDM | `d9e8192cd72bf1fd42e6d4a47d190169e8c605b3` | copie host e mirror corrispondenti | accesso non disponibile dalla sessione di review |
| MATERIA | `d87ebdcd8f7d26bf1b1e7365cc5906acc6f41433` | copie host e mirror corrispondenti | alberi host e mirror confermati |
| SOL-INVICTUS | `db85097455cf4327e269011e1ee4ed3683b6957a` | copie host e mirror corrispondenti | alberi host e mirror confermati |
| SOL-INVICTUS-DASHBOARD | `8af2fcf82ab27d557dd8602cd419593a19651594` | copie host e mirror corrispondenti | alberi host e mirror confermati |
| SOLARIS | `f71c12e1c114b4fe640854e8edfc603787dab6a1` | copie host e mirror corrispondenti | alberi host e mirror confermati |

Per ripetere il confronto usare `git rev-parse <SHA-centrale>:<percorso>` nella centrale e confrontare con `oid` di `repository.object(expression:"<SHA-target>:<percorso>")` via API GitHub in lettura. Ad esempio l’albero RESEARCH-CORE vale `70e8f8c002b6fa3d6a20529c2922ce798526fff6` e quello MIT `fbdb5b2d1006c70f19d13d73e63b71db90620449`. I digest di sicurezza dei file restano i SHA-256 nel lock. Un job di distribuzione del 4 dicembre riporta successo per MATERIA. Il report di dettaglio scaricabile ha restituito HTTP 403 in questa sessione. Il riscontro degli alberi Git è indipendente dal report. [Run centrale](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/actions/runs/47329987331)

## Capacità degli host

| Superficie | Riscontro in RC2-01 | Fallback e prova di accettazione ancora richiesta |
|---|---|---|
| Codex Web | Osservato l’agente Codex su ambiente Cloud con terminale Linux, Git 2.56.1, Python 3.12.14, GitHub CLI 2.46.0, branch scrivibile e lettura GitHub privata. Letta la skill dal checkout. L’identità del client Web, i contatori token/quota e il livello selezionato non sono esposti | Da una sessione Web identificata verificare inventario, caso positivo/negativo ed esplicito, poi accesso a branch/SHA e comando installato |
| Codex locale | Il binario nel Cloud riporta `0.172.0-alpha.2`. La review riferisce che `debug prompt-input`, con lo stesso build, ha elencato la skill di progetto e tre voci in presenza di copie omonime | Verificare in sessione interattiva il percorso effettivamente caricato, l’invocazione esplicita, l’interprete e la ripresa |
| Claude Code Web | Il revisore su Claude Code Cloud ha letto PR e checkpoint e ha eseguito checkout e verifiche sullo SHA consegnato. È un riscontro parziale di V05 per il passaggio Codex→Claude | Completare V05 su sessione fresca per i casi di discovery, omonimia e assenza di accesso, oltre al passaggio inverso |
| Claude Code locale | La review riferisce attivazione attesa in 21/21 sessioni headless con 2.1.332 e 20/20 con 2.1.336, sulle cinque repository allora accessibili. Nel caso omonimo la copia personale ha prevalso | Ripetere la verifica in un checkout interattivo con build, directory di partenza e percorso selezionato registrati |

I conteggi storici headless hanno strumenti ridotti, un solo valutatore e nessun braccio di controllo. Il catalogo di Codex elenca candidati. V05 richiede evidenza del percorso effettivamente selezionato. [Review e limiti delle prove](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7#pullrequestreview-6294715855)

Su ogni superficie si registra la disponibilità di Git, filesystem, interprete, rete, metriche, hook e controlli di contesto. Se manca il terminale è utilizzabile il percorso Markdown con checkpoint e revisione manuali. Una verifica eseguibile resta `BLOCKED` finché un ambiente autorizzato può eseguirla sulla stessa revisione. [Template Codex](../../templates/AGENTS.md) · [Template Claude](../../templates/CLAUDE.md) · [Protocollo di attivazione](../benchmark.md)
