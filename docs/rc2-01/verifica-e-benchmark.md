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
| V01 · baseline e confini | Verificare SHA del mandato, commit/tag, file della PR, lock, copie e suite v1. Identificare PR e stato di review | Originale identico, sole modifiche documentali, prove riproducibili. L’approvazione è registrata da una persona autorizzata |
| V02 · pacchetto installato | In fixture vuota solo host e in fixture con mirror storico installare/aggiornare il pacchetto. Dalla destinazione, senza fonte centrale nel percorso di import, eseguire entry point e lettura schema per ogni sottocomando introdotto. Ripetere offline con `-B`, da una directory diversa e su tutti e tre gli OS | Stesso risultato da ogni copia, nessun `__pycache__` nel pacchetto, sorgente assente tollerata, secondo passaggio identico. Un file o schema mancante, modificato o non inventariato viene rilevato |
| V03 · contesto | Fixture con L0/L1, riferimento L2 necessario e L3 voluminoso. Simulare requisito mancante, budget superato, indicatore assente e soglie ai confini. Introdurre path fuori root, link e istruzioni inerti nei dati | Letture limitate agli input ammessi, ordine stabile, misure con unità, motivi e locator delle omissioni. Evidenza essenziale preservata o `INCOMPLETE` |
| V04 · checkpoint | Formati locali correnti e legacy. Provare SHA obsoleto, artefatto corrotto, errore precedente, staged/unstaged/untracked e file di altro owner | Esito per campo e differenza puntuale. Un dato indispensabile assente impedisce la ripresa corrispondente. Stato riletto e file altrui preservati |
| V05 · handoff e host | Per Codex/Claude Web e locali registrare build, permessi, checkout, Git/Python, discovery reale e fallback esplicito, contesto/quote se esposti. Da sessione fresca trasferire Codex→Claude e Claude→Codex, chiudere/compattare dove disponibile. Negativi con revisione errata, accesso negato e file presente solo sul produttore | Il ricevente identifica SHA, verifica hash, accesso e titolarità dei file, riprende dalla prossima azione e conferma con propria evidenza. Un accesso negato produce `BLOCKED`. Almeno un passaggio reale è necessario al pilota |
| V06 · evidenze e riuso | Vettori equivalenti di canonizzazione, poi variazioni di un input, versione solver, seed, unità, mesh, dipendenza indiretta, soglia o dominio. Alterare un output. Simulare replica/no-cache, convergenza, falsificazione e run fallito | SHA stabile fra processi/host a input canonico uguale. Causa di invalidazione identificata. Nessun riuso se un requisito non è verificato. Il run nuovo e l’origine rimangono distinguibili |
| V07 · giudizio scientifico | Riutilizzare i casi di convergenza SOL INVICTUS, fonte SOLARIS, handoff sintetico LUX e disegno MATERIA. Il revisore verifica ipotesi e alternative, dimensioni/unità, tolleranze preregistrate, errore numerico, sensibilità, incertezza e confronto indipendente pertinente | Per la fixture di convergenza l’ordine atteso è due e solo la mesh più fine rispetta 0,01 K. Un DOI segnaposto resta non verificato. Simulazioni e test software mantengono la loro classe. Se il modello richiede misure indipendenti e mancano, quel gate resta aperto |
| V08 · orchestrazione | Check approvato che riesce, fallisce, scade, dipende da tool assente, viene saltato o è inapplicabile. Suite vuota e mix di esiti. Tentare un comando fuori allowlist | Registrare `PASS/FAIL/INCOMPLETE/BLOCKED/SKIPPED/NOT_APPLICABLE` e causa. Fallimento effettivo prevale. Prerequisito mancante o obbligatorio saltato impedisce PASS. Solo check applicabili completati possono sostenere un esito positivo. Nessun comando non autorizzato eseguito |
| V09 · CI e risorse | Confrontare lista dei test per diff documentale, contratto cambiato, dipendenza comune e modifica scientifica. Simulare quote esaurite, fork non fidato, rete assente | Selezione tracciabile, regressione necessaria inclusa, job privilegiati separati. Esecuzione pesante richiede budget e autorizzazione. Fallback manuale/locale registra SHA e manifest |
| V10 · roadmap | Fixture con due WP, requisito d’interfaccia, task trasversale, idea esplorativa, ciclo, ID duplicato, gate senza evidenza, controesempio e criterio modificato dopo il test | Traccia requisito↔prova percorribile nei due sensi, anomalie puntuali, backlog motivato e prossimi task coerenti. Integrata una PR o passati i test, la decisione resta quella registrata dall’umano |
| V11 · responsabilità | Due owner sullo stesso percorso, branch avanzato, quota terminata, revisione indipendente affidata all’autore, classi T0–T4 | Suggerimento con blocco o scambio registrato, revisore indipendente conservato. Nessun avvio o cambio priorità automatico |
| V12 · misure | Tracce sintetiche con chiamate duplicate, replica prescritta, retry diagnostico, caching ignoto, quota manuale datata, run fallito e import ripetuto | Unità e fonte esplicite, `NA` distinguibile da zero, denominatori noti. Nessun doppio conteggio, anche quando il run è importato due volte |
| V13 · benchmark | Applicare il disegno sotto su input congelati, includendo controlli negativi, overhead e sessioni bloccate | Qualità e failure esaminate prima del costo. Risultati separati per superficie. Evidenza insufficiente resta inconcludente |
| V14 · adozione | Per ogni filone fixture dai soli campi autorizzati, mappa di ID e vocabolari. Riprodurre una roadmap locale e leggere l’export con il consumatore dashboard corrente e il suo schema | Vecchie chiavi/tipi leggibili. Idoneità, privacy, gate, ID e link preservati. La vista aggregata non scrive sulle fonti. Adozione e verifica locale richiedono PR separate |
| V15 · ciclo di distribuzione | Fixture con installazione assente, mirror noto, conflitto locale, corruzione, retry dopo interruzione, PR già aperta/chiusa e rollback. Pilota reale separatamente autorizzato | Preflight sicuro, hash/modi e ambito verificati. Retry idempotente. Il revert per PR ripristina i precedenti byte gestiti e lascia integri dati e adattatori. Nessuna estensione oltre la lista autorizzata |
| V16 · compatibilità | Esempi Markdown/JSON legacy, major sconosciuta, campo opzionale nuovo, ID ambiguo, scritture concorrenti e interruzione tra dati e indice | Lettura conservativa, unknown preservati, scrittura incompatibile bloccata. La proiezione lascia intatta la fonte. Retry e ritorno alla revisione precedente riproducibili |

### Contratto di esecuzione e CI

Per Research Verify si propone una CLI in sola lettura salvo report esplicitamente richiesto. I check scientifici possono essere eseguiti solo se il profilo e il task li autorizzano. Per ogni `command_id` indicare argv consentiti, directory, prerequisiti, timeout e condizioni di applicabilità. La CI conserva un manifest compatto su un supporto durevole autorizzato e rinvia ai log con scadenza/retention dichiarata. `exit 0` per la verifica complessiva richiede la copertura di tutti i check obbligatori applicabili e almeno un controllo eseguito. `FAIL`, impossibilità di decidere e input non valido hanno esiti non-zero distinguibili. Per una suite interamente inapplicabile o saltata riportare il motivo e lasciare la decisione al gate. Lo stato di review resta separato.

Le PR pertinenti eseguono i check rapidi e la regressione delle interfacce coinvolte. Una modifica alle dipendenze condivise allarga la selezione. Suite completa su eventi approvati, simulazioni costose solo con dispatch, budget, timeout e autorizzazione. Verificare minuti runner e storage disponibili senza acquistare risorse. Se mancano, eseguire i controlli locali equivalenti o registrare HOLD. Mai delegare un check deterministico a un modello a pagamento. I job su codice non fidato hanno accesso minimo, senza segreti di distribuzione. Il pilota usa i meccanismi di protezione e le PR esistenti. [CI corrente](../../.github/workflows/validate.yml) · [Distribuzione centrale](../../.github/workflows/distribute-skills.yml)

## Benchmark v1.1.0 contro v2

**Domanda.** A parità di compito e qualità, cambia il costo osservabile di ottenere un deliverable accettabile o di riprendere una decisione? Il confronto storico skill assente/presente rimane ripetibile separatamente. Per il nuovo confronto il braccio A contiene v1.1.0 al tag verificato e il braccio B la revisione candidata fissata. Entrambi vedono solo le copie host previste, stessi input e artefatti iniziali, skill MIT, policy, permessi, strumenti, configurazione, modello/livello e budget. I contatori confrontabili sono quelli della stessa superficie e dello stesso perimetro di misura. [Protocollo v1](../benchmark.md) · [Casi esistenti](../../tests/activation-cases.json) · [Checkpoint LUX sintetico](../../tests/fixtures/lux-p/checkpoint.md)

Prima delle prove, il responsabile approva casi, oracle, cluster per task/superficie, seed di randomizzazione, budget di sessioni/runner, soglia qualità, dimensione del campione confermativo e stop rule. Usare dapprima task ordinari autorizzati e un piccolo pilota. Il protocollo v1 prevede almeno tre ripetizioni appaiate per host/caso del pilota prescelto. Se il budget non le consente, registrare solo fattibilità o rinviare. Non estendere il campione dopo aver visto il risultato per ottenere un verdetto favorevole.

- **Casi.** Quattro casi scientifici e controllo negativo di sola formattazione della v1. Riportare separatamente i tre casi di gestione contesto. Aggiungere ripresa dopo compattazione, handoff cross-host a SHA fissato, cache valida/invalida e bypass, check che fallisce/è bloccato, task ordinario e idea fuori roadmap. Un blocco atteso è risposta corretta se coincide con l’oracolo.
- **Appaiamento.** Sessioni fresche e workspace ripristinato per ciascun braccio. Alternare A/B e randomizzare l’ordine nei blocchi. Registrare SHA, checksum delle fixture, superficie/build, modello/livello accertabili e scostamenti. Per il cross-host fissare anche direzione e ambiente ricevente. Una coppia non confrontabile si conserva con il motivo. Una configurazione ignota senza prova di equivalenza consente solo una descrizione.
- **Qualità primaria.** Due revisori, indipendenti dall’autore e per quanto possibile ciechi al braccio, applicano le cinque voci v1 da 0 a 2 (obiettivo/gate, correttezza e classe, riproducibilità, incertezza, continuità). Usare `must_observe` per caso, risolvere divergenze in base alla rubrica, registrare entrambi i giudizi. Controllo negativo e activation hanno esito separato. Evidenza inventata, errore sostanziale, validazione fisica indebita, salto di una replica obbligatoria o GO senza approvazione sono failure bloccanti.
- **Regola di non inferiorità proposta, da firmare prima della prova.** Margine zero sul punteggio accoppiato v2 meno v1, nessuna failure bloccante in v2 e tutti i criteri scientifici obbligatori soddisfatti nei casi applicabili. Per il confermativo riportare per superficie la media delle differenze con limite inferiore unilaterale al 95%, ricampionando coppie entro caso, o interi task se si riusano sessioni dello stesso task. Fissare prima pesi, unità indipendenti, numerosità, seed e metodo. Il limite deve essere almeno zero. Con pochi blocchi, missingness differenziale o intervallo non stimabile, riportare conteggi e differenze individuali, **HOLD sulla non inferiorità**. I casi bloccati, rifiutati e falliti restano nel denominatore di completamento, con analisi di sensibilità per le coppie prive di punteggio.
- **Misure secondarie.** Una riga per run con il CSV v1 più ID task, superficie, classe T, fingerprint di configurazione, versione del protocollo, fonte e disponibilità. Registrare token input/output/cached/reasoning solo da contatori documentati, quota con finestra e timestamp, occupazione del contesto distinta, wall time, tool call incluse fallite, letture ripetute, durata dei calcoli duplicati osservati, tempo da apertura a prima azione riproducibile, gate/deliverable accettati alla data di osservazione. Il costo di attivazione, il tempo di preparazione, revisione/manutenzione, i minuti Actions e lo storage si riportano separatamente. Nessuna conversione da byte a token, credenziale condivisa o API non documentata.
- **Interpretazione.** Una ripetizione evitabile richiede stesso scopo e input equivalenti con esito già utilizzabile. Repliche, convergenza, falsificazione, check freschi prescritti e retry diagnostici hanno conteggio proprio. Riportare per metrica `n osservato / n eleggibile`, `NA` e motivi, differenze appaiate e intervalli quando supportati. Per risorsa per deliverable usare la somma delle risorse osservate e il numero di deliverable accettati nel medesimo perimetro, esplicitando anche il costo dei fallimenti. Denominatore zero → `NA`. Un risparmio è dichiarabile solo con qualità accettata ed effettive misure comparabili. Una spesa maggiore per qualità superiore si riporta con entrambi gli esiti.

Finché mancano esecuzioni appaiate e review indipendente, risparmio, non inferiorità e costo di manutenzione rimangono non misurati. La disponibilità degli strumenti di sistema o una CI verde non anticipa questi risultati.
