# 🎙️ RVC Portable — NL Tools Suite

**Il PC che converte la voce per il tuo telefono, tramite Dropbox.**
Registri e monti nella mini-DAW Android → il WAV finisce in una cartella Dropbox → RVC Portable
(Windows/macOS/Linux) lo converte in automatico e rimette il risultato in Dropbox, pronto da
importare sul telefono. Oppure usi tutto in locale: monitori una cartella a scelta, il PC converte
e archivia i risultati dove vuoi.

Repository: <https://github.com/Nicotina4ever/rvc-portable> · Android: <https://github.com/Nicotina4ever/rvc-droid> · [Istruzioni pratiche](ISTRUZIONI.md)

Si installa **da solo in una cartella a tua scelta**: sorgenti e pacchetti restano leggeri
(~2 MB). `runtime\prepare_runtime.bat` (o `setup.bat`) prepara il **runtime Python 3.12 minimo**:
scarica Python portatile (~40 MB) e installa solo i requirements adatti all'hardware (CPU o
NVIDIA CUDA). Il runtime completo occupa ~6 GB dopo l'installazione; pesi training e modelli
TTS/QA non sono inclusi e si scaricano su richiesta.

<p align="center">
  <img src="docs/img/dashboard.png" alt="Dashboard di RVC Portable" width="860">
</p>

<p align="center">
  <img src="docs/img/config.png" alt="Configurazione" width="420">
  <img src="docs/img/monitor.png" alt="Monitoraggio" width="420">
</p>

| | |
|---|---|
| **Versione** | 3.5.0 |
| **Motore** | RVC 3.12 (Transformers, senza fairseq) + TTS Qwen3/Chatterbox/Audio8/LFM |
| **Runtime Windows** | Python 3.12 portatile + requirements (CPU / CUDA 11.8 / CUDA 12.8), preparato da `prepare_runtime.bat` / `setup.bat` in `runtime/` |
| **Runtime macOS/Linux** | unico Python 3.12 + venv gestito da `tools/bootstrap.py` |
| **Repository** | solo sorgenti (~2 MB): runtime, pesi e modelli non sono versionati |
| **UI** | SPA statica (HTML/CSS/JS, zero build) + FastAPI locale |
| **Lingue** | Italiano / English (cambio istantaneo) |
| **Android** | RVC-Droid 4.0 (Kotlin/Compose, rotazione libera, layout a due colonne) |

<p align="center">
  <a href="docs/img/models.png"><img src="docs/img/models.png" alt="Modelli" width="270"></a>
  <a href="docs/img/cloud.png"><img src="docs/img/cloud.png" alt="Cloud" width="270"></a>
  <a href="docs/img/advanced.png"><img src="docs/img/advanced.png" alt="Avanzate" width="270"></a>
</p>

---

## 🔄 Il flusso principale: telefono → Dropbox → PC → Dropbox → telefono

```mermaid
flowchart LR
  A["📱 Mini-DAW Android<br/>registra e monta"] -->|"upload WAV + config.json"| B["☁️ Dropbox/TestRVC/AudioIn"]
  B -->|"client Dropbox desktop<br/>(cartella locale)"| C["💻 RVC Portable<br/>monitor + motore RVC"]
  C -->|"stesso nome file"| D["☁️ Dropbox/TestRVC/AudioOut"]
  D -->|"download automatico"| A
  C <-->|"modelli.txt + config.json"| D
```

1. Sul **telefono**: registri, tagli, monti e premi *CONVERTI CON RVC* (l'app Android invia il WAV).
2. Sul **PC**: apri l'app → **Cloud → Attiva preset Android/Dropbox** una volta sola. Il PC
   monitora `AudioIn`, applica il config scelto dal telefono e scrive `AudioOut/<stesso nome>.wav`.
3. Sul **telefono**: il risultato compare da solo nel mixer.

Nessun token Dropbox sul PC e nessuna GPU sul telefono: basta il **client Dropbox desktop**.
Guida completa: **[docs/ANDROID-BRIDGE.md](docs/ANDROID-BRIDGE.md)**.

---

## ✨ Cosa fa

- **Ponte Android/Dropbox**: preset con auto-rilevamento Dropbox, cartelle condivise
  `AudioIn`/`AudioOut`, `modelli.txt` generato dai modelli del PC, config ibrida letta sia dal PC
  sia dall'app Android, hot-reload e output con lo stesso nome del file ricevuto. Il PC pubblica
  `status.json` solo quando lo stato cambia e con un heartbeat ogni 5 minuti (configurabile), così
  dall'app puoi vedere se è online e **cambiare i parametri
  RVC da remoto** (pitch, metodo, index rate, protezione, modello) senza aprire porte o VPN.
- **Monitoraggio di una cartella a scelta** (Dropbox, NAS, OneDrive, locale): ogni nuovo file audio
  (`.wav .mp3 .ogg .m4a .flac .aac .opus .wma`) viene accodato e convertito automaticamente, con
  deduplica e attesa di scrittura completa. Il monitor **non parte da solo**: si avvia dal tab
  Monitor o dal preset Android (con conferma), e si spegne da solo dopo N minuti di inattività.
- **Coda di conversione** con un solo worker GPU: progresso, annullamento, retry su crash,
  modello caldo in cache (niente re-import di torch per ogni file).
- **Modelli e indici**: scansione di `Modelli/` e di **cartelle extra** (es. una cartella Dropbox),
  abbinamento `.pth` + `.index`, compatibilità automatica `trained_*` → `added_*` e
  **indice assegnabile a mano** per modello dalla vista Modelli (elenco di tutti gli indici).
- **Configurazione completa**: cartelle, modello, pitch, metodo F0 (`rmvpe`, `harvest`, `crepe`, `pm`),
  protezione consonanti, index rate, **formant shift** (−12…+12), parametri esperti, device
  (auto/CPU/CUDA 11.8/CUDA 12.8; MPS non supportato dal motore).
- **Addestramento**: crea un modello `.pth` + `.index` da una cartella/ZIP di audio, con preset,
  avanzamento per stadio, annulla/riprendi e test del modello. Guida: [docs/TRAINING.md](docs/TRAINING.md).
- **Voce (TTS)**: testo completo sempre visibile e modificabile, diviso in chunk automatici;
  quattro motori (Qwen3-TTS 1.7B, Chatterbox Multilingual, Audio8 Realistic-Air 0.6B,
  LFM3-Audio 2B TTS) con clonazione, tag/emozioni, voci pronte e profili hardware A/B; QA LFM,
  kit di 3 sample, rolling tail, conversione RVC ed esportazione. Guida: [docs/MOTORI-TTS.md](docs/MOTORI-TTS.md).
- **Modelli su richiesta**: i modelli TTS/QA, il runtime llama e i pesi training si scaricano
  e si rimuovono dalla vista **Spazio e manutenzione** (o dai pulsanti nella vista Voce e
  Addestramento), con verifica SHA-256. Il catalogo è in `app/components/catalog.json`.
- **Integrazione REAPER**: azione Lua che converte gli item selezionati e li importa in una traccia
  figlia, con auto-test dei parametri su 10 s. Guida: [Reaper/README.md](Reaper/README.md).
- **Cura del dataset**: `tools/curate_dataset.py` analizza qualità, musica, clipping e duplicati,
  produce report e cartelle `clean/`/`validation/`. Guida: [docs/DATASET.md](docs/DATASET.md).
- **Cloud**: sincronizzazione del `config.json` tramite **cartella locale/Dropbox/NAS** (consigliata,
  hot-reload) oppure **Dropbox OAuth2 PKCE** per chi non usa il client desktop.
- **Diagnostica guidata**: hardware, CUDA, motore, pesi base, percorsi, spazio disco, permessi,
  ponte Android, con suggerimenti di correzione.
- **Sicurezza locale**: token di sessione, solo loopback, controllo Host/Origin, CSP senza inline,
  nessun CORS.
- **Nessun errore silenzioso**: log su file, dialog nativo in caso di crash, variante `scripts\windows\run-console.bat`.

---

## 🚀 Installazione

Scegli una cartella scrivibile (l'app è portatile: nessun amministratore, `data/` creata lì).
Guida completa per sistema: **[docs/INSTALL.md](docs/INSTALL.md)**.

Dopo il primo avvio: **Cloud → Rileva Dropbox → Attiva preset** per il flusso Android, oppure
**Configurazione** per scegliere a mano cartella input/output e modello.

### Windows 10/11 (x64)

```bat
git clone https://github.com/Nicotina4ever/rvc-portable.git "D:\App\RVC-Portable"
cd /d "D:\App\RVC-Portable"
run.bat      :: avvio GUI; al primo avvio chiama setup.bat da solo
setup.bat    :: prepara/verifica il runtime (opzioni sotto)
```

In radice restano solo `run.bat` e `setup.bat` per Windows. Dopo il primo setup trovi
anche `runtime\prepare_runtime.bat` con il menu interattivo; gli script Linux, macOS e
quelli di debug/pubblicazione sono in [`scripts/`](scripts/README.md).

Il profilo viene rilevato automaticamente: RTX 40 e precedenti → CUDA 11.8, RTX 50/Hopper →
CUDA 12.8, AMD/Intel/NPU → CPU. Puoi forzare `--profile cpu`, `--profile cuda118` o
`--profile cuda128`. Pesi base training e modelli TTS/QA non sono scaricati di default:
usa `--with-training` (~400 MB) e `--with-models` (~7 GB) solo se servono.

Senza git: scarica lo ZIP del repository da GitHub e scompattalo nella cartella scelta.
Per l'installazione offline/preconfezionata (opzionale): `set "RVC_RUNTIME_ZIP=D:\Download\runtime.zip"` e poi `setup.bat`.
Dettagli e troubleshooting: [docs/INSTALL-WINDOWS.md](docs/INSTALL-WINDOWS.md).

### macOS 12+ (Apple Silicon)

**Pacchetto pronto**: scarica `RVC-Portable-macOS-arm64.zip` dalle Release o dagli artefatti
della workflow **macOS Bundle**, scompattalo e apri `RVC Portable.app` (primo avvio: clic
destro → Apri). Python 3.12, librerie e asset RVC 3.12 sono già dentro: niente Homebrew,
Xcode, pkg-config o ffmpeg.
Guida: [docs/INSTALL-MACOS.md](docs/INSTALL-MACOS.md).

Dal sorgente:

```bash
git clone https://github.com/Nicotina4ever/rvc-portable.git ~/Applications/RVC-Portable
cd ~/Applications/RVC-Portable
chmod +x scripts/linux/*.sh scripts/macos/*.command
./scripts/linux/setup.sh          # crea runtime/ (venv Python 3.12), runtime unificato
./scripts/macos/run.command       # oppure doppio click nel Finder
```

Prerequisiti: solo Python **3.12**; nessuna compilazione (tutte wheel).
Opzioni: `--profile cpu` / `--profile mps` (default macOS), `--no-training`.
Guida: [docs/INSTALL-MACOS.md](docs/INSTALL-MACOS.md).

### Linux (x86_64)

```bash
git clone https://github.com/Nicotina4ever/rvc-portable.git ~/opt/rvc-portable
cd ~/opt/rvc-portable
chmod +x scripts/linux/*.sh
./scripts/linux/setup.sh --profile cuda118    # oppure --profile cpu / auto; aggiungi --no-training
./scripts/linux/run.sh
```

Prerequisiti: Python 3.12 esatto; per CUDA i driver NVIDIA.
Guida: [docs/INSTALL-LINUX.md](docs/INSTALL-LINUX.md).

**Profili runtime**: `--profile cpu` installa torch CPU; `--profile cuda118` torch CUDA 11.8
(default su Windows); `auto` su Windows sceglie CUDA 12.8 per Blackwell/Hopper (RTX 50+) e CUDA 11.8 per le altre NVIDIA, oppure CPU. `cuda128` è forzabile;
`auto` usa PyPI su Linux (CUDA 12) e macOS (profilo `mps` = build PyTorch Metal/CPU);
il device RVC resta CPU/CUDA, MPS non è supportato dal motore 3.12. `--no-training` salta
`requirements/training.txt` (matplotlib) e i pesi base training; scikit-learn resta perché
richiesto da librosa.

### Aggiornare

```bash
cd /percorso/rvc-portable
git pull
```

I dati in `data/` e i modelli in `Modelli/` non vengono toccati. Se cambiano i requisiti,
rilancia `setup.bat` / `./scripts/linux/setup.sh`.

---

## 🗂 Struttura

```text
rvc-portable/
├─ run.bat                          # launcher Windows (GUI, nessuna console)
├─ setup.bat                        # installer/verifica Windows (chiamato anche da run.bat)
├─ scripts/
│  ├─ README.md                     # guida a tutti gli script
│  ├─ linux/                        # setup.sh, run.sh, setup-tts.sh (Linux / terminale macOS)
│  ├─ macos/                        # setup.command, run.command (doppio click Finder)
│  └─ windows/                      # run-console.bat, PUBBLICA*.bat (debug/manutenzione)
├─ install.conf                     # runtime preconfezionato opzionale (vuoto = bootstrap locale)
├─ launch.py                        # entry point Python
├─ app/                             # backend: API, motore, ponte Android, configurazione
├─ web/                             # interfaccia SPA (zero build)
├─ locales/                         # traduzioni IT/EN condivise
├─ tools/                           # bootstrap, build runtime asset, release, check repo
├─ requirements/                    # pin divisi tra base, motore e acceleratori
├─ tests/                           # unit, integrazione, end-to-end
├─ docs/                            # installazione, Android/Dropbox, architettura, pubblicazione
├─ data/                            # (creata al primo avvio) config, log, cache, stato
├─ runtime/                         # Python portatile + requirements; contiene prepare_runtime.bat
├─ Modelli/                         # i tuoi modelli .pth/.index (mai modificati)
├─ android/                         # (locale) repo separato RVC-Droid; su GitHub: rvc-droid
└─ dist/                            # (locale) archivi/release, non versionata
```

Nel repository git **non** finiscono `runtime/`, `android/`, `Modelli/`, `data/`, `dist/`,
`da_eliminare/` e `.dev/`: vedi `.gitignore` e `tools/check_repo.py`.

Il lato Android è un repository Git separato (`rvc-droid`) ma in locale vive in `android/`
accanto al progetto PC: si aggiorna e pubblica con `scripts\windows\PUBBLICA-TUTTO.bat`
(APK e release su [rvc-droid](https://github.com/Nicotina4ever/rvc-droid)).

### Documentazione

| Guida | Contenuto |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | installazione per Windows/macOS/Linux, cartella a scelta, aggiornamenti |
| [scripts/README.md](scripts/README.md) | tutti gli script divisi per sistema e quando usarli |
| [docs/ANDROID-BRIDGE.md](docs/ANDROID-BRIDGE.md) | flusso telefono ↔ Dropbox ↔ PC, `modelli.txt`, config, problemi |
| [docs/CLOUD-SYNC.md](docs/CLOUD-SYNC.md) | sincronizzazione config via cartella locale o Dropbox API |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | backend, motore, coda job, sicurezza |
| [docs/API-CONTRACT.md](docs/API-CONTRACT.md) | endpoint, schema impostazioni, eventi SSE |
| [docs/STATUS.md](docs/STATUS.md) | stato attuale, cosa è testato, cosa resta da provare |
| [docs/TRAINING.md](docs/TRAINING.md) | addestramento modelli `.pth` + `.index` da dataset |
| [docs/DATASET.md](docs/DATASET.md) | pulizia e cura del dataset per un modello professionale |
| [docs/TRAY.md](docs/TRAY.md) | icona system tray, menu e chiusura in background |
| [docs/COMPONENTS.md](docs/COMPONENTS.md) | pesi di training inclusi, download verificati e rimozione |
| [docs/UI-STYLE.md](docs/UI-STYLE.md) · [docs/COPY-STYLE.md](docs/COPY-STYLE.md) | palette del logo, regole UI e copy |
| [Reaper/README.md](Reaper/README.md) | integrazione REAPER: azione, auto-test, formati |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | diagnosi e rimedi |
| [docs/PUBLISHING.md](docs/PUBLISHING.md) | pubblicare su GitHub (archivi sorgente leggeri; runtime opzionale) |
| [CONTRIBUTING.md](CONTRIBUTING.md) | sviluppo, test, regole del progetto |

---

## 📦 Release e pubblicazione

- Gli archivi sorgente Windows/Linux/macOS sono leggeri (~2 MB): non contengono runtime,
  pesi training né modelli. `prepare_runtime.bat` installa sul PC solo Python 3.12 portatile
  + requirements (profilo CPU/CUDA rilevato o scelto).
- Un runtime preconfezionato è un'opzione per uso offline, non inclusa nelle release:
  `runtime\python.exe -B tools\build_runtime_asset.py --repo Nicotina4ever/rvc-portable --update-install-conf`.
- Guida completa per il maintainer: **[docs/PUBLISHING.md](docs/PUBLISHING.md)**.
- Archivi sorgente per OS: `python tools/make_release.py --target windows --target macos --target linux`.

---

## 🧠 Come funziona

```mermaid
flowchart LR
    L["run.bat (Windows)<br/>scripts/linux/run.sh"] --> P["launch.py<br/>single instance + log + crash dialog"]
    P --> S["FastAPI 127.0.0.1<br/>token, Host/Origin, CSP"]
    P --> W["Finestra app Edge/Chrome"]
    S --> Q["JobQueue (1 worker GPU)"]
    Q --> E["Worker RVC persistente<br/>modello caldo, JSONL"]
    S --> M["Watcher cartelle (watchdog)"]
    S --> C["Config store atomico<br/>data/config.json"]
    S --> AB["Ponte Android/Dropbox<br/>AudioIn/AudioOut + modelli.txt"]
    S --> D["Dropbox OAuth PKCE (opzionale)<br/>requests, token 0600"]
    S -- "SSE /api/events" --> W
    W -- "HTTP + Bearer token" --> S
```

- **Frontend e backend separati**: l'API è testabile e riutilizzabile (anche headless), la UI è
  statica e si aggiorna senza build.
- Nessuna dipendenza da Node/Electron a runtime: usa il browser già installato.
- Il backend **non importa torch**: il motore gira in un processo separato, riavviabile e cancellabile.

Dettagli: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Confronto architetture: [docs/COMPARISON.md](docs/COMPARISON.md).

---

## ⚙️ Configurazione e dati

Al primo avvio viene creata la cartella `data/` accanto all'app (se non scrivibile, nella cartella
utente del sistema). Il vecchio `config.json` piatto viene migrato automaticamente allo schema v3.

```text
data/
├─ config.json        # impostazioni (scrittura atomica + backup .bak)
├─ logs/              # app.log, engine.log, stdout.log
├─ state/             # sessione, dropbox token, job recenti, dedupe watcher
└─ cache/             # waveform, alias indici
```

Opzioni utili:

```bash
python -m app --help
python -m app --doctor          # diagnostica completa
python -m app --headless        # solo server (stampa l'URL con token)
python -m app --data-dir D:\RVC --config D:\RVC\config.json
```

---

## ☁️ Dropbox

1. Crea una **Scoped App** gratuita su [dropbox.com/developers/apps](https://www.dropbox.com/developers/apps)
   con permessi `files.content.read` e `files.content.write` (nessun redirect URI).
2. Copia la **App Key** nella tab **Cloud** e premi **Salva Key**.
3. Premi **Connetti**: si apre il browser, autorizza e incolla il codice nella UI.
4. Usa **Carica** / **Scarica** per sincronizzare il `config.json`.

In alternativa scegli un percorso locale/Dropbox/NAS e abilita l'hot-reload.
Guida completa: [docs/CLOUD-SYNC.md](docs/CLOUD-SYNC.md).

> L'errore storico *Invalid client_id* significava che la App Key predefinita non era registrata:
> ora la chiave è configurabile e gli errori sono tradotti in azioni concrete.

---

## 🩺 Diagnostica e log

```bash
python -m app --doctor            # umano
python -m app --doctor-json       # macchina
```

I log sono in `data/logs/app.log` (rotazione 2 MB × 5). Se l'app non parte, `data/logs/stdout.log`
contiene l'output del launcher, `data/logs/fatal.log` gli errori fatali.

Problemi comuni: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

---

## 🛠 Sviluppo

```bash
python tools/bootstrap.py --dev          # pytest + ruff in .dev/site-packages
python tools/dev.py test                 # test unitari + integrazione
python tools/dev.py lint                 # ruff
python tools/dev.py check-web            # sintassi JS (node)
python tools/dev.py check-repo           # igiene repository per GitHub
python tools/dev.py i18n                 # coerenza cataloghi IT/EN
```

### Verifica completa TTS/RVC (28/12/2026)

Sul runtime unificato Python 3.12, profilo A, sono stati superati:

- test GUI completo: poesia italiana di 14 versi → 7 chunk; Qwen3-TTS Base con riferimento
  `Modelli/Dataset_Spot_Locali/01 - 104 .mp3` trascritto da LFM; QA LFM su tutti i chunk;
  2 varianti LFM su feedback mirato, doppia take e scelta del take; RVC 3.12
  `Nicola_Spot_Locali.pth` + indice su tutti i 7 chunk; esportazione WAV 35,5 s, 48 kHz;
- test API end-to-end in italiano di Qwen3-TTS CustomVoice, Chatterbox (tag `[laugh]`),
  Audio8 Realistic-Air e LFM3 TTS;
- suite completa: `RVC_E2E=1 python -m pytest tests -q` → **297 passed, 0 skipped**
  (inclusi E2E reale RVC e i 6 test del worker in precedenza saltati).
- training **Test Nicola**: 10 file del dataset (8,97 min), 10 epoche, batch 8, validazione
  automatica di 3 checkpoint, modello `Modelli/Test-Nicola.pth` + indice; test di conversione
  del modello riuscito. Dettagli e limiti in [docs/TRAINING.md](docs/TRAINING.md).
- probe/diagnostica aggiornati: rimosso `fairseq` (non più usato da RVC 3.12) e rimosso MPS
  dalle scelte dispositivo (il motore usa CUDA o CPU).

I modelli opzionali sono scaricabili e rimovibili dalla vista **Spazio e manutenzione**:
dopo queste verifiche i pesi TTS possono essere rimossi dalla copia locale per liberare
spazio e riscaricati al bisogno.

La CI GitHub Actions esegue lint e test su Windows/macOS/Linux con Python 3.12, validazione
i18n e controllo igiene del repository (`tools/check_repo.py`). Il runtime Windows non è
ricostruito in CI: si pubblica come asset della release (vedi [docs/PUBLISHING.md](docs/PUBLISHING.md)).

Per contribuire: [CONTRIBUTING.md](CONTRIBUTING.md).

### Compatibilità motore (importante)

- **RVC 3.12 richiede torch ≥ 2.6**: il runtime unificato usa torch 2.7.1 e transformers 4.57.3
  (niente fairseq; HuBERT e RMVPE stanno in `models/rvc312-base`).
- **DirectML non è supportato**: la UI non lo espone e `dml:0` viene rifiutato.
- Il motore RVC 3.12 supporta i metodi F0 `rmvpe`, `pm` e `fcpe`; `harvest`/`crepe` (impostabili
  anche dal ponte Android) ricadono su `rmvpe`. Il vecchio worker 3.9/fairseq resta solo con
  `RVC_ENGINE=legacy`.

---

## 🧹 Riordino e quarantena (solo in locale)

I file superflui/vecchie distribuzioni non vengono cancellati: sono spostati in `da_eliminare/`
con inventario e log in [docs/CLEANUP-LOG.md](docs/CLEANUP-LOG.md). Questa cartella è **locale**
e non è versionata: chi clona il repository non la trova. Sul repository di sviluppo:

```bash
python tools/quarantine.py            # dry-run
python tools/quarantine.py --apply
python tools/quarantine.py --restore
```

`Modelli/` e `Progetto/Articolo Blog/` non vengono mai toccati. Il runtime può essere sfoltito
con `python tools/trim_runtime.py` (sposta, non cancella; `--restore` ripristina).

---

## 🇬🇧 English quickstart

Portable RVC voice conversion, multi-OS, with a local FastAPI backend and a zero-build web UI.
The repo is source-only; `setup.bat` builds one unified Python 3.12 runtime (RVC 3.12, TTS,
training) inside the folder, so the project installs itself into any folder you choose.

1. **Windows**: `git clone` (or download the ZIP) into a writable folder, run `setup.bat`
   (creates the runtime locally; a prebuilt runtime asset is optional), then `run.bat`.
2. **macOS/Linux**: `chmod +x scripts/linux/*.sh scripts/macos/*.command && ./scripts/linux/setup.sh && ./scripts/linux/run.sh` (Python 3.12 required).
3. **Phone ↔ PC (the main flow)**: Cloud tab → *Detect Dropbox* → *Apply preset*. The PC monitors
   `Dropbox/TestRVC/AudioIn`, converts every file and writes `AudioOut/<same name>.wav` for the
   Android mini-DAW app; no Dropbox token needed on the PC (desktop client only). Then pick your
   `.pth`/`.index` and start the monitor (it can auto-start at launch).

Diagnostics: `python -m app --doctor`. Cloud sync: desktop Dropbox folder (recommended) or Dropbox
OAuth PKCE with your own App Key ([docs/CLOUD-SYNC.md](docs/CLOUD-SYNC.md)). Android workflow:
[docs/ANDROID-BRIDGE.md](docs/ANDROID-BRIDGE.md). Logs in `data/logs/`. Full guide:
[docs/INSTALL.md](docs/INSTALL.md); maintainer guide: [docs/PUBLISHING.md](docs/PUBLISHING.md).

---

## 📄 Crediti

- **Autore / progetto**: Nicola Lanci — [www.nicolalanci.com](https://www.nicolalanci.com)
- **Contatti**: [info@nicolalanci.com](mailto:info@nicolalanci.com) · [GitHub](https://github.com/Nicotina4ever)
- **Motore**: [RVC Project](https://github.com/RVC-Project) (MIT), [Transformers](https://github.com/huggingface/transformers) (Apache-2.0),
  [PyTorch](https://pytorch.org) (BSD),
  [Faiss](https://github.com/facebookresearch/faiss) (MIT), [PyAV](https://github.com/PyAV-Org/PyAV) (BSD).
- **UI**: HTML/CSS/JS scritti a mano, nessuna risorsa esterna, icone SVG originali.

Licenza del progetto: **MIT** — vedi [LICENSE](LICENSE). I componenti di terze parti
(RVC, fairseq per il solo fallback legacy, PyTorch, Faiss, PyAV) mantengono le proprie licenze.
