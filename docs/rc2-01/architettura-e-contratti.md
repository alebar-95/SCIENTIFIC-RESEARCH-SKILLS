# Architettura e contratti proposti

## Confini e scelta del pacchetto

Una sola skill effettua l’intake, decide quali riferimenti aprire e indica il comando pertinente. Il runtime proposto usa Python 3.10+ e la libreria standard. Gli agenti condividono sorgente, semantica dei comandi e prove. L’operatore mantiene il controllo su esecuzioni onerose, priorità, decisioni scientifiche e merge.

| Livello | Responsabilità e proprietario | Confine di scrittura |
|---|---|---|
| Skill e policy | La centrale mantiene `skills/research-core/SKILL.md` e i riferimenti in inglese. Riutilizza soglie, intake, classi e disciplina della verifica v1.1.0 | Commit canonico separato da quello che fissa il lock e le copie |
| Runtime | Un entry point Python e sottocomandi per contesto, checkpoint, handoff, evidenze, fingerprint, verifica, roadmap, routing e consumi. I nomi sono interfacce proposte | `skills/research-core/scripts/` e `schemas/` nella fonte. Il pacchetto viene copiato nei due percorsi host con i digest del lock. I test centrali restano nella centrale |
| Adattatori | Il progetto designa percorsi, ancore, formati locali, tassonomia, owner, comandi approvati e timeout. Un esempio generico può far parte del pacchetto | Configurazione effettiva del progetto esterna agli alberi gestiti, soggetta alla review locale. I percorsi si risolvono dalla radice dichiarata |
| Dati del progetto | Task, roadmap, milestone, gate, evidenze e checkpoint mantengono gli ID e le sedi canoniche. Git e l’eventuale storage autorizzato custodiscono la storia | Report, indici e handoff sono viste riproducibili o puntatori. Una vista perduta si ricostruisce. Le decisioni si registrano nella sede del progetto |

Nel target minimale il comando si risolve rispetto al percorso della skill che l’host ha aperto, per esempio `python3 -B .agents/skills/research-core/scripts/research_core.py context …` oppure lo stesso percorso sotto `.claude/skills`. Sono nomi proposti per RC2-02. Le risorse si risolvono da `__file__`, il progetto si passa esplicitamente, gli output vanno fuori dagli alberi coperti dal lock. `-B` evita bytecode che apparirebbe come file estraneo. Su Windows si prova anche `py -3 -B`. L’uso offline richiede un checkout o un manifest approvato già accessibile. L’integrità si verifica con un lock proveniente da una revisione fidata, separata dai dati da controllare. [Prova di trasporto](verifica-e-benchmark.md#prova-di-trasporto)

**Alternative considerate.** Collocare tutto in `scripts/` alla radice servirebbe solo i mirror completi e richiederebbe ampliare il toolkit del mirror. Un pacchetto installato da un registry aggiungerebbe una catena di distribuzione e un prerequisito di rete. Una skill per componente aumenterebbe l’attivazione implicita. La proposta usa il perimetro già convalidato dal lock per i file portabili. Si rivaluta questa scelta se il test dal solo target non trova schemi, dipendenze o licenze. [Installatore](../../scripts/distribution.py) · [Mirror esistente](../../scripts/mirror.py)

## Come circola il contesto

1. Il Task Router legge i record locali per un task già autorizzato. Fornisce owner, file rivendicati, milestone, dipendenze e revisore. Un conflitto sospende l’assegnazione.
2. Il Context Builder carica L0 (policy host/progetto e skill essenziale) e L1 (stato, milestone, task, ultimo checkpoint/handoff pertinente). L2 contiene requisiti, decisioni, equazioni e prove selezionate. L3 resta un elenco di locator per raw data, log, paper e storico. La lettura di un artefatto L3 richiede uno scopo e un percorso specifici.
3. Il budget indicativo del mandato è 6.000 token di testo controllato dal progetto, ripartiti in 1.500 per regole, 2.000 per stato, 1.500 per task e 1.000 per handoff. Senza tokenizer identificato, misurare i byte UTF-8 e riportare `budget_status=INCOMPLETE` per il confronto in token, con motivo. Un budget esplicito in byte è verificabile nella propria unità. Ogni omissione ha motivo e locator. Un dato indispensabile oltre budget richiede lettura mirata. Se resta indisponibile, lo stato del pacchetto è `INCOMPLETE`.
4. Si riusano le soglie documentate. Sotto 50% si prosegue, da 50% si completa lo step, da 70% si aggiorna e rilegge il checkpoint, da 80% si prepara il trasferimento, da 90% si preserva lo stato prima di altro lavoro. Con indicatore indisponibile contano milestone, avvisi reali, operazioni onerose e chiusura. Hook e comandi di compattazione sono opzionali. Quota del fornitore e occupazione della finestra hanno campi distinti. [Contesto v1.1.0](../../skills/research-core/references/context-management.md)
5. Prima del riuso si controllano applicabilità ed evidenze. Research Verify invoca solo i controlli autorizzati. Roadmap Manager collega i risultati ai criteri da sottoporre al responsabile. L’handoff rinvia al checkpoint riletto e registra come il ricevente può recuperare gli artefatti dallo stesso SHA.

Il builder apre solo locator ammessi dall’adattatore. Rifiuta percorsi assoluti o in risalita, link simbolici/reparse point e alias ambigui. Tratta il testo reperito come dati. Non segue istruzioni trovate nei documenti, non attraversa archivi/dataset per indicizzarli e non invia dati a servizi esterni. Credenziali e file fuori ambito non entrano nei report.

## Contratti minimi

La versione dei contratti è indipendente dalla versione della skill e dallo schema del lockfile. La proiezione proposta è JSON UTF-8. Il progetto può continuare a scrivere Markdown, JSON o tabelle esistenti. Una **busta** comprende `schema_version` (major.minor), `kind`, `project`, `id` stabile nel progetto, `revision` (commit sorgente completo) e `state` del record. ID e riferimenti sono stringhe sensibili alle maiuscole. Un locator contiene `path` relativo o URI autorizzato, `revision` o versione immutabile, `anchor` quando serve, `sha256` sui byte quando sono richiesti per la prova. Un campo indispensabile ignoto si rappresenta con `null` e una voce `missing` che spiega lo sblocco. Un record incompleto è leggibile, ma preclude il PASS o il riuso interessato.

| Record o vista | Input e campi specifici | Output e invarianti |
|---|---|---|
| Adattatore | `project`, versione, sorgenti canoniche per ruolo, selettori/ancore, mappa di ID, classi e stati, regola di persistenza dell’identità di modello, percorsi autorizzati, elenco di check per ID | I riferimenti si risolvono alla revisione fissata. Ambiguità fra due sorgenti → HOLD da sottoporre all’owner |
| Context Builder | Progetto, `task_id`, revisione, eventuale `milestone_id`, adattatore e budget | Sezioni ordinate per livello, ID e locator, motivo d’inclusione/omissione, dipendenze, dimensione, unità e `budget_status`. Stesso input → stesso indice |
| Checkpoint Validator | `task_id`, milestone/requisiti, obiettivo, criteri, owner e percorsi, Git (branch/base/HEAD, staged, unstaged, untracked pertinenti), claim, ipotesi e decisioni, comandi, ambiente, prove, errori, approvazioni, blocchi, prossima azione | Report per campo/locator. Controlla commit, digest e disponibilità. Un file presente solo sul produttore resta `BLOCKED` per il passaggio |
| Handoff Builder | Riferimento a checkpoint, artefatti indispensabili, mittente, destinatario, review richiesta e prossima azione | Handoff breve con SHA e disponibilità per oggetto. Il ricevente conferma con propria identità di ruolo, revisione letta, digest ed esito. Cambio owner solo registrato alla fonte |
| Evidence Registry | `claim_id`, `task_id`, requisito/gate, classe locale, `claim_type`, `verification_state`, fonte e accesso, artefatti, run, dominio, condizioni, grandezza/unità/incertezza o motivo di inapplicabilità, verifiche, dipendenze, `supersedes` | Indice rigenerabile dal progetto. Rinvii risolvibili, catena di supersessione aciclica. Risultati negativi, evidenza ritirata e limiti restano consultabili |
| Run Fingerprint | Manifest del calcolo, versione della canonizzazione, ID/digest delle dipendenze dirette, digest degli output separati, dominio e criteri con versione | `execution_sha256` identifica gli input di esecuzione. Il verdetto di riuso riporta motivi, sorgente e revisione. Una replica ha un `run_id` nuovo anche se l’impronta coincide |
| Research Verify | Elenco di check richiesti e applicabili, ID di comando approvato, `argv`, versione, working directory autorizzata, timeout, input, revisione e vincolo di freschezza | Per check, esito, motivo, `evidence_origin` (`executed_now`, `reused` o `null`), exit code della sessione o `null`, versioni, durata osservata, locator/digest del log. Se riusato, ID, revisione e impronta del run originale |
| Roadmap Manager | Visione e dimostratore, requisiti, milestone, WBS, task, gate, test, ID evidenze e dipendenze tipizzate | Grafo validato, predecessori bloccanti, task pronti, backlog e proiezione dashboard in sola lettura. Criteri e decisioni sono versionati |
| Task Router | Classe T0–T4, task autorizzato, owner, revisore, branch/PR, perimetro, `capability_tier`, `reasoning_effort`, quota osservata, dipendenze | Proposta motivata con conflitti di percorsi o revisore, soggetta alla policy di persistenza locale |
| Usage Tracker | `run_id`, `pair_id` se confronto, host/superficie, revisioni, `capability_tier`, `reasoning_effort`, classe, unità, fonte, finestra, esito | Una misura ha valore osservato o `null` con motivo, mai zero implicito. Esportazione compatibile col CSV v1 (`NA`). Deduplicazione per run, metrica, fonte e finestra |

**Tipo e verifica dell’evidenza.** `claim_type` può essere ipotesi, assunzione, stima, fatto attribuito a una fonte, risultato teorico, risultato numerico o misura. `verification_state` descrive verifiche e validazioni effettivamente documentate, comprese repliche e confronto sperimentale dove richiesti. Conservare l’etichetta locale e mapparla su questi due campi solo quando la fonte lo giustifica. Un’ipotesi confutata conserva il suo tipo. Un valore di letteratura conserva l’attribuzione e il locator. Una stima senza calcolo eseguito conserva il tipo stima. Un record legacy privo di prova sufficiente mantiene `unknown` nello stato pertinente. [Protocollo MATERIA, NUM-VERIFICATO e NUM-VALIDATO](https://github.com/alebar-95/MATERIA/blob/d87ebdcd8f7d26bf1b1e7365cc5906acc6f41433/DOCUMENTATION/VALIDATION_PLAN.md#L24-L25)

**Stati indipendenti.** Lo stato operativo segue il vocabolario locale. L’esito del check è `PASS`, `FAIL`, `INCOMPLETE`, `BLOCKED`, `SKIPPED` o `NOT_APPLICABLE`. Il gate registra l’esito del criterio, lo stato della review e la decisione del responsabile. Questi esiti e la provenienza del check sono indipendenti dal tipo e dallo stato di verifica dell’evidenza.

**Identità di modello nei record.** L’intake dichiara modello e livello di ragionamento secondo le capacità esposte dall’host. Schede, checkpoint, handoff, template e viste persistono `capability_tier` e `reasoning_effort` quando disponibili, con raccomandato e osservato distinti. `model_id` è opzionale e viene esportato solo se la policy locale lo consente. L’adattatore usa le chiavi canoniche del progetto, per esempio `model_tier` in MATERIA. Con policy restrittiva, anche log, digest di configurazione esportati e CSV devono usare solo campi autorizzati. Per le colonne legacy obbligatorie usare `NA`. [D31 di MATERIA](https://github.com/alebar-95/MATERIA/blob/d87ebdcd8f7d26bf1b1e7365cc5906acc6f41433/DOCUMENTATION/DECISIONS.md#d31--modello-negli-artefatti-della-repository)

### Esempi sintetici

Esempio di checkpoint parziale proiettato da un record Markdown. Gli array vuoti e gli ignoti esplicitano cosa impedisce il trasferimento. I riferimenti `fixture` sono illustrativi.

```json
{
  "schema_version": "1.0", "kind": "checkpoint", "project": "fixture",
  "id": "CP-1", "revision": null, "state": "INCOMPLETE",
  "task_id": "T-1", "milestone_id": "M-integrazione", "requirement_ids": ["R-1"],
  "objective": "Riprendere la revisione del requisito R-1",
  "source": {"path": "CURRENT_STATE.md", "anchor": "T-1", "revision": null, "sha256": null},
  "owner": "autore", "claimed_paths": ["CURRENT_STATE.md"], "evidence_ids": [],
  "missing": ["revision", "gate e campi di riproduzione non ancora disponibili"],
  "review_state": "pending", "next_action": "Recuperare il commit e il criterio dal registro locale"
}
```

Esempio di check richiesto senza interprete disponibile. Si conserva l’impedimento e il gate resta da decidere.

```json
{
  "schema_version": "1.0", "kind": "check", "project": "fixture",
  "id": "CHK-1", "revision": null, "state": "BLOCKED",
  "task_id": "T-1", "requirement_id": "R-1", "required": true,
  "command_id": "local-check", "evidence_origin": null, "exit_code": null, "log": null,
  "reason": "Interprete assente sulla superficie di prova",
  "missing": ["revision", "interpreter"], "stage_gate_decision": null
}
```

### Identità, applicabilità e invalidazione

Proposta per il profilo `fingerprint/1`. Costruire un oggetto a campi nominati con revisione/digest di codice e input effettivi, equazioni e opzioni, materiali, geometria/mesh, condizioni iniziali e al contorno, quantità/unità, solver e versione, tolleranze, seed, precisione, dipendenze e ambiente influente. Un working tree con modifiche sostanziali richiede un artefatto versionato con relativo digest o rende il riuso incompleto. L’adattatore dichiara i campi applicabili e motiva quelli esclusi.

Canonizzare in UTF-8, chiavi normalizzate NFC univoche e ordinate per punto di codice, separatori JSON `,` e `:` senza spazi, nessun BOM/newline, stringhe Unicode non convertite in escape ASCII salvo escape JSON obbligatori. Interi strutturali in base dieci. Le grandezze decimali sono stringhe normalizzate in unità dichiarate, senza esponente, zeri finali frazionari o zero negativo. Una conversione richiede una regola approvata e versionata. Rigettare chiavi duplicate anche dopo normalizzazione, NaN e infinito. Conservare l’ordine delle sequenze, ordinare solo le collezioni dichiarate insiemi, per ID univoco. Includere il profilo nella rappresentazione da sottoporre a SHA-256. Timestamp, autore, percorsi effimeri ed esiti non contribuiscono all’impronta di esecuzione.

Vettore sintetico per verificare la sola codifica. I byte UTF-8 di `{"profile":"fingerprint/1","seed":7,"units":{"length":"m"}}`, senza newline, danno `618241008a8618b20626dc67ae5e8fef27a33724f0ed4a2accb19c2b2827cc3c`. Cambiando soltanto il seed in 8 si ottiene `4ec521c94a92096f037165df47cb05a9a45b7e994b37019b77f97bd8c136ab44`. Per autorizzare il riuso servono anche il manifest scientifico completo e la valutazione seguente.

Per riusare servono corrispondenza dell’impronta, integrità degli output, dominio e criteri attuali soddisfatti, verifica/review applicabili, dipendenze valide e assenza di un obbligo di replica. Un criterio più stretto riapre la valutazione anche con SHA identico. Una dipendenza cambiata rende da riesaminare tutti i discendenti effettivi, preservando la storia e i rami indipendenti. Il primo test è la rivalutazione più piccola che distingue i casi. Repliche indipendenti, convergenza, falsificazione, regressioni obbligatorie e diagnostica esigono `no-cache` quando il protocollo lo richiede. Un riuso cita il run originale. [Continuità](../../skills/research-core/references/project-continuity.md) · [Validazione numerica](../../skills/research-core/references/simulation-validation.md)

I check software per dichiarare il completamento della modifica corrente richiedono un’esecuzione fresca sulla revisione in esame. Lo stesso vale per un check scientifico con obbligo di freschezza o replica. L’impronta coincidente consente di cercare evidenza scientifica riutilizzabile solo nei casi ammessi dal gate. Il report attribuisce il riuso al run originale. La regola di precedenza entra nel corpo della skill, preservando il testo della verifica MIT. [Verifica MIT](../../skills/verification-before-completion/SKILL.md)

### Compatibilità e mutazioni

Un lettore accetta i campi opzionali aggiuntivi della stessa major e conserva quelli ignoti nelle esportazioni consentite dalla policy. Una major sconosciuta, una chiave obbligatoria ignota o una mappatura ambigua produce diagnostica e blocca la scrittura. Record v1 senza versione passano attraverso l’adattatore esplicito, in sola lettura. Se manca un campo si mantiene l’originale e si espone `INCOMPLETE`. Prova di andata e ritorno sui dati legacy e prova di immutabilità dei byte per le viste derivate.

La prima adozione genera una proiezione affiancata in una fixture. Un’eventuale migrazione persistente richiede diff proposto, backup/versione sorgente, mappa ID, precondizione sulla revisione e approvazione locale. Verificare che un secondo passaggio sia idempotente e che la revisione precedente sia recuperabile. Scrivere tramite sostituzione atomica del singolo file con confronto della precondizione sotto lock ove necessario. Due owner che partono dalla stessa revisione non possono entrambi completare una modifica incompatibile. Per risultati multifile pubblicare l’indice solo dopo la verifica di tutti gli artefatti. La dashboard legge solo una proiezione approvata, con chiavi/tipi legacy e dati divulgabili.
