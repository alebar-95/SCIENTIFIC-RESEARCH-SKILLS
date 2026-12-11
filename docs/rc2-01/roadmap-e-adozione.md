# Roadmap, adozione e decisioni

## Obiettivo e criteri di chiusura

Per il programma RESEARCH-CORE il minimo dimostratore è un task autorizzato ripreso sull’altro host alla revisione corretta, con requisiti, evidenza applicabile, verifica e decisione rintracciabili. La baseline di confronto è v1.1.0. Il risultato atteso è uno stato del gate interpretabile dal responsabile, incluso un HOLD motivato. La visione a lungo termine è estendere questa capacità ai filoni approvati e alla vista portfolio. Tempi di ripresa e consumi sono da misurare. Il dimostratore non qualifica hardware e non sostituisce le prove di ogni disciplina.

Ogni progetto identifica visione **e** minimo dimostratore, confini, baseline, KPI con unità, ipotesi, limiti di ciò che può dimostrare e risorse autorizzate. La WBS scompone il deliverable in work package e task. Nell’altro ramo del modello a V, ogni requisito di sottosistema ha un test di sottosistema, ogni interfaccia una prova d’integrazione, ogni requisito di sistema una prova end-to-end, ogni bisogno scientifico un confronto di validazione appropriato. Collegare in entrambi i sensi requisito, prova, evidenza e verbale del gate. Un’interfaccia modificata riapre le sole prove dipendenti, comprese quelle indipendenti prescritte.

| Livello della V | Esempio applicato a RESEARCH-CORE | Prova di ritorno |
|---|---|---|
| Bisogno dell’utente | Riprendere un task autorizzato e prendere una decisione tracciabile | Revisore sull’altro host recupera il punto indicato e il responsabile può accettare o sospendere il risultato (V05/V13) |
| Requisito di sistema | Trasferire evidenze, stato Git e prossimo passo sullo stesso SHA | Prova end-to-end con artefatto disponibile, obsoleto e privato (V04/V05) |
| Requisito d’interfaccia | Il locator prodotto dall’adattatore è risolto nello stesso modo da builder e validator | Proiezione legacy con ancore, dati mancanti e revisione errata (V03/V16) |
| Requisito di componente | Calcolare l’impronta stabile e invalidare i discendenti coinvolti | Vettori canonici e variazioni a un fattore (V06) |

Per ogni milestone preregistrare ID, owner, predecessori, requisiti, deliverable, test, metriche/unità/tolleranze o criterio documentale, evidenze, revisore, budget, stop rule e approvazione prevista. La **Definition of Done** richiede la consegna nella sede canonica, l’esito di ogni criterio applicabile, limiti e controesempi, review prevista, decisione firmata e checkpoint riletto. Registrare revisioni dei criteri *prima* di usarli, con motivazione, impatto e approvazione.

| Esito Stage-Gate | Registrazione da sottoporre al responsabile |
|---|---|
| GO | Criteri soddisfatti, prove applicabili, review e autorizzazione esplicita al passo individuato |
| CONDITIONAL GO | Perimetro ammesso, condizioni, rischio, owner ed evento di riesame. Resta visibile ogni gate aperto |
| HOLD | Dato, dipendenza o prova indispensabile mancante. Specificare cosa sblocca e quali attività indipendenti sono candidabili |
| PIVOT | Ipotesi o architettura da riconsiderare, alternative ed effetti sui requisiti. Apertura di proposta con storia preservata |
| NO-GO | Stop rule raggiunta o ipotesi falsificata. Archiviare esito negativo e prove, conservando la decisione umana |

Le fasi interne M0–M9 sono descrittive. M0 concept, M1 fattibilità, M2 requisiti, M3 architettura, M4 progetto di sottosistema, M5 verifica di sottosistema, M6 integrazione virtuale, M7 prototipo virtuale, M8 preparazione del prototipo, M9 prototipo fisico. Un progetto può iterare o chiudere una tappa virtuale con HOLD fisico. Sono esclusi TRL, percentuali di maturità e date dedotti dal numero di task. M9 presuppone esperimenti e spesa specificamente autorizzati.

La catena `visione → requisito → roadmap → milestone → WP → task → gate → evidenza` si appoggia agli ID locali. Un task trasversale indica quale servizio rende possibile e come lo si verifica. Per l’esplorazione registrare ipotesi falsificabile, rischio, dipendenze e condizione d’ingresso nel backlog. Senza durate attendibili si mostra la catena di dipendenze prioritaria. Nominare i prossimi tre task candidabili e il prossimo test discriminante. Prima di ogni raffinamento chiedere quale decisione possa cambiare, quale incertezza venga ridotta, oppure quale prova sia obbligatoria. Senza alcuno dei tre motivi, differire. A budget esaurito si registra `INCOMPLETE/HOLD` e si sottopone l’eventuale estensione.

## WBS incrementale

Gli ID indicano i perimetri di lavoro del programma. Per ogni incremento l’autore registra nel checkpoint SHA, input, comandi, costo osservabile e prove fallite. Il revisore confronta con i criteri precedenti prima di ampliare il perimetro. Il responsabile decide sui gate e autorizza le dipendenze.

| PR / dipendenze | Deliverable delimitato | Gate, test e ritorno alla baseline |
|---|---|---|
| RC2-01 · autorizzata | Mandato, audit, disegno, matrice, piani e checkpoint. Milestone documentale | V01, review indipendente, risposta ai rilievi e approvazione umana. Correzioni per commit documentali, oppure chiusura della proposta |
| RC2-02 · RC2-01 approvata e condizioni di ingresso | Correzioni di baseline, profilo minimo, lettori legacy e Context Builder. Una fixture centrale, un entry point | Verificare i prerequisiti prima del runtime. V02/V03/V16 su fixture di target host-only e mirror, anche senza dati. Per il ritorno usare il routing Markdown v1 e la revisione precedente dei file gestiti |
| RC2-03 · RC2-02 | Checkpoint Validator e Handoff Builder sulla proiezione esistente | V04/V05/V16, SHA errato e file inaccessibile bloccano. Ripristinare il lettore precedente e riaprire il checkpoint canonico |
| RC2-04 · RC2-02/03 | Indice evidenze e impronta canonica con invalidazione e bypass | V06/V07, una replica richiesta forza nuova esecuzione. Disattivare il riuso e rigenerare l’indice dalle fonti |
| RC2-05 · RC2-02/04 | Research Verify, report, profilo locale e interfaccia CI centrale | V07/V08/V09 distinguono tutti gli esiti e la spesa. Ritornare ai comandi locali con stesso SHA e stessi criteri |
| RC2-06 · RC2-03/04/05 | Roadmap Manager e Task Router in sola lettura, WBS e proposta di owner | V10/V11/V14, nessun task orfano accettato, nessun GO automatico. Rimuovere la vista derivata, continuare sui record canonici |
| RC2-07 · RC2-02–06 | Usage Tracker, confronto v1/v2 e smoke test delle quattro superfici | V02/V05/V12/V13, qualità e missingness esplicite. Disabilitare la raccolta derivata, conservare osservazioni e risultati inconcludenti |
| RC2-08 · RC2-07 e autorizzazione al pilota | Fixture di integrazione e adozione pilota proposta per SOLARIS, adapter limitato | V05/V14/V15, accesso reale del ricevente, esecuzione dal pacchetto, riscontro locale e rollback provato. Sospendere o ripristinare per PR |
| RC2-09 · RC2-08 e decisione di release | Release approvata e rollout per coorte autorizzata tramite le PR esistenti | V02/V09/V15, provenienza, lock, dry-run, retry e report per target. Fermare la coorte, correggere in centrale o aprire revert specifico |
| RC2-10 · RC2-09 e priorità locali | Adozioni restanti per filone, poi vista portfolio. Ogni progetto ottiene la propria PR | V10/V13/V14/V15, prove e gate locali, compatibilità del consumer storico. Ritirare l’export o il singolo adapter senza toccare le prove scientifiche |

Il Task Router propone T0 per operazioni deterministiche, T1 per software circoscritto, T2 per modelli scientifici, T3 per progettazione complessa e T4 per nuove ipotesi, audit critici e architettura. Raccomanda modello e livello separati, annota quelli realmente osservabili. Per T3/T4 incertezza e conseguenze dell’errore guidano lo sforzo e le prove indipendenti richieste. Ogni classe eredita il protocollo locale. La proposta di due filoni intensivi e un task infrastrutturale circoscritto è sottoposta al responsabile, senza quote fisse o avvio automatico.

### Ingresso in RC2-02

Il **CONDITIONAL GO** tecnico consente, dopo approvazione di Alessandro, di partire dalle correzioni di baseline. Prima di introdurre i contratti operativi e il Context Builder, chiudere P1-1, P1-3 e P2-1 nei primi commit verificati di RC2-02 oppure riusare i commit di una PR correttiva v1.1.x approvata. I prerequisiti si provano con fixture centrali. [Rilievi di Claude](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7#pullrequestreview-6294715855) · [Stato alla baseline](README.md#difetti-aperti-della-baseline)

| Prerequisito | Criterio prima del Context Builder |
|---|---|
| P1-1 · tipo e stato dell’evidenza | Allineare il corpo della skill, preservare la classe locale e provare almeno un caso sintetico con ipotesi confutata, stima e dato da fonte (V07) |
| P1-3 · verifica corrente e riuso | Stabilire nel corpo della skill la precedenza dei check freschi e delle repliche prescritte. Dimostrare con la fixture di V08 che la stessa impronta non sostituisce un check fresco. Conservare il testo MIT e lasciare l’automazione del riuso a RC2-04/05 |
| P2-1 · inventario del pacchetto | Dimostrare i negativi V02/V15 in checkout centrale e target simulato. Errore centrale per skill fuori lock, avviso e conservazione nei target, errore per difformità nei file gestiti |

Per i rilievi rilevanti della review, allineare nel contratto minimo l’intake e i record alla policy locale sugli identificativi (P1-2/R1, casi V12/V14). Per il Context Builder verificare la misura in byte con budget in token (R4, V03). Integrare nel piano per host la selezione di una copia omonima e il fallback per percorso (R3, V05), e riusare i test di inventario durante la distribuzione (R2, V15). Il primo risultato di RC2-02 è un insieme di correzioni con prove ripetibili. La possibilità di distribuire ai progetti resta soggetta ai gate del pilota e del rollout.

## Pilota e distribuzione

1. **Fixture centrale.** Tenere separati SHA dei file approvati, SHA del lock e SHA dell’automazione di rollout. Registrare dipendenze stdlib, licenza, percorso e SHA-256 di ogni modulo/schema, `current/previous` e due copie identiche. Il commit canonico deve precedere il lock e restare raggiungibile. Verificare su installazioni minime e mirror con i test V02/V15, incluse prove da entrambe le destinazioni host senza import centrali.
2. **Perimetro del pilota.** Con cinque target attivi una release stabile può coinvolgerli tutti. Prima di RC2-09 è possibile provare un branch candidato solo in un checkout/fixture isolato, su SHA e lock verificati, con autorizzazione per l’eventuale accesso reale al progetto pilota. Una simile prova attesta il trasporto/uso controllato. Per provare il canale ufficiale serve una release stabile approvata e un registro preventivamente riconciliato e limitato con autorizzazione separata. Se tale isolamento manca, HOLD sul rollout reale. Un tag candidato non viene fatto passare per una release approvata.
3. **Provenienza e anticollisione.** Fonte, origine esterna fissata, licenze e modi Git devono passare i controlli esistenti. Rivedere piani e dry-run tramite l’automazione approvata prima di una scrittura. Se il primo evento di pubblicazione attiverebbe scritture, limitare con approvazione il registro **prima** dell’evento, anche a zero target per pubblicare la sola fonte. Poi autorizzare il pilota nominativo, effettuare dispatch manuale in dry-run e solo dopo scrittura sullo stesso target. Ogni configurazione è una decisione futura distinta.
4. **PR separata e ripetibilità.** Perimetro consentito di `skill/mirror`, nessun dato, adattatore privato, segreto o workflow del progetto. Applicare la verifica di byte e modi anche all’indice della PR. Conservare permessi minimi della GitHub App. Conflitto locale, mirror parziale, PR estranea o branch avanzato → fermare il target e confrontare le revisioni con il proprietario. Il nuovo tentativo deve riusare la PR o dichiarare `unchanged`. Una PR chiusa non viene riaperta automaticamente.
5. **Rollback.** PR non integrata → il responsabile può chiuderla. Dopo integrazione → PR di revert che ripristina il precedente stato gestito, verificato con il lock della release precedente su entrambe le copie, inclusa la CLI precedente dove esiste. Conservare record e campi locali nuovi e allegare prove V15 di leggibilità o export. Se il vecchio lettore non supporta la nuova major, ripristinare la configurazione precedente o usare il lettore compatibile in sola lettura. Non rigenerare gli hash per accettare un conflitto. Fermare l’estensione della coorte finché causa e ripristino sono verificati.

Per ogni coorte sono necessari l’autorizzazione alla selezione dei target, il budget, il report di dry-run, una PR per progetto e una decisione separata sul merge. Una PR di distribuzione consegna il pacchetto. Il cambiamento della roadmap o l’adozione del processo richiedono review e PR locali ulteriori. [Procedura v1.1.0](../distribuzione-github.md) · [Workflow](../../.github/workflows/distribute-skills.yml)

## Adozioni scientifiche

Le piste sotto provengono dal §10 del mandato. Sono domande per gli audit locali. I soli metadati dei pacchetti sono stati rilevati in RC2-01. Stato dei gate scientifici, PR in corso e priorità vanno accertati **alla revisione di adozione**. Per ogni filone il responsabile locale conferma fonti canoniche, owner, classi epistemiche, criteri e permessi.

| Ordine proposto / filone | Dimostratore candidato e riconciliazione | Adapter e prova discriminante da proporre |
|---|---|---|
| 1 · SOLARIS | Verificare chiusura formale di S001, WP00–08, roadmap, baseline convenzionale, SPACE e THERMO. PER/SOLARIS-P ha gate propri | Mappare `04_ROADMAP.md` e regole multiagente. Integrare controlli già approvati di unità, integrazione spettrale e bilancio energetico. Cercare confronto indipendente prima di una validazione |
| 2 · SOL INVICTUS COMPUTE | Modulo integrato virtuale 1.0. Verificare eventuale HOLD, assiemi, 14 gruppi di ingressi termici citati nel mandato e confini ottici. Lo stato attuale di ciascun ingresso resta da accertare | Mappare `COMPUTE/CURRENT_STATE.md` e bilanci approvati. Conservare i gate termici e le prove SPICE/convergenza applicabili. Un ingresso ipotetico mantiene aperto il gate |
| 2 · SOL INVICTUS DIGITAL | Stessa repository, roadmap distinta. Virtual ADC generale a 3 bit, sequenza C-05/S-01/C-06/S-02/S-03/C-07/C-08 da riconciliare | Mappare `DIGITAL/TASK_QUEUE.md`, verificare codifica, monotonia e confronto end-to-end nelle condizioni approvate. Nessuna prestazione ENOB presunta |
| 3 · LUX | LUX-P Virtual Processor 1.0. Verificare B4-WDM/P-01, H1/F0/O1 e incognite fisiche ancora aperte. LUX-N, All-in e Q mantengono obiettivi e gate distinti | Mappare roadmap e queue locali. Collegare programmi/trace, registri, tabelle di verità e controlli negativi ai requisiti pertinenti. Nuove dipendenze richiedono evidenza |
| 4 · MATERIA | MVP 1.0, pipeline verticale rame/cold plate fino al viewer. Verificare CP-0/CP-1, prerequisiti e PR aperte | Mappare `status.json` e `DOCUMENTATION/VALIDATION_PLAN.md`. Conservare NUM-VERIFICATO/NUM-VALIDATO, repliche indipendenti e policy D31. Provare le chiavi `model_tier` e `reasoning_effort` nelle schede con fixture V14 |
| 5 · SOL INVICTUS DASHBOARD | Vista portfolio di milestone, decisioni, dipendenze ed evidenze approvate | Prima fissare schema, consumatori, privacy e sincronizzazione. Verificare chiavi/tipi legacy, link e regressioni del frontend con dati autorizzati. Export aggregato in sola lettura |

Per COMPUTE e DIGITAL si condividono solo le regole comuni. ANALOG non è destinatario del piano. Si preserva la compatibilità metodologica con MES, il cui accesso o adozione richiederebbe un mandato dedicato. Se il pilota SOLARIS è incompatibile con gate o PR locali, usare una fixture o sottoporre un altro progetto al responsabile. La ricerca già autorizzata prosegue secondo i propri protocolli.

**Procedura di ogni audit locale.** Fissare SHA e PR aperte, leggere le sole sezioni pertinenti, riconciliare stato/task/decisioni con Git, annotando ogni dissenso. Proporre mapping e diff documentale/configurativo, minimo dimostratore, WBS, DoD, backlog e **tre prossime attività** con motivazione, owner e prerequisiti. Aprire PR dedicata senza cambiare modelli o risultati. Dopo review e approvazione locale, proporre adapter e CI strettamente pertinenti in una PR successiva con casi positivi e negativi, prove di accesso e rollback. La dashboard consuma solo la proiezione autorizzata. [Mandato e prompt di adozione §15](RESEARCH_CORE_v2_Programma_Evoluzione.md)

## Decisioni e rischi

D01 è già approvata e governa le PR aperte da Codex, la possibilità per Claude di aggiungere commit entro il perimetro e il merge riservato al responsabile. Le voci seguenti sono **proposte aperte**. Diventano decisioni solo quando il responsabile le registra secondo la convenzione esistente. [D01](../decisions.md) · [Regole comuni](../../AGENTS.md)

| Decisione richiesta | Scelta proposta e alternativa | Chi decide e quando |
|---|---|---|
| A · perimetro di consegna | CLI e schemi all’interno della skill, Python stdlib. Se V02 non regge, valutare estensione versionata del toolkit con copertura dei target host-only | Alessandro al gate RC2-01. Rivalutazione su V02 |
| B · autorità dei dati | Adattatori in lettura e viste rigenerabili con schema separato dal lock. Una modifica persistente richiede scelta e migrazione locale | Alessandro sul contratto minimo, poi owner locali per ogni mapping |
| C · qualità e risorse | Margine proposto zero, failure bloccanti e censimento dei dati mancanti. Fissare budget e disegno confermativo prima delle misure | Responsabile e revisori prima di RC2-07. Se l’evidenza è insufficiente, registrare HOLD |
| D · priorità e capacità | Proporre SOLARIS come pilota e due filoni intensivi più un task infrastrutturale quale limite indicativo. Possibile sostituzione per blocchi locali | Alessandro seleziona carico, pilota e perimetro prima di RC2-08 |
| E · rilascio, registro e accessi | Approvazioni distinte per tag/release, registro, dispatch e singole coorti. Possibile continuare con fixture fino all’isolamento | Responsabile centrale e titolare del progetto prima di qualsiasi operazione esterna di rollout |
| F · review e seguito immediato | Review Claude ricevuta. La risposta documentale a B1 porta al CONDITIONAL GO tecnico per le correzioni iniziali di RC2-02 | Alessandro decide la chiusura RC2-01 e l’avvio di RC2-02 |

| Rischio / segnale osservabile | Trattamento e condizione di arresto | Owner della verifica |
|---|---|---|
| R1 · release stabile e cinque target abilitati | Verificare selezione alla revisione effettiva. Estensione non isolata → HOLD anche con test locali verdi | Responsabile della distribuzione |
| R2 · runtime risolvibile solo dalla centrale, bytecode o schema assente sul target | Eseguire V02 in checkout pulito senza import centrali, sia con mirror sia senza. Ogni divergenza blocca la consegna | Autore pacchetto e revisore |
| R3 · due record discordanti, perdita di stato o concorrenza | Una fonte per campo, precondizione su SHA, perimetri e passaggio di owner. Ambiguità → HOLD, conservare entrambe le revisioni | Owner del progetto |
| R4 · cache falsa positiva o evidenza promossa | Richiedere dominio, artefatti, dipendenze, no-cache e classe locale. Stop al riuso su qualunque ignoto indispensabile | Revisore scientifico |
| R5 · accesso cross-host o metriche invisibili | Provare dal ricevente, registrare `BLOCKED/NA` con sblocco. Sospendere affermazioni su risparmio o ripresa non osservati | Revisore indipendente |
| R6 · costo CI/gestione maggiore del beneficio | Misurare setup, manutenzione, fallimenti e uso runner. Superato il budget, fermare la campagna e riesaminare il perimetro | Responsabile |
| R7 · gate locali o schema dashboard alterati | Test di compatibilità con il consumer e revisione locale di classi/stop rule. Rinviare l’adozione se un obbligo viene perso | Owner locali e dashboard |
| R8 · input non fidato o divulgazione di dati | Percorsi e comandi ammessi, segreti confinati, log minimizzati. Report non esportabile → conservazione locale e blocco della pubblicazione | Owner dati e CI |

La review indipendente è disponibile sulla PR #7. Il responsabile registra la decisione sul disegno e sull’avvio delle attività elencate nella sezione di ingresso. Le autorizzazioni al pilota e alla distribuzione appartengono ai gate successivi. [Checkpoint](checkpoint.md)
