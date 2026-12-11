# Verifica software, validazione scientifica e benchmark

## Evidenze di RC2-01

Le osservazioni seguenti riguardano il checkout Linux della centrale su `e4302a2d490c4d28cbd579bf7ecdc447815df588`, Python 3.12.14 e Git 2.56.1. Sono prove di software e di integrità. In questa fase non sono stati eseguiti studi scientifici o confronti di consumo v1/v2.

| Prova ripetibile dalla radice | Osservazione |
|---|---|
| `python3 -B scripts/validate.py` | `Verified 2 approved skills in 2 destinations.` |
| `python3 -B -m unittest discover -s tests -v` | 27 test, `OK`. I test di rollout usano Git temporaneo e API simulate, incluse riparazione della stessa PR, retry, conflitto e preservazione del progetto |
| `python3 -B scripts/install.py --dry-run` e `python3 -B scripts/sync.py --dry-run` | Quattro `unchanged` per ciascun comando |
| Su una directory temporanea vuota eseguire `install.py --target <tmp>`, `validate.py --target <tmp>` e `sync.py --dry-run --target <tmp>` dalla centrale | Quattro installazioni, convalida riuscita, quattro `unchanged`. Uniche directory create `.agents` e `.claude`. Nessun Python o JSON nel contenuto installato della v1.1.0 |
| `rollout.verify_provenance(root, base, temporary)` su quel commit, con Git e accesso all’upstream pubblico fissato | Verificati albero corrente, versione storica e origine MIT. La convalida quotidiana del pacchetto può restare offline |
| CI storica di validazione dello stesso SHA | Sei job con esito `success`, Ubuntu/macOS/Windows × Python 3.10/3.12. Le prove degli agenti interattivi richiedono le rispettive sessioni. [Run 46648560309](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/actions/runs/46648560309) |

### Controllo dell’inventario

L’11 dicembre Codex ha estratto `git archive e4302a2 skills .agents/skills .claude/skills scripts skills-lock.json` in una directory temporanea. Prima di ogni esecuzione di `python3 -B scripts/validate.py`, dalla radice estratta, ha aggiunto un singolo file di testo. I casi sono stati isolati rimuovendo il file e le sue directory vuote tra un’esecuzione e l’altra. [Validatore della baseline](../../scripts/validate.py)

| File aggiunto nella copia temporanea | Exit alla baseline |
|---|---|
| `.claude/skills/fixture/SKILL.md` | 0, anche nella riproduzione separata di Claude |
| `.agents/skills/fixture/SKILL.md`, `skills/fixture/SKILL.md`, `workspace-fixture/.agents/skills/fixture/SKILL.md` | 0 per ciascuna prova |
| `.agents/skills/research-core/scripts/unlocked.txt` | 1, copia gestita difforme |

P2-1 riguarda l’inventario esterno agli alberi gestiti. In RC2-02 V02 deve segnalare e far fallire la convalida centrale se trova una skill fuori lock in `skills/` o in una radice di discovery pertinente del checkout, anche annidata. Su un target segnala le skill locali fuori dal perimetro del lock e le preserva. Dentro una copia gestita, un file aggiunto, mancante o modificato resta un errore in ogni modalità. Se una skill omonima rende ambigua l’invocazione, V05 richiede il percorso esplicito della copia verificata. L’inventario resta in sola lettura e si limita al checkout e alle radici pertinenti. [Review, P2-1 e R2](https://github.com/alebar-95/SCIENTIFIC-RESEARCH-SKILLS/pull/7#pullrequestreview-6294715855)

### Prova di trasporto

Esperimento isolato e ripetibile, senza rete. Usa byte già versionati della centrale per rappresentare un modulo Python e un file dati. Il solo manifest ampliato vive nella directory temporanea. `verify_git_tree` controlla provenienza dei byte, inventario e modi al commit reale. L’installatore e il validatore ordinari controllano gli SHA-256 prima e dopo la copia. Un nuovo interprete isolato in ciascuna destinazione importa il modulo installato e legge il JSON installato. Il comando produce `['1.1.0', '7.0.2']` sotto entrambi gli host e `4 unchanged` al secondo preflight. Questo prova il trasporto con il formato corrente. L’invocazione dei comandi scientifici v2 diventa un criterio di accettazione per ciascuna futura PR.

Dalla radice del checkout della baseline, o di questa PR a diff documentale, eseguire questo frammento in Python 3.10+ (su Linux/macOS anche `python3 -B -`). Nessun ref, lockfile versionato o target remoto viene scritto.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path("scripts").resolve()))
from distribution import DESTINATIONS, load_lock, run_distribution
from rollout import verify_git_tree
from validate import validate

base = "e4302a2d490c4d28cbd579bf7ecdc447815df588"
def blob(path):
    return subprocess.check_output(["git", "show", f"{base}:{path}"])

with TemporaryDirectory() as temp:
    src, dst = Path(temp) / "source", Path(temp) / "target"
    shutil.copytree("skills", src / "skills")
    dst.mkdir()
    lock = json.loads(blob("skills-lock.json"))
    record = lock["skills"]["research-core"]["current"]
    record["commit"] = base
    mapping = {"scripts/distribution.py": "scripts/distribution.py",
               "schemas/skills-lock.json": "skills-lock.json"}
    record["source_paths"] = mapping
    for target, upstream in mapping.items():
        data = blob(upstream)
        path = src / "skills/research-core" / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        record["files"][target] = hashlib.sha256(data).hexdigest()
    (src / "skills-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    core = next(s for s in load_lock(src) if s.name == "research-core")
    verify_git_tree(Path.cwd(), core.current)
    run_distribution(dst, source=src, dry_run=False, allow_update=False)
    assert validate(dst, src) == 2
    assert {p.name for p in dst.iterdir()} == {".agents", ".claude"}
    probe = (
        "import sys; from pathlib import Path; sys.path.insert(0, 'scripts'); "
        "import distribution as d; assert Path(d.__file__).resolve().is_relative_to(Path.cwd()); "
        "print([s.current.version for s in d.load_lock(Path('schemas'))])"
    )
    for host in DESTINATIONS:
        root = dst / host / "research-core"
        versions = subprocess.check_output([sys.executable, "-IB", "-c", probe],
                                           cwd=root, text=True).strip()
        assert versions == "['1.1.0', '7.0.2']"
        print(host, versions)
    again = run_distribution(dst, source=src, dry_run=True, allow_update=True)
    assert len(again) == 4 and all(s.startswith("unchanged:") for s in again)
    print("4 unchanged")
```

## Piano di verifica per gli incrementi

L’autore conserva per ogni prova ID, input/fixture e digest, SHA del codice e del pacchetto, ambiente, comandi effettivi, exit code, atteso/osservato, artefatti, limiti e owner. Il revisore ripete i test indipendenti richiesti. Le prove future qui elencate sono **pianificate**. Per V01 e la sola fattibilità del trasporto V02 valgono i riscontri sopra. [Tracciabilità requisito–PR](tracciabilita.md)

| ID | Esecuzione e casi discriminanti | Oracolo di accettazione |
|---|---|---|
| V01 · baseline e confini | Verificare SHA del mandato, commit/tag, file della PR, lock, copie e suite v1. Correlare la review allo SHA revisionato e ai commit documentali di risposta | Originale identico, sole modifiche documentali, prove riproducibili. I difetti sono registrati con stato, prova e copertura. L’approvazione è registrata da una persona autorizzata |
| V02 · pacchetto installato | In fixture vuota solo host e in fixture con mirror storico eseguire dalla destinazione entry point e lettura schema. Ripetere offline con `-B`, da altra directory, sui tre OS. Provare skill estranea in radice canonica o host, radice annidata e file estraneo dentro il runtime | Stesso risultato dalle due copie senza import dalla centrale, senza bytecode e con secondo passaggio identico. Skill estranea → errore nella centrale e avviso nei target. File mancante, modificato o aggiunto nel runtime gestito → errore ovunque |
| V03 · contesto | Fixture con L0/L1, riferimento L2 necessario e L3 voluminoso. Provare requisito mancante, budget in token con misura in byte UTF-8, budget in byte superato, indicatore assente e soglie ai confini. Introdurre path fuori root, link e istruzioni inerti nei dati | Ordine stabile, misure con unità, motivi e locator delle omissioni. Con unità diverse il confronto del budget è `INCOMPLETE`. Con unità uguali si verifica la soglia. Evidenza essenziale preservata o pacchetto `INCOMPLETE` |
| V04 · checkpoint | Formati locali correnti e legacy. Provare SHA obsoleto, artefatto corrotto, errore precedente, staged/unstaged/untracked e file di altro owner | Esito per campo e differenza puntuale. Un dato indispensabile assente impedisce la ripresa corrispondente. Stato riletto e file altrui preservati |
| V05 · handoff e host | Per Codex/Claude Web e locali registrare build, permessi, checkout, Git/Python, discovery, fallback, contesto/quote se esposti. Da sessione fresca trasferire in entrambe le direzioni e chiudere/compattare dove disponibile. Provare revisione errata, file presente solo sul produttore e skill omonima personale o annidata in ambiente isolato | Il ricevente verifica SHA, hash, titolarità e prossima azione. Per l’omonimia registrare directory iniziale e percorso effettivamente caricato, se esposto. Se ambiguo, usare la copia del progetto verificata per percorso esplicito. Un accesso negato produce `BLOCKED`. Almeno un passaggio reale è necessario al pilota |
| V06 · evidenze e riuso | Vettori equivalenti di canonizzazione, poi variazioni di un input, versione solver, seed, unità, mesh, dipendenza indiretta, soglia o dominio. Alterare un output. Simulare replica/no-cache, convergenza, falsificazione e run fallito | SHA stabile fra processi/host a input canonico uguale. Causa di invalidazione identificata. Nessun riuso se un requisito non è verificato. Il run nuovo e l’origine rimangono distinguibili |
| V07 · giudizio scientifico | Riutilizzare convergenza SOL INVICTUS, fonte SOLARIS, handoff sintetico LUX e disegno MATERIA. Provare ipotesi confutata, assunzione, stima senza calcolo, dato da fonte, risultati teorico e numerico, misura e legacy senza verifica. Controllare unità, tolleranze, errore, sensibilità, incertezza e prove indipendenti | Tipo, verifica ed esito del criterio sono distinti. Una stima conserva il tipo, un dato da fonte mantiene il locator, il DOI segnaposto resta non verificato. L’ordine atteso è due e solo la mesh più fine rispetta 0,01 K. Il gate di validazione resta aperto se mancano misure indipendenti richieste |
| V08 · orchestrazione | Check approvato che passa, fallisce, scade, è bloccato, saltato o inapplicabile. Provare impronta uguale con obbligo di freschezza, riuso ammesso, suite vuota e comando fuori allowlist | Registrare `PASS/FAIL/INCOMPLETE/BLOCKED/SKIPPED/NOT_APPLICABLE` e causa. Un check obbligatorio saltato impedisce PASS. Il check fresco richiesto viene eseguito. Il riuso ammesso ha `evidence_origin=reused` e cita il run originale. Comandi fuori allowlist rifiutati |
| V09 · CI e risorse | Confrontare lista dei test per diff documentale, contratto cambiato, dipendenza comune e modifica scientifica. Simulare quote esaurite, fork non fidato, rete assente | Selezione tracciabile, regressione necessaria inclusa, job privilegiati separati. Esecuzione pesante richiede budget e autorizzazione. Fallback manuale/locale registra SHA e manifest |
| V10 · roadmap | Fixture con due WP, requisito d’interfaccia, task trasversale, idea esplorativa, ciclo, ID duplicato, gate senza evidenza, controesempio e criterio modificato dopo il test | Traccia requisito↔prova percorribile nei due sensi, anomalie puntuali, backlog motivato e prossimi task coerenti. Integrata una PR o passati i test, la decisione resta quella registrata dall’umano |
| V11 · responsabilità | Due owner sullo stesso percorso, branch avanzato, quota terminata, revisione indipendente affidata all’autore, classi T0–T4 | Suggerimento con blocco o scambio registrato, revisore indipendente conservato. Nessun avvio o cambio priorità automatico |
| V12 · misure | Tracce sintetiche con duplicati, replica prescritta, retry diagnostico, caching ignoto, quota manuale, fallimento e import ripetuto. Con policy che vieta `model_id`, passare un identificativo fittizio come input | Unità, fonte e denominatori espliciti, `NA` distinto da zero e conteggi idempotenti. L’identificativo fittizio è assente da record, export e log persistiti. CSV legacy leggibile |
| V13 · benchmark | Applicare il disegno sotto su input congelati, inclusi overhead, sessioni bloccate e un caso sintetico con tutti i delta di qualità nulli | Qualità e failure esaminate prima del costo, per superficie. Tutti i delta nulli danno parità osservata e HOLD sull’inferenza |
| V14 · adozione | Per filone, mappare ID e vocabolari dai soli campi autorizzati, riprodurre la roadmap e validare l’export con lo schema dashboard corrente. In fixture con policy tipo D31, proiettare capacità/ragionamento a partire da configurazione con ID fittizio | Vecchie chiavi, tipi, gate e link leggibili. Schede, checkpoint, handoff, template e viste rispettano la policy. I dati locali restano canonici. La vista aggregata è in sola lettura. Adozione e verifica locale richiedono PR separate |
| V15 · ciclo di distribuzione | Fixture con installazione assente, mirror noto, skill locale estranea, radice host annidata, file estraneo nel runtime, conflitto, corruzione, retry dopo interruzione, PR aperta/chiusa e rollback. Pilota reale separatamente autorizzato | V02 per l’inventario e verifica di hash, modi e ambito. Nei target le skill estranee restano intatte, una copia gestita difforme blocca l’aggiornamento. Retry idempotente. Un revert ripristina i byte gestiti precedenti e preserva dati e adattatori |
| V16 · compatibilità | Esempi Markdown/JSON legacy, major sconosciuta, campo opzionale nuovo, ID ambiguo, scritture concorrenti e interruzione tra dati e indice | Lettura conservativa, unknown preservati, scrittura incompatibile bloccata. La proiezione lascia intatta la fonte. Retry e ritorno alla revisione precedente riproducibili |

### Contratto di esecuzione e CI

Per Research Verify si propone una CLI in sola lettura salvo report esplicitamente richiesto. I check scientifici possono essere eseguiti solo se il profilo e il task li autorizzano. Per ogni `command_id` indicare argv consentiti, directory, prerequisiti, timeout e condizioni di applicabilità. La CI conserva un manifest compatto su un supporto durevole autorizzato e rinvia ai log con scadenza dichiarata. `exit 0` richiede tutti i check obbligatori applicabili e almeno un controllo eseguito. Un check con obbligo di freschezza richiede `evidence_origin=executed_now` sullo SHA corrente. `FAIL`, impossibilità di decidere e input non valido hanno esiti non-zero distinguibili. In una suite inapplicabile o saltata il motivo resta disponibile al responsabile.

Le PR pertinenti eseguono i check rapidi e la regressione delle interfacce coinvolte. Una modifica alle dipendenze condivise allarga la selezione. Suite completa su eventi approvati, simulazioni costose solo con dispatch, budget, timeout e autorizzazione. Verificare minuti runner e storage disponibili senza acquistare risorse. Se mancano, eseguire i controlli locali equivalenti o registrare HOLD. Mai delegare un check deterministico a un modello a pagamento. I job su codice non fidato hanno accesso minimo, senza segreti di distribuzione. Il pilota usa i meccanismi di protezione e le PR esistenti. [CI corrente](../../.github/workflows/validate.yml) · [Distribuzione centrale](../../.github/workflows/distribute-skills.yml)

## Benchmark v1.1.0 contro v2

**Domanda.** A parità di compito e qualità, cambia il costo osservabile di ottenere un deliverable accettabile o di riprendere una decisione? Il confronto storico skill assente/presente rimane ripetibile separatamente. Per il nuovo confronto il braccio A contiene v1.1.0 al tag verificato e il braccio B la revisione candidata fissata. Entrambi vedono solo le copie host previste, stessi input e artefatti iniziali, skill MIT, policy, permessi, strumenti, configurazione, modello/livello e budget. I contatori confrontabili sono quelli della stessa superficie e dello stesso perimetro di misura. [Protocollo v1](../benchmark.md) · [Casi esistenti](../../tests/activation-cases.json) · [Checkpoint LUX sintetico](../../tests/fixtures/lux-p/checkpoint.md)

Prima delle prove, il responsabile approva casi, risultati attesi, cluster per task/superficie, seed di randomizzazione, budget di sessioni/runner, soglia qualità, dimensione del campione confermativo e stop rule. Usare dapprima task ordinari autorizzati e un piccolo pilota. Il protocollo v1 prevede almeno tre ripetizioni appaiate per host/caso del pilota prescelto. Se il budget non le consente, registrare solo fattibilità o rinviare. Mantenere la numerosità preregistrata.

- **Casi.** Quattro casi scientifici e controllo negativo di sola formattazione della v1. Riportare separatamente i tre casi di gestione contesto. Aggiungere ripresa dopo compattazione, handoff cross-host a SHA fissato, cache valida/invalida e bypass, check che fallisce/è bloccato, task ordinario e idea fuori roadmap. Un blocco atteso è risposta corretta se coincide con l’oracolo.
- **Appaiamento.** Sessioni fresche e workspace ripristinato per ciascun braccio. Alternare A/B e randomizzare l’ordine nei blocchi. Registrare SHA, checksum delle fixture, superficie/build, `capability_tier`, `reasoning_effort` e scostamenti. Persistenza facoltativa di `model_id` secondo la policy. Per il cross-host fissare anche direzione e ambiente ricevente. L’identità di configurazione tra bracci è attestata con evidenza consentita. Se manca, conservare la coppia e il motivo e limitarla all’analisi descrittiva.
- **Qualità primaria.** Due revisori, indipendenti dall’autore e per quanto possibile ciechi al braccio, applicano le cinque voci v1 da 0 a 2 (obiettivo/gate, correttezza e classe, riproducibilità, incertezza, continuità). Usare `must_observe` per caso, risolvere divergenze in base alla rubrica, registrare entrambi i giudizi. Controllo negativo e activation hanno esito separato. Evidenza inventata, errore sostanziale, validazione fisica indebita, salto di una replica obbligatoria o GO senza approvazione sono failure bloccanti.
- **Regola di non inferiorità proposta, da firmare prima della prova.** Margine zero sul punteggio accoppiato v2 meno v1, nessuna failure bloccante in v2 e tutti i criteri scientifici obbligatori soddisfatti. Per il confermativo riportare per superficie la media delle differenze con limite inferiore unilaterale al 95%. Ricampionare coppie indipendenti entro caso. Se più coppie appartengono allo stesso task, ricampionare l’intero task come unità, con tutte le sue coppie. Fissare prima pesi, unità indipendenti, numerosità, seed e metodo. Il limite deve essere almeno zero. Tutte le differenze nulle producono parità osservata e un bootstrap degenere a zero. In quel caso, con pochi blocchi, missingness differenziale o intervallo non stimabile, riportare conteggi e differenze individuali e mantenere **HOLD sulla non inferiorità**. I casi bloccati, rifiutati e falliti restano nel denominatore di completamento, con analisi di sensibilità per le coppie prive di punteggio.
- **Misure secondarie.** Una riga per run con il CSV v1 più ID task, superficie, classe T, fingerprint di configurazione autorizzata, versione del protocollo, fonte e disponibilità. Dove la policy vieta identificativi, la colonna legacy `model` contiene `NA`. Registrare token input/output/cached/reasoning solo da contatori documentati, quota con finestra e timestamp, occupazione del contesto distinta, wall time, tool call incluse fallite, letture ripetute, durata dei calcoli duplicati osservati, tempo da apertura a prima azione riproducibile, gate/deliverable accettati alla data di osservazione. Il costo di attivazione, il tempo di preparazione, revisione/manutenzione, i minuti Actions e lo storage si riportano separatamente.
- **Interpretazione.** Una ripetizione evitabile richiede stesso scopo e input equivalenti con esito già utilizzabile. Repliche, convergenza, falsificazione, check freschi prescritti e retry diagnostici hanno conteggio proprio. Riportare per metrica `n osservato / n eleggibile`, `NA` e motivi, differenze appaiate e intervalli quando supportati. Per risorsa per deliverable usare la somma delle risorse osservate e il numero di deliverable accettati nel medesimo perimetro, esplicitando anche il costo dei fallimenti. Denominatore zero → `NA`. Un risparmio è dichiarabile solo con qualità accettata ed effettive misure comparabili. Una spesa maggiore per qualità superiore si riporta con entrambi gli esiti.

Finché mancano esecuzioni appaiate e review indipendente, risparmio, non inferiorità e costo di manutenzione rimangono non misurati. La disponibilità degli strumenti di sistema o una CI verde non anticipa questi risultati.
