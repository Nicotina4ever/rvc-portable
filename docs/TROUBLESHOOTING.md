# Risoluzione problemi

Prima di tutto: **`python -m app --doctor`** (o `runtime\python.exe -m app --doctor` su Windows).
Ogni check ha un `id`, un messaggio e un suggerimento (`fix`). I log sono in `data/logs/`.

## Installazione da GitHub
| Sintomo | Causa | Rimedio |
|---|---|---|
| `setup.bat` si chiude subito | messaggio non letto o rete assente | eseguilo da Esplora file (doppio click) e leggi il testo; verifica la connessione |
| Download interrotto / lento | rete instabile o proxy | riprova; oppure scarica l'asset dalla pagina **Releases** e usa `set "RVC_RUNTIME_ZIP=percorso.zip"` |
| "hash SHA-256 non corrispondente" | archivio corrotto o `install.conf` di un'altra versione | riscarica l'asset dalla Release; il maintainer aggiorna l'hash con `tools/build_runtime_asset.py --update-install-conf` |
| "estrazione incompleta: manca runtime\python.exe" | spazio disco insufficiente o archivio parziale | libera ~9 GB, riscarica e riprova |
| `run.bat` dice "Runtime non installato" | `setup.bat` non eseguito | esegui `setup.bat` una volta nella cartella del progetto |
| `scripts/linux/setup.sh` non trova Python 3.12 | interpreti mancanti | macOS: python.org/Homebrew; Linux: `sudo apt install python3.12 python3.12-venv` |
| wheel mancante durante `scripts/linux/setup.sh` | Python diverso da 3.12 o sistema non supportato | usa Python 3.12 esatto; su macOS il runtime unificato richiede arm64 (Apple Silicon) |
| GitHub non accetta il push | file troppo grande versionato | `python tools/check_repo.py`: rimuovi il file e aggiungi la regola al `.gitignore` |
| Release: upload asset fallito (2 GiB) | limite GitHub per singolo asset | lo zip del runtime viene diviso in parti `.001`, `.002`... da `build_runtime_asset.py` |

## Ponte Android / Dropbox

| Sintomo | Causa | Rimedio |
|---|---|---|
| Il telefono resta in attesa e non arriva nulla in `AudioOut` | Dropbox desktop non sincronizza o monitor spento | verifica che `J:\...\Dropbox\TestRVC\AudioIn` locale riceva il file; Dashboard → Avvia monitoraggio; riattiva il preset (imposta l'avvio automatico) |
| Il file compare in `AudioIn` ma non viene convertito | estensione non supportata o file ancora in scrittura | usa `.wav/.mp3/.ogg/.m4a/.flac/.aac/.opus/.wma`; il watcher attende ~1,5 s di stabilità |
| `config.json` del telefono ignorato | hot-reload spento o percorso sbagliato | Cloud → "Percorso locale o NAS" = `…\TestRVC\config.json`, hot reload attivo; premi **Applica config** |
| `modelli.txt` vecchio/senza modelli | modelli aggiunti dopo il preset | Cloud → **Sincronizza modelli**; oppure riavvia il preset |
| Il telefono mostra un modello ma il PC non lo trova | `modelli.txt` generato su un altro PC | rigenera `modelli.txt` da questo PC (i percorsi sono locali) |
| Output in `AudioOut` con nome diverso | preset non attivo (`same_name_output`) | Cloud → **Attiva preset** di nuovo; verifica `android.enabled` nel doctor |
| Errori su nomi file | caratteri non validi (`? : *`) | rinomina il file/clip con lettere, numeri, `-`, `_` |

Dettagli completi: [ANDROID-BRIDGE.md](ANDROID-BRIDGE.md).

## Avvio

| Sintomo | Diagnosi | Rimedio |
|---|---|---|
| Nessuna finestra, nessun errore | log non visibile (pythonw) | `scripts\windows\run-console.bat` / `./scripts/linux/run.sh --console`; leggi `data/logs/stdout.log` e `fatal.log` |
| "Un'istanza è già attiva" (non si apre nulla) | processo zombie o istanza precedente | chiudi il processo `pythonw`/`python` residuo; cancella `data/state/instance.json` |
| Porta occupata | conflitto rete | l'app sceglie una porta libera; se usi `--port`, scegline un'altra |
| Antivirus blocca l'exe | non firmato | aggiungi la cartella alle esclusioni |
| SmartScreen su `run.bat` | file scaricato | *Ulteriori informazioni → Esegui comunque* |
| Crash immediato | dipendenza mancante | `data/logs/fatal.log` + `tools/bootstrap.py --check` |

## Motore

| Check | Sintomo | Causa | Rimedio |
|---|---|---|---|
| `engine` | "Motore non disponibile" | runtime unificato assente o incompleto | esegui `setup.bat` (Windows) o `./scripts/linux/setup.sh` (macOS/Linux); con archivio locale `set "RVC_RUNTIME_ZIP=..."` |
| `python_version` | versione Python non 3.12 | interprete sbagliato | usa il runtime creato da `setup.bat` (Windows) o `scripts/linux/setup.sh` (Linux/macOS) (Python 3.12) |
| `torch` | `torch 2.7.1` | runtime aggiornato per errore | reinstalla con `tools/bootstrap.py --install` |
| `base_models` | pesi mancanti/troncati | download interrotto o cartella spostata | ripristina `models/rvc312-base/{hubert_base,rmvpe}` (rilancia `setup.bat` o il bootstrap) |
| Addestramento non parte | manca `matplotlib` o i pesi training | hai installato con `--no-training`: rilancia `tools/bootstrap.py --install` e scarica il componente `training-pretrained-v2-48k` |
| `cuda` | `False` | driver assenti/vecchi | aggiorna i driver NVIDIA; l'app funziona su CPU |
| — | "CUDA out of memory" | VRAM insufficiente | chiudi altri programmi GPU; un solo job alla volta; usa un modello più piccolo |

## Conversione

| Sintomo | Causa | Rimedio |
|---|---|---|
| Output silenzioso | audio di input troppo corto/senza voce, oppure errore motore | controlla `data/logs/engine.log`; usa un file vocale > 1 s |
| Qualità bassa / voce "metallica" | indice non applicato | l'app risolve automaticamente `trained_*` → `added_*`, ma verifica che il file `.index` esista e corrisponda al `.pth` |
| Errore indice | mismatch modello/indice | seleziona l'indice corretto nella tab Modelli |
| Conversione lentissima | device `cpu` | tab Avanzate → device `auto`/`cuda:0` |
| MPS error (macOS) | op non supportate | device `cpu` |
| DirectML non elencato | non supportato dal motore | usa CUDA o CPU |
| Metodo F0 | RVC 3.12 supporta `rmvpe`, `pm` e `fcpe` | `harvest`/`crepe` (es. dal ponte Android) ricadono su `rmvpe` |

## Monitoraggio

| Sintomo | Causa | Rimedio |
|---|---|---|
| Il file non viene rilevato | cartella di rete lenta | usa modalità `polling` (Avanzate) o attendi la stabilizzazione (1,5 s) |
| File riprocessato al riavvio | dedupe azzerata | il dedupe è in `data/state/processed.json`; rimuovi la voce solo se vuoi riprocessare |
| Doppia conversione | file copiato in due passaggi | il watcher attende size+mtime stabili e deduplica |

## Cloud

| Sintomo | Causa | Rimedio |
|---|---|---|
| `Invalid client_id` | App Key non registrata | crea una Scoped App e incolla la App Key ([CLOUD-SYNC.md](CLOUD-SYNC.md)) |
| `invalid_grant` | codice scaduto | riavvia *Connetti* |
| Conflitto upload | remoto modificato | conferma "forza" o scarica prima |
| Hot-reload non scatta | file su unità di rete lenta | polling 3 s; verifica che il percorso sia il file (non la cartella) |

## Frontend

| Sintomo | Causa | Rimedio |
|---|---|---|
| Pagina bianca | asset mancanti | `web/index.html` presente? reinstalla l'app |
| "401 unauthorized" | token assente/scaduto | riapri dal launcher (genera un nuovo token) |
| Finestra app non si apre | Edge/Chrome assenti | usa `--no-app-mode` o il browser predefinito |
| Layout rotto | cache del browser | Ctrl+F5 |

## Raccolta informazioni per una segnalazione

1. `python -m app --doctor-json > diagnostica.json`
2. copia `data/logs/` (app.log, engine.log, fatal.log)
3. versione OS, GPU, driver, versione app (footer).
