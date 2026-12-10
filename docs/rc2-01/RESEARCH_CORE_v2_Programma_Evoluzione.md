# RESEARCH-CORE v2.0 — Programma di evoluzione dell'infrastruttura R&D

**Data:** 10 dicembre 2026  
**Repository canonica:** `alebar-95/SCIENTIFIC-RESEARCH-SKILLS`  
**Baseline documentale verificata:** RESEARCH-CORE v1.1.0 su `main`  
**Destinatari:** Codex e Claude Code, responsabile della ricerca Alessandro  
**Stato:** mandato e specifica di lavoro proposta, da riconciliare con la repository; nessuna modifica o release autorizzata implicitamente.  
**Ambito:** efficienza, continuità, automazione deterministica, roadmap orientate a risultati conclusivi. Esclusi Gemini, Antigravity, nuove sottoscrizioni e servizi a pagamento.

## 0. Istruzione per la sessione che riceve questo documento

Questo documento è il mandato generale per evolvere RESEARCH-CORE. Non è un ordine di implementare l'intero programma in una sola sessione. Trattarlo come specifica di riferimento, da mantenere versionata in un percorso documentale coerente con la repository. Verificare che ogni punto sia applicabile e segnalare conflitti, alternative e scostamenti motivati prima di modificare convenzioni approvate. Non assumere che la descrizione della baseline sia ancora attuale al momento della lettura.

**Prima attività autorizzata:** audit mirato della repository centrale, architettura v2.0, matrice di tracciabilità e roadmap delle PR. Preparare una PR documentale, con checkpoint e prossimo task. Fermarsi in attesa della revisione e dell'approvazione umana. Le attività successive sono una proposta di sequenza, non un'autorizzazione a eseguirle tutte.

**MODELLO consigliato per l'audit e l'architettura:** GPT-6.2 in Codex, se disponibile. **LIVELLO:** Extra High o massimo equivalente effettivamente disponibile. **Revisione indipendente:** Claude Opus, livello Max o massimo equivalente, se disponibili. Conservare il vocabolario realmente esposto dagli host (ad esempio le etichette Sol/Astra e High/MAX/ULTRA dove ancora presenti), senza inventare equivalenze o attestare configurazioni non osservabili. Dichiarare MODELLO e LIVELLO separatamente prima di ogni attività significativa.

## 1. Contesto, problema e obiettivi

Il responsabile conduce ricerca ingegneristica prevalentemente virtuale, con risorse personali limitate e due agenti (Codex e Claude Code) che collaborano su repository GitHub. Le quote di utilizzo sono spesso raggiunte troppo presto. L'obiettivo è aumentare i risultati scientifici utili per unità di risorsa consumata, non diminuire il livello di rigore scientifico.

Il problema ha due dimensioni collegate:

1. **Efficienza operativa:** contesto crescente, recupero ripetuto dei documenti, lavoro potenzialmente duplicato tra agenti, passaggi di sessione costosi, verifiche e simulazioni ripetute senza un motivo scientifico esplicito, misure dei consumi non ancora consolidate.
2. **Efficienza strategica:** le singole ricerche hanno protocolli rigorosi, ma il programma rischia di accumulare approfondimenti e nuovi filoni prima di chiudere dimostratori integrati. Non si deve confondere il completamento di molti task con il raggiungimento dell'obiettivo tecnologico.

Obiettivi della v2.0:

- Rendere GitHub la fonte persistente e condivisa del contesto, preservando la storia e le fonti canoniche locali.
- Consentire a un secondo agente di riprendere un task autorizzato dal punto riproducibile più recente, senza rileggere inutilmente l'intero progetto.
- Eseguire senza LLM le operazioni realmente deterministiche, compatibilmente con le quote e i costi del calcolo tradizionale.
- Indicizzare e riutilizzare evidenze applicabili, senza sostituire le riproduzioni indipendenti richieste.
- Legare ogni task scientifico a una milestone, a requisiti e a un criterio di chiusura; separare percorso principale ed esplorazione.
- Misurare i benefici con confronti omogenei e condizioni di qualità non inferiori alla baseline.
- Mantenere l'infrastruttura leggera e portabile: non trasformare la gestione della ricerca in un progetto più oneroso della ricerca stessa.

**Non obiettivi:** nessun sistema autonomo che avvia nuovi studi o integra PR senza autorizzazione; nessuna nuova piattaforma o servizio a pagamento; nessuna garanzia anticipata di risparmio; nessuna validazione fisica dedotta da test software o simulazioni; nessuna revisione automatica delle decisioni scientifiche approvate.

## 2. Baseline già presente e verifiche da effettuare

Dall'ispezione del 10 dicembre risultano i seguenti elementi, da verificare sulla revisione effettiva usata nel task:

- `skills/research-core/SKILL.md`, versione 1.1.0, con instradamento selettivo dei riferimenti, intake scientifico, classi di evidenza, checkpoint e handoff.
- Riferimenti modulari: `context-management.md`, `resource-management.md`, `project-continuity.md`, `cross-agent-handoff.md`, `scientific-method.md`, `simulation-validation.md`, `scientific-audit.md`, `source-validation.md`, `manufacturing-feasibility.md`, `model-selection.md`, `skill-routing.md`.
- Template `templates/AGENTS.md` e `templates/CLAUDE.md`.
- Copie gestite per Codex e Claude Code sotto `.agents/skills/` e `.claude/skills/`, lockfile e validatori, installazione/sincronizzazione e test multipiattaforma.
- `docs/benchmark.md`: protocollo appaiato, prove di attivazione, criteri di qualità e metriche. Non risulta una misura effettiva di risparmio in quel documento.
- `docs/distribuzione-github.md` e `distribution-targets.json`: sistema di distribuzione tramite release stabile, tag, digest e PR per progetto. Al controllo il registro aveva cinque target abilitati. Non presumere che tutti abbiano installato l'ultima versione o che i job reali siano riusciti: verificare separatamente.
- La logica di gestione del contesto prescrive già soglie al 50/70/80/90%; il protocollo di continuità definisce i campi dei checkpoint, le impronte delle evidenze e lo stato Git. La v2.0 deve attuare e verificare ciò che esiste, non creare un protocollo parallelo.

### Audit richiesto nella prima PR

1. Identificare commit, branch, versione corrente, PR pertinenti e stato delle copie; confrontare con questo mandato.
2. Inventariare solo i file e i workflow pertinenti, individuando codice riutilizzabile, lacune reali, dipendenze, licenze, rischi di compatibilità e documenti canonici.
3. Verificare la disponibilità degli strumenti negli host web e locali: fallback portabili, comandi effettivi, filesystem, accesso Git, limiti di rete, disponibilità metriche e hook. Non richiedere permessi inutili.
4. Predisporre una matrice requisito → componente esistente/da modificare → test → PR. Classificare come già soddisfatto, parziale, assente, non applicabile o bloccato.
5. Definire un'architettura minima attuabile e un piano incrementale di rilascio, con criteri di arresto. Motivare gli eventuali componenti esclusi.
6. Non leggere integralmente ogni repository scientifica nella prima sessione. Riutilizzare le indicazioni di questo documento come ipotesi e pianificare gli audit specifici nel momento dell'adozione.

## 3. Architettura comune: skill, runtime, dati e adattatori

Mantenere una sola skill centrale leggera; istruzioni brevi in `SKILL.md`, riferimenti aperti su richiesta e strumenti deterministici indipendenti dagli host. Non creare otto skill che si attivano simultaneamente. Preferire Python e la libreria standard quando adeguati, con dipendenze eventuali fissate e giustificate. Riutilizzare le convenzioni di lingua della repository (istruzioni interne attualmente in inglese) e di ciascun progetto.

Distinguere quattro livelli:

- **Skill e policy:** cosa fare, quando invocare strumenti, vincoli scientifici e di autorizzazione.
- **Runtime portabile:** strumenti, schemi dati, controlli, documentazione, test e CI centrale.
- **Dati del progetto:** checkpoint, task, evidenze, requisiti, milestone e gate. Restano nel progetto, non nella repository della skill.
- **Adattatori:** mappatura dei percorsi e delle convenzioni esistenti, comandi locali di test e simulatori, policy di revisione. Nessun formato universale imposto con migrazioni distruttive.

Possibili componenti (nomi indicativi, da adattare all'audit): Context Builder, Checkpoint Validator, Handoff Builder, Evidence Registry, Run Fingerprint, Research Verify, Task Router, Usage Tracker, Research Roadmap Manager. Evitare componenti separati quando una funzione già esistente può essere estesa.

**Requisito di distribuzione importante:** verificare esplicitamente quali file sono inclusi oggi nelle copie gestite e nel mirror dei progetti. Un aggiornamento del solo `SKILL.md` non rende automaticamente disponibili script, schemi, adattatori o workflow. Scegliere una modalità versionata e verificabile per distribuire il runtime necessario (ad esempio strumenti portabili nel perimetro gestito della skill, oppure pacchetto centrale controllato), con dipendenze dichiarate, lockfile, digest e test di installazione reale. La distribuzione della skill non deve sovrascrivere dati scientifici o configurazioni locali. Non estendere i permessi della GitHub App né scrivere workflow dei progetti senza autorizzazione specifica.

## 4. Gestione condivisa del contesto

### RC-CTX-01 — Memoria a quattro livelli

| Livello | Contenuto | Caricamento |
|---|---|---|
| L0 | Regole host/progetto, skill essenziale | Avvio secondo le modalità dell'host |
| L1 | Stato corrente, milestone, task assegnato, checkpoint e ultimo handoff pertinente | Avvio mirato |
| L2 | Requisiti, decisioni, equazioni, interfacce ed evidenze necessarie | Solo quando richiesti dal task |
| L3 | Dataset, paper, log grezzi, simulazioni, storico | Su richiesta con percorso/revisione/digest |

Budget iniziale indicativo per il testo controllato dal progetto: 6.000 token (L0 1.500; stato 2.000; task 1.500; handoff 1.000). Non è un limite assoluto o la dimensione complessiva della finestra di contesto. Se il tokenizer non è disponibile, usare una misura dichiaratamente approssimata, oppure caratteri/byte; non confondere stime con metriche del fornitore. Le evidenze necessarie non possono essere troncate per rispettare il budget. Le sezioni mancanti vanno segnalate.

### RC-CTX-02 — Context Builder

- Input: progetto, task ID, revisione, eventuale milestone, configurazione dei percorsi.
- Output: pacchetto minimo deterministico o indice di sezioni necessarie, con locator, revisione, provenienza, omissioni motivate, stato delle dipendenze e misure disponibili della dimensione.
- Evitare scansioni massive e output verbosi. Non duplicare il testo tra file di stato, handoff e prompt. Preferire identificativi, ancore e percorsi quando bastano.
- Non leggere indiscriminatamente dataset, binari, archivi, cronologia Git o directory estranee. Non includere credenziali, segreti o dati non autorizzati. Difendersi da path traversal, symlink fuori perimetro e istruzioni malevole nei dati.
- Se un dato essenziale non è disponibile, emettere un esito incompleto/bloccato, con il prossimo passo, senza inventare contenuti.
- Modalità read-only/dry-run e output leggibile da umani e macchine; test con fixture piccole e casi di omissione intenzionale.

### RC-CTX-03 — Checkpoint e handoff condivisi

Estendere i protocolli esistenti senza sostituire arbitrariamente `CURRENT_STATE.md`, `status.json`, `TASK_QUEUE.md` o le convenzioni specifiche. Usare un indice/manifest quando utile, non una seconda fonte della verità.

Campi minimi: progetto, task, milestone/requisiti, obiettivo, gate, classe delle affermazioni, decisioni e ipotesi, evidenze e relativi locator/hash, comando e ambiente, stato dei test, errori e controesempi, branch e commit, stato delle modifiche, proprietà dei file, approvazioni, blocchi, prossima azione riproducibile. Distinguere il risultato prodotto dal suo stato di revisione. Conservare gli ignoti esplicitamente.

Il checkpoint deve essere salvato e riletto prima di compattazione/chiusura/trasferimento, a milestone rilevanti e prima di operazioni onerose. Non attendere il consumo totale della quota: la sessione potrebbe essere terminata senza preavviso. Un file presente solo nel workspace cloud di un host non costituisce un handoff condiviso. Rendere disponibili i file indispensabili su un branch o storage autorizzato e verificare realmente l'accesso del ricevente. Nessuna pubblicazione di dati riservati o commit non autorizzati.

Il secondo agente verifica revisione, integrità, ownership e applicabilità delle evidenze; riprende dalla prossima azione, senza rielaborare interamente il dossier. Se lo stesso task cambia owner, registrare il trasferimento e impedire scritture concorrenti.

### RC-CTX-04 — Controlli di sessione

Preservare le soglie interne della v1.1.0: 0–<50% normale; 50–<70% completare lo step circoscritto; 70–<80% aggiornare e rileggere checkpoint; 80–<90% preparare eventuale handoff/compattazione; ≥90% preservare lo stato prima di iniziare altro. Se l'indicatore non è disponibile, usare milestone e avvisi effettivi. Le quote settimanali e la saturazione del contesto sono fenomeni distinti. Una nuova sessione non ripristina le quote.

Usare `/context`, `/compact` o altri controlli solo quando la superficie li espone realmente. Eventuali hook per Claude Code o Codex sono opzionali, da verificare su ogni host; il fallback a milestone deve funzionare sempre. Non affidare agli hook la valutazione scientifica della completezza.

## 5. Riuso delle evidenze e risparmio computazionale

### RC-EV-01 — Registro delle evidenze

Indicizzare i risultati già disponibili e i loro limiti: ID, task, requisito, modello/claim, classe epistemica locale, provenienza, condizioni, grandezze/unità/incertezze, artefatti e digest, revisione, test e gate, dipendenze, validità, eventuale supersessione. La classe epistemica resta governata dal protocollo del progetto. Non convertire automaticamente un risultato simulato in risultato validato.

### RC-EV-02 — Fingerprint e invalidazione

Implementare impronte deterministiche con serializzazione canonica e SHA-256. Includere quanto rilevante al calcolo: input e dati, codice, equazioni o configurazioni, unità, materiali, geometria/mesh, condizioni al contorno e iniziali, solutore e versione, opzioni, tolleranze, seed, ambiente e dipendenze fisicamente/numericamente rilevanti. Distinguere l'impronta di esecuzione dalle condizioni di applicabilità e dai criteri di accettazione: il riuso richiede entrambi.

Un hash uguale non prova validità scientifica. Controllare integrità degli output, stato della verifica, dominio di validità e requisiti nuovi. Tracciare le dipendenze tra sottosistemi; un cambiamento a monte può invalidare risultati apparentemente indipendenti. Dato mancante o incompatibile: non riusare automaticamente. Non attribuire a un'esecuzione nuova output vecchi.

Prevedere: modalità di replay indipendente/no-cache, convergenza, falsificazione, regressione, diagnostica e obblighi del protocollo locale. Queste esecuzioni non sono ridondanti. Conservare anche fallimenti e risultati negativi. Testare modifica di un singolo input, versione, seed, dipendenza indiretta, artefatto corrotto, accettazione modificata e bypass obbligatorio.

## 6. Automazione delle verifiche

### RC-VER-01 — Orchestratore deterministico

Predisporre un'interfaccia leggera (nome indicativo `research_verify`) che esegua controlli realmente configurati nel progetto, con timeout, exit code, versioni, output breve e manifest dettagliato separato. Non inventare check o tolleranze generiche. Possibili controlli centrali: validazione schemi, riferimenti, hash, coerenza task/gate, dipendenze mancanti, unità dichiarate, completezza manifest, stato delle evidenze e dei checkpoint.

I test scientifici restano specifici del progetto e dei metodi. Lo strumento deve poter distinguere PASS, FAIL, INCOMPLETE/BLOCKED, SKIPPED e NOT APPLICABLE senza equipararli. Non trasformare assenza di test, esecuzione saltata o impossibilità di riprodurre in PASS; non nascondere fallimenti. L'esito del software non promuove automaticamente la classe epistemica.

### RC-VER-02 — GitHub Actions e costi

Proporre livelli di verifica: controlli rapidi per PR pertinenti; suite completa su eventi approvati; simulazioni onerose o benchmark pesanti solo con dispatch/approvazione e risorse disponibili. Usare filtri per percorsi e dipendenze verificati, evitare esecuzioni duplicate; preservare la regressione necessaria. Non aggirare i branch protetti. Nessun auto-merge o auto-approvazione scientifica. Registrare risultati e link, politiche di retention, dati e artefatti autorizzati; non affidarsi a un artefatto effimero come unica evidenza durevole.

Usare permessi minimi, runner e dipendenze approvati, versioni/pin adeguati, segreti confinati, nessuna esecuzione arbitraria di codice non fidato con privilegi di scrittura. Verificare quote Actions e storage, evitare costi non autorizzati, prevedere fallback locale o esecuzione manuale. Un job di CI non deve richiamare un modello a pagamento per svolgere un controllo deterministico.

Esempi di adapter da progettare durante la migrazione (non implementare tutti nella repository centrale):

| Progetto | Controlli scientifici specifici |
|---|---|
| COMPUTE | Bilanci elettrici, ottici e termici, test SPICE, regressioni dei modelli, convergenza e confini di sistema |
| DIGITAL | Correttezza numerica, monotonia/codifica, coerenza energetica e temporale del convertitore generale, confronto a condizioni dichiarate |
| LUX | Tabelle di verità, trace funzionali, coerenza WDM, memoria e registri, bilanci, controlli negativi |
| SOLARIS | Integrazione spettrale, conservazione dell'energia, unità, benchmark e confronto dati indipendenti |
| MATERIA | Integrità dei dati, contratti, benchmark DFT/MD/FEM, convergenza, unità e incertezze |
| DASHBOARD | Schemi dati, sincronizzazione, integrità dei link, regressioni frontend |

## 7. Research Roadmap Manager — gestione orientata alla conclusione

Questa funzione è parte integrante della v2.0, non un progetto separato. Applicare Systems Engineering, Work Breakdown Structure, modello a V, Stage-Gate e gestione delle dipendenze in modo proporzionato alla maturità e alla natura della ricerca. Le fasi possono sovrapporsi o iterare. Evitare burocrazia eccessiva.

### RC-RM-01 — Gerarchia e tracciabilità

`VISION → REQUIREMENTS → ROADMAP → MILESTONES → WORK PACKAGES → TASK → ACCEPTANCE GATES → EVIDENCE`.

Ogni task significativo deve collegarsi ad almeno una milestone e a un requisito o obiettivo di apprendimento/riduzione del rischio, avere dipendenze, deliverable e criterio di chiusura osservabile. Un task trasversale (infrastruttura, documentazione, revisione) deve indicare il servizio che rende possibile e il relativo criterio di chiusura; non forzare un requisito fisico artificiale. Le nuove idee non pertinenti al percorso attivo vanno in backlog, con motivazione, possibili dipendenze, ipotesi da falsificare, rischio e condizione di attivazione.

Definire due livelli di obiettivo per ogni progetto: visione tecnologica a lungo termine e **minimo dimostratore virtuale scientificamente significativo**. Per ogni obiettivo indicare confini, KPI e baseline di confronto, assunzioni, cosa non si sta dimostrando e risorse necessarie. Non confondere prototipo virtuale con hardware validato.

### RC-RM-02 — Maturità interna (non TRL ufficiali)

| ID | Fase | Risultato atteso |
|---|---|---|
| M0 | Concept definition | Problema, innovazione, confini e alternative |
| M1 | Scientific feasibility | Principi fisici, ipotesi, limiti e prove discriminanti |
| M2 | Requirements definition | Requisiti misurabili, baseline, KPI e criteri |
| M3 | System architecture | Architettura, interfacce e budget |
| M4 | Subsystem design | Modelli e specifiche di blocco |
| M5 | Subsystem verification | Verifica, controesempi e validazione dove possibile |
| M6 | Virtual integration | Collegamento dei blocchi e coerenza delle interfacce |
| M7 | Virtual prototype | Dimostrazione end-to-end riproducibile e benchmark pertinenti |
| M8 | Prototype readiness | Piano sperimentale, producibilità, distinta/configurazione e rischi residui |
| M9 | Physical prototype | Realizzazione e validazione sperimentale autorizzate |

Le fasi sono una tassonomia di lavoro, non un punteggio. Non assegnare TRL, percentuali o date senza evidenza e criteri. Gli obiettivi virtuali possono essere conclusi anche con HOLD o NO-GO fisico documentato. M9 è fuori dall'esecuzione corrente: non autorizza esperimenti o spesa. Per MATERIA distinguere MVP software e validazione dei modelli fisici sottostanti.

### RC-RM-03 — Gate e Definition of Done

Separare gli stati operativi del task (proposto, approvato, in corso, revisione, chiuso, bloccato, ecc., secondo convenzioni locali) dagli esiti dei test, dalle classi epistemiche e dalle decisioni di prosecuzione.

- **GO:** criteri applicabili soddisfatti e autorizzazione prevista ottenuta.
- **CONDITIONAL GO:** percorso limitato e motivato, condizioni, rischi, owner e scadenza/evento di riesame; nessuna promozione indebita delle evidenze.
- **HOLD:** dipendenza o dato indispensabile assente; indicare cosa sblocca il percorso e quali attività indipendenti sono eventualmente autorizzabili.
- **PIVOT:** ipotesi o architettura da riconsiderare; preparare proposta e registrare impatto, senza modificarla unilateralmente.
- **NO-GO:** criterio di arresto soddisfatto o ipotesi falsificata; documentare il risultato negativo, conservare le evidenze e sottoporre la decisione al responsabile.

Per ogni milestone preregistrare requisiti, deliverable, test, metriche/unità/tolleranze, evidenze, revisione necessaria, dipendenze, definizione di completamento, stop rule e approvazione. I criteri non vanno modificati retroattivamente per ottenere un successo: eventuali correzioni motivate, versionate e approvate. Una PR integrata non equivale a gate scientifico superato.

### RC-RM-04 — Percorso critico e stop rule

Costruire una mappa delle dipendenze dirette, identificare cicli, riferimenti mancanti, gate bloccanti e attività pronte. In assenza di stime attendibili delle durate, parlare di catena di dipendenze prioritaria, non di critical path temporale calcolato. Definire il prossimo test discriminante e le prossime tre attività autorizzabili per progetto. Preferire task che chiudono un gate o riducono un'incertezza decisionale rilevante.

Prima di proporre ulteriore raffinamento, rispondere: quale decisione può cambiare? Quale incertezza viene ridotta? È richiesto dal protocollo? Se nessuna risposta è positiva, differire nel backlog. Non interrompere convergenza o validazione obbligatorie solo per risparmiare. Fissare budget e condizioni di arresto prima della campagna; se non bastano, riportare INCOMPLETE/HOLD e proporre un'estensione motivata.

### RC-RM-05 — Runtime e governance delle roadmap

Proporre schemi versionati o adattatori leggeri per ID, relazioni, stati, criteri, evidenze e decisioni. Verificare ID unici, link, dipendenze, cicli, gate incongruenti, task senza obiettivo e riferimenti a evidenze mancanti. Non creare un secondo backlog/roadmap se quello canonico esiste. Non sovrascrivere le decisioni umane, non aggiornare automaticamente un gate scientifico sulla sola base di una CI verde. Generare report sintetici e read-only per la dashboard; conservare compatibilità di chiavi e tipi con gli schemi esistenti. Nuove chiavi o formati richiedono approvazione e strategia di compatibilità.

## 8. Task Router, ruoli e utilizzo dei modelli

### RC-TASK-01 — Responsabilità e concorrenza

Un task ha un owner operativo, un eventuale revisore indipendente, branch/PR, perimetro dei file, dipendenze e stato. Riutilizzare le convenzioni già adottate (ad esempio `AGENTS.md` di SOLARIS). Controllare Git e i file rivendicati prima di lavorare; impedire modifiche concorrenti sullo stesso perimetro e rispettare le autorizzazioni. Non effettuare merge, force push, cancellazioni o deploy senza esplicita autorizzazione. L'umano mantiene la direzione scientifica, la decisione sui gate e il controllo del merge.

Il router può suggerire un'assegnazione, non avviare autonomamente agenti o lavori non autorizzati. Codex e Claude sono intercambiabili in caso di esaurimento quota, senza perdere il requisito di indipendenza del revisore. Se cambia l'autore di una verifica, aggiornare ownership e assicurare che chi ha prodotto il risultato non sia anche il suo unico revisore quando è prescritta indipendenza.

### RC-TASK-02 — Classificazione per rischio

| Classe | Attività | Indicazione |
|---|---|---|
| T0 | Operazioni meccaniche e deterministiche | Script, senza LLM se possibile |
| T1 | Modifica software circoscritta a basso rischio | Modello adeguato; Medium/High ove appropriato |
| T2 | Implementazione di modelli scientifici | High o superiore secondo incertezza e rischio |
| T3 | Progettazione scientifica complessa | Extra High/Max o equivalente |
| T4 | Nuove ipotesi, audit critici, decisioni architetturali | Massimo disponibile, revisione e prove richieste |

Non abbassare il livello delle attività scientificamente critiche per rispettare un budget. Il risparmio viene prima da meno contesto ridondante, meno ripetizioni e più automazione. Revisione graduata: per modifiche ordinarie i test possono bastare solo se il protocollo locale lo permette; per modifiche scientifiche significative revisione mirata; per risultati critici verifica indipendente/falsificazione/riproduzione previste. Non ridurre d'ufficio gli obblighi di revisione di MATERIA o degli altri progetti.

Limitare il lavoro contemporaneo: proposta iniziale, massimo due filoni scientifici intensivi più un task infrastrutturale circoscritto, salvo approvazione diversa. La scelta dei progetti attivi e l'allocazione delle risorse restano del responsabile; non codificare percentuali fisse nella skill. Quando un filone è in HOLD, valutare attività indipendenti già approvate invece di accumulare raffinamenti sul blocco.

## 9. Usage Tracker e benchmark di efficienza

### RC-MET-01 — Misure osservabili

Registrare per task, host, modello/livello osservato, revisione e classe di rischio: token input/output/cached/reasoning solo se realmente esposti; eventuale quota visualizzata (con finestra e timestamp), durata, tool call, letture ridondanti, simulazioni duplicate evitabili, tempo di ripresa, esito e numero di gate/deliverable accettati. Registrare `NA` per dati non disponibili e specificare denominatori. Quote settimanali e context occupancy separate; metriche di host diversi non direttamente comparabili. Nessuna acquisizione via API non documentate, aggiramento delle limitazioni o condivisione di credenziali. Possibile input manuale delle quote se non esiste un metodo autorizzato.

### RC-MET-02 — Benchmark e criterio di successo

Estendere `docs/benchmark.md` e fixture esistenti, mantenendo confronto appaiato, sessioni fresche e baseline verificabile. A parità di compito, input, modello, livello e ambiente, confrontare v1.1.0 e v2.0. Includere compattazione/ripresa, handoff cross-host, cache valida/invalida, verifica automatica, task ordinario e task fuori roadmap; inserire prove negative e blocchi intenzionali. Misurare anche overhead di attivazione della skill e costo di manutenzione.

Usare prima i normali task e un pilota piccolo a budget approvato, non consumare indiscriminatamente quote per benchmark. Preregistrare criteri di non inferiorità della qualità, failure bloccanti e metodo di confronto prima dei test. Non dichiarare una percentuale di risparmio finché non osservata. Un aumento del costo può essere giustificato da maggiore qualità, ma va esplicitato, non mascherato. Distinguere benefici misurati da ipotesi.

## 10. Adozione nei singoli progetti: obbligatoria ma non distruttiva

La skill fornisce regole e strumenti; la roadmap, i requisiti, le evidenze e le decisioni restano specifici. Distribuire il runtime non aggiorna automaticamente le roadmap. Serve un audit di adozione in ogni repository, con PR documentale/configurativa, revisione e approvazione separata; in seguito integrare adapter di verifica in PR circoscritte.

### 10.1 Baseline e obiettivi proposti per l'audit

Gli elementi seguenti sono indicazioni strategiche, non nuove decisioni scientifiche approvate. Verificare main, commit, PR aperte e status effettivi; alcuni documenti di novembre possono non riflettere merge successivi. Non cambiare requisiti già approvati, non creare nuove architetture e non avviare campagne di simulazione durante l'audit.

| Progetto/filone | Primo risultato integrato proposto | Priorità di riconciliazione |
|---|---|---|
| SOL INVICTUS COMPUTE | Modulo integrato virtuale 1.0, con confini e benchmark coerenti, non rack completo | Gate HOLD, identificazione assiemi, 14 gruppi di ingressi termici, limiti ottici e integrazione; distinguere test dei sottosistemi da qualificazione hardware. Non chiudere HOLD con dati ipotetici. |
| SOL INVICTUS DIGITAL | Virtual ADC 1.0 generale a 3 bit, dimostrazione end-to-end e confronto omogeneo | Riconciliare la coda C-05/S-01/C-06/S-02/S-03/C-07/C-08 e dipendenze, mantenere perimetro generale/civile e vincoli già approvati; non promettere ENOB o superiorità non dimostrati. |
| LUX | LUX-P Virtual Processor 1.0, architettura ibrida, programmi e trace verificabili | Consolidare B4-WDM e P-01 secondo evidenze reali; tenere separati H1/F0/O1 e livelli di evidenza; non perdere le 52 incognite fisiche se ancora aperte. LUX-N, All-in e Q mantengono obiettivi propri e gate di attivazione; non sopprimerli né presumere dipendenze non dimostrate. |
| SOLARIS | Baseline S001 formalmente chiusa; poi piattaforma energetica virtuale con riferimento convenzionale, SPACE e THERMO | Riconciliare WP00–08 e lavoro effettivo. PER/SOLARIS-P separato con gate propri, non sostituisce la baseline fotovoltaica. |
| MATERIA | MVP 1.0, prima pipeline verticale su rame/cold plate, dal modello atomico al macro e viewer | CP-0 e CP-1, task e PR aggiornati; conservare criteri NUM-VERIFICATO/NUM-VALIDATO e validazione indipendente. Non prolungare correzioni numeriche senza utilità decisionale, ma non chiudere CP-0 ignorando gate obbligatori. |
| SOL INVICTUS DASHBOARD | Vista portfolio R&D con milestone, gate, dipendenze, evidenze e indicatori | Leggere dati canonici, non inventare metriche; preservare schema, sincronizzazione e privacy. Non trattare dashboard come fonte scientifica. |

Per COMPUTE e DIGITAL, la stessa repository ospita due percorsi scientifici distinti: coordinare solo regole condivise e non fondere le roadmap. ANALOG non è presente in quella repository nella baseline consultata: non inventare cartelle o task. MES è citato nella skill corrente: conservarne la compatibilità, ma non attivarne l'adozione o accedere a informazioni aziendali senza mandato specifico.

### 10.2 Procedura standard di adozione

1. Identificare le fonti canoniche locali, le PR aperte, gli owner, i gate e le versioni effettivamente installate. Nessuna lettura massiva non necessaria.
2. Riconciliare task, evidenze, requisiti e decisioni già approvate. Segnalare incongruenze tra stato documentale e Git, senza cambiare arbitrariamente stati.
3. Produrre una proposta strategica con dimostratore minimo, milestone, percorso di dipendenze, Definition of Done, test, stop rule e backlog; indicare i prossimi tre task e motivarli.
4. Configurare il mapping per checkpoint, handoff, evidenze e roadmap; evitare duplicazione dei file. Proporre solo estensioni necessarie e retrocompatibili. Preservare classi epistemiche e policy di revisione locali.
5. Aprire PR documentale/configurativa dedicata, con matrice di tracciabilità e criterio di accettazione. Nessuna modifica di risultati, modelli o architetture nella PR di audit. Attendere revisione e approvazione.
6. Integrare in PR successive gli adapter di verifica e la CI pertinenti. Testare casi positivi e negativi, compatibilità, accessibilità dell'handoff tra host e comportamento con dati mancanti.
7. Solo dopo l'approvazione, usare il nuovo percorso per i task scientifici, aggiornando checkpoint, evidenze e roadmap secondo le convenzioni concordate. Nessuna modifica automatica delle priorità da parte della skill.

### 10.3 Ordine proposto di migrazione

SOLARIS come pilota per la presenza di baseline, roadmap, protocollo multiagente e benchmark; poi COMPUTE e DIGITAL, LUX, MATERIA e infine dashboard. L'ordine è rivedibile: se SOLARIS ha PR o blocchi incompatibili con il pilota, proporre un'altra fixture/progetto. Non imporre a MATERIA una migrazione prima dei suoi prerequisiti e delle approvazioni locali. Non bloccare la ricerca già autorizzata durante lo sviluppo del runtime.

## 11. Roadmap di implementazione della v2.0 (PR incrementali)

I numeri sono ID proposti, non numeri GitHub. L'audit può accorpare, dividere o riordinare attività con motivazione. Ogni PR deve avere una responsabilità circoscritta, test, rollback, checkpoint, costo/complessità ragionevoli e una decisione umana prima di passare a dipendenze non approvate. Se l'audit dimostra che un componente è già sufficiente, riusarlo e non aprire una PR inutile.

| ID | Perimetro | Gate di chiusura |
|---|---|---|
| RC2-01 | Audit e architettura documentale; tracciabilità; baseline e piano di adozione | Review indipendente, lacune provate, architettura e PR approvate. Nessuna implementazione/release. |
| RC2-02 | Contratti minimi e adattatori; Context Builder | Avvio selettivo, fallback, casi mancanti/negativi e compatibilità provati. |
| RC2-03 | Checkpoint Validator e Handoff Builder | Ripresa da revisione corretta, test per incongruenze, accesso e trasferimento tra host verificabili. |
| RC2-04 | Evidence Registry e Run Fingerprint | Riutilizzo ammesso solo per evidenze applicabili; invalidazione e bypass indipendente testati. |
| RC2-05 | Research Verify e interfaccia CI | Report riproducibile; failure, assenza di strumenti e skip correttamente distinti; limiti di spesa/permessi. |
| RC2-06 | Roadmap Manager e Task Router | Tracciabilità, dipendenze/cicli, gate, backlog, ownership e stop rule; nessuna decisione automatica. |
| RC2-07 | Usage Tracker, benchmark e integrazione | Fixture e confronto con v1.1.0; qualità preservata, metriche osservabili e overhead esplicito; prove reali dove possibili. |
| RC2-08 | Pilota controllato, con distribuzione autorizzata e adapter SOLARIS | Test reale e almeno un handoff cross-host; compatibilità e rollback; esiti negativi documentati. |
| RC2-09 | Release e rollout incrementale | Approvazione umana; lockfile/digest/copie allineati; registro target riconciliato; distribuzione sicura e PR separate per progetto. |
| RC2-10 | Adozioni restanti e dashboard | PR per progetto con roadmap riconciliata e adapter specifici; viste aggregate coerenti; monitoraggio dei benefici. |

### 11.1 Sicurezza del rollout

Il registro consultato includeva `LUX-B4-WDM`, `MATERIA`, `SOL-INVICTUS`, `SOL-INVICTUS-DASHBOARD`, `SOLARIS`, tutti abilitati. Pubblicare una release stabile senza preparazione potrebbe innescare distribuzioni su tutti. Non pubblicare tag/release stabili, modificare il registro, avviare job di distribuzione reali o cambiare permessi fino a esplicita approvazione. Progettare un pilota su branch/fixture controllata oppure usare il meccanismo ufficiale di distribuzione dopo aver ottenuto le autorizzazioni per limitare il perimetro. Dry-run prima della scrittura. Non aggirare le protezioni di provenienza e hash per provare una versione non rilasciata.

Conservare la procedura esistente di origine canonica, commit fissati, lockfile con SHA-256, copie identiche, test, release approvate, conflitti, rollback e PR di progetto. Verificare che l'estensione del pacchetto distribuito comprenda gli script e gli schemi realmente necessari e che gli adattatori locali non siano sovrascritti. Attenersi alle regole dei commit puntati dal lockfile (evitare squash/rebase se renderebbero irraggiungibile una revisione fissata). Nessun auto-merge. Testare rollback e ripetibilità.

## 12. Criteri di accettazione complessivi

La v2.0 non è conclusa solo perché il codice è scritto. Prima del rollout generale devono essere riportati almeno:

- audit e matrice requisiti-test aggiornati; regressioni della v1.1.0 superate o scostamenti approvati;
- installazione/rilevamento e invocazione mirata della skill sui due host; fallback reale se non disponibile;
- strumenti runtime realmente distribuiti e utilizzabili, compatibilità dei formati, controlli di integrità, licenze e permessi;
- checkpoint e handoff recuperabili da entrambi gli host su revisioni identificate; prova di ripresa e mancata disponibilità;
- fingerprint stabile, invalidazione corretta, bypass per riproduzione indipendente, controllo dell'applicabilità;
- verifica deterministica con esiti distinti e report utilizzabili, senza promozione indebita della classe scientifica;
- roadmap con tracciabilità, gate, dipendenze, backlog e controllo umano; nessuna modifica dei protocolli locali senza decisione;
- prove di concorrenza e conflitto, dati mancanti, sicurezza del perimetro, rollback e distribuzione idempotente;
- benchmark con qualità non inferiore secondo il protocollo preregistrato; beneficio osservato oppure motivazione e limiti se non misurabile. Nessuna promessa di percentuale di risparmio;
- pilota su progetto autorizzato e riscontro del responsabile prima di estendere il rollout.

Se prove host o misure non sono eseguibili, dichiarare il relativo gate HOLD/INCOMPLETE, riportare l'evidenza disponibile e fornire la procedura minima per sbloccarlo. Non fabbricare esiti e non usare un test simulato come sostituto della prova reale.

## 13. Deliverable obbligatori della PR iniziale RC2-01

Questa è la prima e unica attività da avviare con il prompt di accompagnamento:

1. Audit verificabile della v1.1.0 e dello stato attuale del repository, con commit e riferimenti.
2. Tabella funzionalità esistenti, lacune e riuso previsto, con priorità e rischi.
3. Architettura minima della v2.0, separando skill, runtime, adattatori e dati; alternative e decisioni proposte.
4. Matrice di tracciabilità dei requisiti di questo mandato verso componenti, PR, test e criteri di accettazione.
5. Proposta di schemi dati/versionamento, compatibilità e strategia di migrazione non distruttiva; esempi sintetici, non dati scientifici inventati.
6. Piano di verifica, benchmark, misure osservabili, costi e criteri di non inferiorità scientifica.
7. Piano di sviluppo incrementale e rollout sicuro, con pilota, precondizioni e rollback.
8. Protocollo di adozione per progetto, compresa revisione strategica delle roadmap e compatibilità con la dashboard.
9. Registro delle decisioni da approvare, rischi e blocchi; distinguere chiaramente proposte da decisioni già approvate.
10. Checkpoint breve per la prossima sessione: ID PR, revisione, evidenze, stato, owner e successiva azione riproducibile.

Creare o aggiornare soltanto la documentazione necessaria nella repository centrale, riusando convenzioni esistenti. Aprire una PR documentale; se gli strumenti o permessi non consentono la PR, lasciare un diff/patch e un checkpoint esplicito senza affermare di averla aperta. Non avviare RC2-02 o le successive attività. Nessun merge, release, rollout, cambio di registro target o intervento nei progetti.

## 14. Prompt di revisione indipendente (Claude Code)

> Agisci come revisore indipendente di RC2-01 nella repository alebar-95/SCIENTIFIC-RESEARCH-SKILLS. Identifica la PR e la revisione esatta. Leggi il presente mandato, il checkpoint, il diff e solo le fonti pertinenti. Valuta completezza e correttezza dell'audit, riuso effettivo della v1.1.0, leggerezza del contesto, applicabilità del runtime, gestione di evidenze e fingerprint, compatibilità dei due host, gestione roadmap e gate, preservazione dei protocolli dei progetti, benchmark, costi e sicurezza di distribuzione. Verifica che il piano non produca un secondo sistema di stato incompatibile o una nuova burocrazia. Classifica rilievi bloccanti, rilevanti e migliorativi, con file, evidenze, correzioni e criterio di approvazione. Non eseguire implementazione, merge, release o distribuzione. Dichiara MODELLO e LIVELLO effettivi separatamente. Ferma il lavoro dopo la revisione e aggiorna il punto di continuità secondo le regole del progetto.

## 15. Prompt standard per l'adozione futura in ogni progetto

Da usare soltanto quando RESEARCH-CORE v2.0 e il relativo perimetro di rollout sono approvati. Personalizzare il progetto e il filone, senza assumere che tutte le repository condividano lo stesso schema.

> Adotta RESEARCH-CORE v2.0 nella repository corrente, limitandoti a un audit documentale e configurativo del progetto/filone specificato dal responsabile. Verifica versione, revisione Git, PR, checkpoint, convenzioni locali e strumenti realmente installati. Identifica le fonti canoniche; riconcilia la roadmap con task, requisiti, evidenze, decisioni e gate già esistenti. Proponi un dimostratore virtuale minimo, milestone, Definition of Done, dipendenze, percorso prioritario, stop rule, backlog, rischi e prossime tre attività. Configura o proponi gli adattatori necessari senza duplicare o sovrascrivere i dati locali. Preserva le classi epistemiche, i protocolli di verifica e i requisiti approvati; non modificare risultati scientifici né avviare simulazioni. Documenta blocchi e dati mancanti. Apri una PR documentale/configurativa e attendi revisione/approvazione. Nessun merge, release o nuova campagna di ricerca. Dichiara separatamente MODELLO e LIVELLO disponibili e raccomandati. Concludi con checkpoint condiviso e criterio per il successivo task.

## 16. Riferimenti interni per la riconciliazione

Fonti consultate nelle discussioni del 10 dicembre 2026, da verificare sulla revisione effettiva in uso. Non sostituiscono le fonti canoniche della repository.

- [RESEARCH-CORE: README](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/blob/main/README.md), [SKILL.md](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/blob/main/skills/research-core/SKILL.md), [benchmark](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/blob/main/docs/benchmark.md), [distribuzione](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/blob/main/docs/distribuzione-github.md), [registro target](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/blob/main/distribution-targets.json).
- [COMPUTE stato](https://github.com/alebar-95/SOL-INVICTUS/blob/main/COMPUTE/CURRENT_STATE.md), [DIGITAL coda](https://github.com/alebar-95/SOL-INVICTUS/blob/main/DIGITAL/TASK_QUEUE.md).
- [LUX roadmap](https://github.com/alebar-95/LUX-B4-WDM/blob/main/docs/PROTOTYPE_ROADMAP_PLAIN.md), [coda](https://github.com/alebar-95/LUX-B4-WDM/blob/main/docs/TASK_QUEUE.md).
- [SOLARIS roadmap](https://github.com/alebar-95/SOLARIS/blob/main/04_ROADMAP.md), [AGENTS.md](https://github.com/alebar-95/SOLARIS/blob/main/AGENTS.md).
- [MATERIA stato](https://github.com/alebar-95/MATERIA/blob/main/status.json), [piano di validazione](https://github.com/alebar-95/MATERIA/blob/main/DOCUMENTATION/VALIDATION_PLAN.md).

**Principio conclusivo:** orientare ogni attività verso una decisione scientifica o un deliverable significativo, preservando la possibilità di falsificare un'ipotesi. La qualità resta il vincolo; la produttività è l'obiettivo da misurare, non una giustificazione per ridurre il rigore.
