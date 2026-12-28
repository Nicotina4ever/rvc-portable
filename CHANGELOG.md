# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) · Versione semantica.

## [Unreleased]

### Avvio e interfaccia

- Riapertura su istanza già attiva: `run.bat` apre la finestra app (Chrome/Edge `--app`),
  non una scheda del browser predefinito; corretto il caso della copia headless in background.
- Asset statici serviti con `Cache-Control: no-cache`: dopo un aggiornamento la finestra non
  resta su JS/CSS vecchi.
- Voce: barra compatta «Motori TTS: X di Y installati» con pulsante **Controlla i motori TTS**
  che apre **Spazio e manutenzione → Modelli e componenti**; rimossi il riquadro profilo
  hardware e la card runtime con una sola riga. I modelli mancanti restano scaricabili.
- Spazio: componenti raggruppati (Motori TTS, QA e runtime, Addestramento), etichette leggibili
  al posto di `tts-model`/`training-assets`, riepilogo installati e scroll diretto alla sezione
  quando si arriva da Voce.
- Design pass anti-slop (core + `antislop-ui`): superfici viola scuro derivate dal logo
  (`#7531fe`, `#e4469b`), un solo accento per azioni/stati, raggi più stretti, card piatte,
  etichette in minuscolo naturale, badge non più pillola, niente glow sui punti di stato né
  animazione all'apertura delle viste, zona di caricamento a nastro.
- Footer: resta solo "Powered by Nicola Lanci" che apre https://www.nicolalanci.com;
  i contatti completi (Web, Email, GitHub) sono in Aiuto → Contatti e Avanzate → Informazioni.
  Il banner GitHub resta, su richiesta dell'autore.

### Aggiunto (profili runtime)

- Profili di installazione espliciti: `--profile cpu` (torch CPU), `--profile cuda118`
  (Windows/Linux NVIDIA; default Windows), `--profile auto` (PyPI su Linux/macOS),
  `--profile mps` (solo macOS, Metal); il bootstrap sostituisce la variante di torch se
  già presente. `setup.bat` accetta `--profile` e `--no-training`.
- `--no-training`: salta `requirements/training.txt` (`matplotlib`) e i pesi training;
  `setup.bat` non scarica `training-pretrained-v2-48k`. Si può completare dopo con
  `tools/bootstrap.py --install` e il download del componente dalla UI.
- `bootstrap.py --check` riporta anche se il training è installato.
- Modelli TTS/QA/runtime e pesi training: download e rimozione singola dal catalogo
  `/api/components` (vista **Spazio e manutenzione**, vista Voce, vista Addestramento);
  corretto il messaggio dei MB liberati dopo una rimozione.
- Catalogo **1.5.1**: `llama-runtime-win-x64` punta all'archivio completo pubblicato
  nella release `runtime-components-v1.0` (niente più parti `.001` mancanti, download 404
  su installazione pulita).

### Pulizia

- `tools/cleanup_project.py`: nuovi artefatti rigenerabili (`data/tmp`, `_smoke312`,
  asset/build macOS, runtime di backup), `--purge` per eliminare senza quarantena,
  `--external` per riportare VHDX WSL e temporanei pytest, `--clean-external` e
  `--compact-wsl <distro>` (`wsl --shutdown` + `wsl --manage ... --compact`).
- Cache Hugging Face/Torch e `TMP`/`TEMP` dei worker RVC, TTS e training confinati nel
  progetto (`models/.hf`, `models/.torch`, `models/.cache`, `data/tmp`), senza scritture in
  `%USERPROFILE%\.cache`.

### Corretto (CI)

- `test_detect_dropbox_roots` ora crea l'`info.json` Dropbox anche nel percorso POSIX
  (`~/.dropbox/info.json`) e aggiorna `HOME`: la CI Linux/macOS non fallisce piu'
  (prima il test simulava solo il percorso Windows `%LOCALAPPDATA%`).
- CI: matrice unica Python 3.12 su Windows/Linux/macOS con `requirements/base.txt` e
  `requirements/dev.txt` (rimosso il job Python 3.9 con pin separati).
- Bundle macOS: Python 3.12.16 (PBS `20261215`) scaricato con URL diretto, senza
  interrogare l'API GitHub (evita i rate limit dei runner); restano gli override
  `RVC_PBS_URL`, `RVC_PBS_TAG`, `RVC_PBS_VERSION`.

### Unificato (runtime)

- **Un solo runtime Python 3.12** (torch 2.7.1, transformers 4.57.3) per Windows, macOS
  arm64 e Linux: motore RVC 3.12 senza fairseq, TTS Qwen3/Chatterbox/Audio8/LFM, training
  (HuBERT Transformers, asset in `models/rvc312-base`) e QA.
- Il motore RVC predefinito e' RVC 3.12 (`app/rvc312`); il vecchio worker 3.9/fairseq resta
  solo come fallback con `RVC_ENGINE=legacy`. Doctor e probe aggiornati (Motore RVC 3.12,
  Python 3.12, torch >= 2.6, pesi base HuBERT/RMVPE in `models/rvc312-base`).
- TTS: rimossi runtime laterale, overlay `cbdeps` e chiavi "runtime secondario"; tutte le
  varianti usano lo stesso runtime (`runtime` = `unified`).
- Requirements riorganizzati: `base.txt`, `runtime.txt`, `extras.txt`, `dev.txt`
  (rimossi `engine-posix.txt` / `engine-windows.txt`); installazione via `pip` con wheel
  (solo `sox` e `jaconv` sdist puri). `setuptools==80.10.2` per `pkg_resources` (perth).
- Windows: `setup.bat` prepara il runtime nella cartella del progetto (Python 3.12
  portatile da python-build-standalone + requirements) senza asset da scaricare; `install.conf`
  puo' ancora puntare a un archivio pronto. Il bootstrap crea `_rvc_portable_root.pth`.
- macOS: bundle `RVC Portable.app` con Python 3.12 arm64 (solo Apple Silicon), tutte wheel,
  asset RVC 3.12 inclusi; workflow su `macos-15`. Rimossi Xcode CLT/Homebrew/pkg-config/ffmpeg
  dalle dipendenze.
- Training: HuBERT via Transformers (niente fairseq), `torch.load(weights_only=False)` per i
  checkpoint di resume, asset RVC 3.12 scaricati dal catalogo RVC312.

### Corretto (macOS)

- Installazione macOS senza Homebrew, pkg-config o ffmpeg: `av==12.3.0` (wheel macOS
  arm64/x86_64) al posto di `av==10.0.0` che compilava da sorgente, `soundfile==0.13.1`,
  aggiunto `ffmpeg-python==0.2.0`.
- `fairseq` e `pyworld` compilano con il numpy/Cython del venv (`--no-build-isolation`,
  `cython>=3`, `setuptools<70`; `pyworld 0.3.5` richiede Cython 3, `fairseq 0.12.2` compila
  anche con Cython 3): serve solo Xcode Command Line Tools.
- `tensorboardX==2.6` (invece di 2.6.1, che richiede `protobuf>=4.22.3`): risolve il conflitto
  con il pin `protobuf==3.20.3` che bloccava la risoluzione di pip.
- `setup.sh` richiede Python 3.10 esatto e verifica Xcode Command Line Tools con messaggi
  operativi; i profili `cpu`/`mps` usano le wheel macOS dell'indice PyTorch.

### Aggiunto (macOS)

- Pacchetto autonomo `RVC Portable.app`: `tools/build_macos_bundle.sh` incorpora Python
  3.10 portabile, tutte le dipendenze e la UI in un `.app` (firma ad-hoc, zip con `ditto`).
- Workflow `.github/workflows/macos-bundle.yml`: costruisce `RVC-Portable-macOS-arm64.zip`
  e `-x86_64.zip` (runner macos-15 e macos-15-intel) e allega lo zip alla release.
- Guida [docs/INSTALL-MACOS.md](docs/INSTALL-MACOS.md) aggiornata con pacchetto pronto,
  Gatekeeper, posizione di `Modelli/` e build del bundle.

## [3.5.0] — 2026-12-28

Voce (TTS) modulare con motori opzionali, runtime laterale Python 3.12 e restyling.

### Aggiunto

- **Vista Voce (TTS)**: copione completo sempre visibile e modificabile, divisione automatica
  in chunk, editor per chunk, generazione, QA LFM, conversione RVC, anteprima a onda ed
  esportazione.
- **Motori TTS**: Qwen3-TTS 1.7B (Base, CustomVoice, VoiceDesign), Chatterbox Multilingual
  (clonazione, tag inline, 23 lingue), Audio8 Realistic-Air 0.6B (clonazione, 44,1 kHz) e
  LFM3-Audio 2B TTS (voci maschile/femminile, CPU-first). Capacità dichiarate per variante,
  worker JSONL dedicati e runtime scelto dalla variante.
- **Catalogo 1.5.0**: `chatterbox-multilingual` (MIT) e `audio8-realistic-air` (Apache-2.0)
  con SHA-256, scaricabili e rimovibili come componenti; `lfm3-audio-2b-q8` riusato per QA e
  TTS LFM.
- **Runtime laterale** `runtime312/` (Python 3.12.10, torch 2.7.1+cu118) per i motori con
  dipendenze diverse dal runtime 3.9; overlay `runtime312/cbdeps` per Chatterbox.
- **Flusso guidato**: workflow LFM con spiegazione di motore e fallback, kit di 3 sample
  (neutro, energico, leggero) assegnati da LFM, rolling tail di 2,8 s, parametri RVC per
  profilo A/B.
- **RVC 3.12 (sperimentale)**: sorgenti in `app/rvc312/` e worker selezionabile con
  `RVC_ENGINE=312` + `RVC_RUNTIME312`; il motore 3.9 resta il predefinito.
- **Aggiornamenti**: controllo versione con download sicuro (`app/updates.py`, API `/api/updates`).

### Modificato

- **Restyling**: font display Bricolage Grotesque caricato da `web/fonts/`, header solido
  senza vetro, bottoni di navigazione non più a pillola, primario senza ombra colorata e
  testi TTS per i nuovi motori; palette del logo (viola `#7531fe`, rosa `#e4469b`, fondo
  `#080410`).

### Corretto

- Chatterbox su CPU: caricamento dei pesi con `map_location` (prima falliva senza CUDA).
- `engine_id` e rolling context del progetto si riallineano quando si cambia variante.

## [3.4.1] — 2026-12-27

Tutto nella cartella del progetto; solo il training v2 48 kHz.

### Modificato

- Modelli e download in `models/` (training in `models/training/`), archivi temporanei in
  `models/.downloads/`, temporanei di `setup.bat` in `.tmp/setup/`; niente cache di sistema.
- Catalogo e UI training limitati a **v2 48 kHz**: rimossi i pacchetti v1/32k/40k e la scelta
  di campionamento/versione.
- Nuovo pannello **Spazio e manutenzione** in Configurazione: spazio liberabile, pulizia
  temporanei, cache download e cache job chiusi; i modelli restano protetti.

## [3.4.0] — 2026-12-27

Pesi di training inclusi, auto-stop e identità visiva del logo.

### Aggiunto

- Catalogo componenti con hash e downloader verificato; pacchetto **v2 48 kHz** incluso
  da `setup.bat`, altri campionamenti scaricabili da Addestramento.
- **Auto-stop overtraining** basato sul trend delle loss, salvataggio del miglior
  generatore, log e riepilogo nel job; patience regolabile e preset.
- **Scheda modello** `Modelli/<nome>.meta.json` (dataset, campione voce, parametri, esito).
- Pulsanti Scarica/Rimuovi pesi e modalità guidate nella sezione Addestramento.
- Palette derivata dal logo (viola/rosa), icona aggiornata, `docs/UI-STYLE.md`,
  `docs/COPY-STYLE.md`, `tools/check_copy.py`, `tools/check_ui.py` in CI.

### Corretto

- Rimossi i percorsi locali di sviluppo dai pesi; i download non falliscono più in silenzio.
- Il training 40 kHz/v1 non usa più la famiglia sbagliata.

## [3.3.7] — 2026-11-23

REAPER: impostazioni cambiabili al volo.

### Aggiunto

- L'azione **RVC Portable** lanciata **senza selezione** apre direttamente il pannello
  impostazioni: modello, indice e parametri si cambiano in qualsiasi momento senza caricare
  lo script Settings separato.
- All'inizio di ogni conversione la console di REAPER mostra la riga
  `Modello: … | indice: … | pitch … | metodo … | protect … | index rate … | formant …`.

### Note

- Le impostazioni restano salvate in ExtState; se il `.pth` configurato sparisce, l'azione
  le chiede di nuovo. Nessuna modifica al motore o alle API.

## [3.3.6] — 2026-11-23

GUI: suggerimenti compatti, menu sempre visibile, ripresa training chiara.

### Corretto

- I suggerimenti sono di nuovo piccoli pulsanti **"?"** (non più la parola "Suggerimento").
- **Menu sempre visibile**: sotto i 1440 px la navigazione va a capo su due righe; rimosso il
  pulsante mostra/nascondi (hamburger).

### Aggiunto

- **Continua training** sui job completati: chiede quante epoche aggiungere e riparte dall'ultimo
  checkpoint salvato (`POST /api/training/{id}/resume` con `add_epochs`).
- **Riprendi** sui job interrotti ora verifica che la cache esista ancora e avvisa se è stata
  pulita (non più riprendibile).
- Lo stadio "Training" non viene più saltato per errore quando esistono solo checkpoint
  intermedi (veniva considerato già fatto).

### Note

- Le voci di pulizia cache (per job e "job chiusi") restano con avviso esplicito di
  non-ripresa dopo la pulizia.

## [3.3.5] — 2026-11-23

System tray Windows.

### Aggiunto

- **Icona nella system tray** con menu: Mostra, Avvia monitoraggio, Ferma monitoraggio,
  Ferma monitoraggio e motore, Scarica motore, Apri cartelle Modelli/log, Esci.
- Chiudendo la finestra l'app **resta attiva** nella tray; l'uscita automatica per inattività
  è disabilitata finché la tray è attiva.
- API `POST /api/system/engine/unload` per scaricare il modello dalla VRAM.
- Opzione `--no-tray`; nessuna tray con `--headless`.
- Icona `web/assets/icon.ico` e guida [docs/TRAY.md](docs/TRAY.md).

### Note

- La tray usa le API locali con token, senza porte aggiuntive.
- Su macOS/Linux resta il comportamento classico.

## [3.3.4] — 2026-11-23

Correzione Addestramento, menu adattivo e stile più sobrio.

### Corretto

- **Errore di avvio in Addestramento** (`Cannot access 'finetuneField' before initialization`):
  il campo fine-tune veniva letto prima della sua creazione; ora la card si apre correttamente.
- **Menu in overlap** sulle finestre medie (es. 1219 px): sotto i 1440 px la navigazione passa a
  un pulsante hamburger con mostra/nascondi, chiusura su selezione, Escape e click esterno.

### Modificato

- Stile meno "neon": pulsanti primari solidi, progress e slider senza gradienti, stati attivi con
  bordo sottile invece dell'alone; logo e badge più sobri.

## [3.3.3] — 2026-11-23

Fine-tune in evidenza e pulizia cache dei training.

### Aggiunto

- **Fine-tune visibile** nel form Addestramento: "Rifinisci un modello esistente" non è più
  nascosto tra i parametri avanzati; parte da un `.pth` esistente con backup automatico.
- **Pulizia cache** per singolo job e per tutti i job chiusi, con conferma: elimina dataset
  copiato, feature, checkpoint intermedi e output temporanei; il modello finale resta in `Modelli/`.
  Dopo la pulizia il job non è più riprendibile (avviso esplicito).
- Capacità training con spazio occupato e pulsanti di manutenzione.

### Note

- Le API di pulizia sono `POST /api/training/{id}/cleanup` e `POST /api/training/cleanup`.

## [3.3.2] — 2026-11-23

Suggerimenti guidati nella GUI.

### Aggiunto

- Pulsanti **"?"** accanto ai campi di Addestramento, Configurazione e Modelli, con tooltip
  accessibili (anche da touch) che spiegano quali valori scegliere: F0, epoche, batch, campione
  di test, fine-tune, indice manuale, pitch/protezione/index rate.
- Riga di **consigli rapidi** nella sezione Addestramento.

### Note

- Nessuna modifica al motore, al formato dei modelli o alle API.

## [3.3.1] — 2026-11-23

Log di training leggibile e confronto automatico dei checkpoint.

### Aggiunto

- **Log a fine pagina** nella vista Addestramento: auto-scroll sulle ultime righe (200–2000),
  pulsante "Segui fine", copia del log e conteggio righe; i parametri risolti e i comandi dei
  singoli stadi vengono scritti nel log.
- **Confronto checkpoint**: dopo il training i `.pth` salvati vengono provati su un campione
  (10 s, due passate per ridurre il rumore), con punteggio qualità; il migliore diventa il
  modello finale.
- **Rifinitura di un modello esistente**: campo opzionale "Rifinisci da modello"; converte il
  `.pth` nel formato di training, usa i pesi base per il discriminatore e fa un **backup**
  automatico in `Modelli/backups/` prima di sovrascrivere.
- Campione di test opzionale per il confronto checkpoint.
- **Un solo training attivo**: secondo job rifiutato (409) e badge "TRAINING ATTIVO" nella UI.
- Dataset spot pulito generato in `Modelli/Dataset_Spot_Locali_pulito` (497 training + 5 validation).

### Corretto

- Il training ora mostra epoche/e Loss correttamente (i marcatori `RVC_EPOCH`/`RVC_STEP`
  arrivano con il prefisso del logger).
- `tools/reaper_helper.py`: indice vuoto non viene più interpretato come la cartella corrente.
- Cura dataset: i file puliti vengono esportati con estensione `.wav` corretta.

## [3.3.0] — 2026-11-23

Cura del dataset e indice manuale per modello.

### Aggiunto

- **`tools/curate_dataset.py`**: analisi qualità (loudness, clipping, silenzio, rumore, musica),
  deduplica (SHA-256, simili opzionali), report JSON/CSV/MD e cartelle `clean/`, `review/`,
  `validation/`; guida in [docs/DATASET.md](docs/DATASET.md).
- **Analisi dataset arricchita**: "Analizza dataset" ora riporta anche un campione di qualità
  (musica probabile, saturazione, rumore, stereo) con avvisi operativi.
- **Indice manuale per modello**: nella vista Modelli ogni `.pth` può ricevere un qualsiasi
  `.index` dall'elenco completo; l'associazione è salvata in `audio.index_overrides` e usata
  anche da `modelli.txt` per Android.
- API `PUT /api/models/index`; `GET /api/models` restituisce anche `indexes`.

### Note

- Il riconoscimento musica è un'euristica prudente (ritmo + percussività): i file dubbi vanno
  in `review/` e vanno ascoltati.
- Nessuna modifica al motore o al runtime.

## [3.2.0] — 2026-11-23

Addestramento integrato, integrazione REAPER, auto-test dei parametri e distribuzione Linux/macOS.

### Aggiunto

- **Addestramento RVC** (tab **Addestramento**): da dataset a `.pth` + `.index`, con preset
  Veloce/Bilanciato/Qualità, avanzamento per stadio, log, annulla/riprendi, test del modello.
  Pipeline vendorizzata RVC1006Nvidia (MIT) con HuBERT fairseq e RMVPE del runtime.
- **REAPER**: azione `Reaper/RVC_Portable.lua` (voce→voce sugli item selezionati, output in
  `RVC_out/` e traccia figlia), pannello impostazioni e **auto-test** su 10 s prima del file intero.
- **Auto-test parametri**: griglia metodo/index rate/protezione misurata su intonazione, timbro,
  articolazione e clipping (`app/tuning/auto_tune.py`, opzione `--auto` dell'helper).
- **Formant shift** (−12…+12 semitoni) implementato con pyworld, disponibile su PC, Android e REAPER.
- **Android 4.0**: schermate Registra/Tracce/Voce, menu “Altro” per gli strumenti avanzati,
  rotazione libera e layout a due colonne in orizzontale, formant nella configurazione remota.
- **Linux/macOS**: `setup.command`, download automatico dei pesi base in `tools/bootstrap.py`,
  archivi di release per linux-x86_64 e macOS con Reaper e training inclusi.

### Corretto

- **Monitor silenzioso**: nessun avvio automatico, log di ciclo a DEBUG, loop event-driven con
  spegnimento su inattività e stop immediato.
- `config.json` Dropbox non viene più riscritto in continuazione (heartbeat separato).
- Android: remote config ora include `formant`; build 4.0 (versionCode 8).

### Note

- Il training richiede GPU NVIDIA (Windows/Linux); su macOS gira su CPU ed è sconsigliato.
- Il runtime Windows resta l'asset separato `runtime-v3.0.0` (invariato).
- Pulizia progetto: artefatti di test, profilo browser e runtime 3.0.0 spostati in `da_eliminare/`
  (~4,8 GB), con `tools/cleanup_project.py` per ripetere l'operazione. Stato aggiornato in
  [docs/STATUS.md](docs/STATUS.md).
## [3.0.0] — 2026-10-20

Riscrittura completa: architettura frontend/backend, ripristino del motore RVC, multi-OS e riordino.

### Corretto

- **Motore RVC assente**: il runtime Python 3.12 non conteneva `rvc_python`/`fairseq` e ogni
  conversione falliva (la CLI `-m rvc_python` usciva con errore). Il runtime 3.12 è stato
  sostituito con il runtime portatile verificato **Python 3.9.13 + torch 2.0.0+cu118 +
  rvc-python 0.1.5 + fairseq 0.12.2**, con pesi HuBERT/RMVPE inclusi (nessuna rete richiesta).
- **Finestra CMD all'avvio**: `run.bat` lancia `pythonw` e non mostra console; in caso di errore
  ora scrive su `data/logs` e mostra un dialog nativo (prima gli errori erano invisibili).
- **Dropbox `Invalid client_id`**: la App Key non è più fissa; è configurabile nella tab Cloud e
  gli errori OAuth vengono tradotti con istruzioni (creare Scoped App, incollare la chiave).
- **Indice `trained_*` ignorato**: risolto con alias automatico `added_*` nella cache.
- **DirectML/fcpe**: rimossi dalla UI perché non supportati dal motore (prima fallivano in silenzio).
- **Deadlock all'avvio del worker** (Windows): il caricamento della DLL OpenBLAS di numpy andava
  in stallo se un thread era già in attesa su stdin; ora il worker fa warm-up di torch/rvc-python
  prima di avviare il lettore dei comandi (pronto in ~4,5 s, poi `load` in ~0,3 s).
- **Riavvio con job appesi**: i job rimasti `queued`/`running` su disco vengono marcati
  `failed/interrupted` all'avvio, senza restare per sempre "in coda".
- **Monitoraggio all'avvio**: `monitor.enabled_on_start` ora viene rispettato davvero (prima era
  solo un'impostazione salvata): aprendo l'app il watcher parte da solo sulla cartella configurata.
- **Riconversione stesso nome**: la chiave di deduplica include ora dimensione e mtime del file,
  quindi un file ricaricato con lo stesso nome (tipico del flusso telefono) viene rielaborato.
- **Dropbox in sincronizzazione continua**: `config.json` non viene più riscritto dal PC a ogni
  salvataggio (era il loop principale): è un flusso telefono → PC, applicato in hot-reload senza
  rimbalzo. Anche le normali modifiche impostazioni del PC non toccano più Dropbox. `status.json`
  viene aggiornato solo quando cambia lo stato, con heartbeat ogni 5 minuti
  (`android.status_heartbeat_s`). Dopo una config Android lo stato viene aggiornato subito.

### Aggiunto

- **Ponte Android/Dropbox** (flusso principale del progetto): l'app mini-DAW Android registra e
  monta, carica il WAV in `Dropbox/TestRVC/AudioIn` e attende `AudioOut/<stesso nome>.wav`.
  Il PC, con il solo **client Dropbox desktop**, monitora la cartella, applica il `config.json`
  scritto dal telefono (hot-reload), converte e riscrive il risultato: nessun token sul PC.
  Preset con auto-rilevamento Dropbox, `modelli.txt` generato dai modelli del PC, config ibrida
  v3+piatto, output con lo stesso nome, monitor auto-avviato. Dettagli: `docs/ANDROID-BRIDGE.md`.
- **Controllo remoto PC dall'Android**: il PC scrive `status.json` nella cartella condivisa (heartbeat ogni ~5 s con motore, device, coda, watcher, ultima config applicata e parametri audio). L'app mostra ONLINE/OFFLINE e permette di inviare `config.json` con pitch/formant/index rate/protezione/metodo/modello: il PC applica con hot-reload in ~2 s. Nessuna porta aperta, nessuna VPN.
- **Cartelle modelli extra** (`audio.extra_model_dirs`): i modelli possono stare in `Modelli/`, in
  una cartella Dropbox o altrove; scansione, `modelli.txt` e UI li includono.
- **ConfigSync** (`app/android_bridge.py`): hot-reload reale di `cloud.local_path` (config v3 o
  piatto Android), con riscrittura ibrida per tener allineati PC e telefono.
- Backend **FastAPI** locale con token, controllo Host/Origin, CSP e nessun CORS.
- Interfaccia **SPA zero-build** (HTML/CSS/JS) con temi chiaro/scuro, IT/EN istantaneo,
  dashboard, configurazione, monitor, modelli, cloud e avanzate.
- **Coda job** con worker GPU singolo, modello caldo in cache, progresso, cancel, retry,
  deduplica e cronologia persistente.
- **SSE** (`/api/events`) per log, job, monitor, configurazione e motore.
- **Diagnostica** (`--doctor`, `/api/system/diagnostics`) con controlli e suggerimenti.
- **Config schema v3** annidato, scrittura atomica, backup `.bak`, migrazione automatica dal v2.
- **Dropbox client proprio** (PKCE, refresh token, conflitti, retry) senza SDK.
- **Launcher multi-OS**: `run.bat`, `run-console.bat`, `run.sh`, `run.command`, `setup.bat`, `setup.sh`.
- **Quarantena** `da_eliminare/` con inventario e ripristino (`tools/quarantine.py`).
- **Distribuzione GitHub**: repository solo sorgenti (~3 MB) e installer `setup.bat` che scarica
  una sola volta il runtime del motore (~3,5 GB) da un asset della Release, verifica SHA-256 e
  gestisce la divisione in parti oltre il limite GitHub di 2 GiB. Config in `install.conf`,
  build dell'asset con `tools/build_runtime_asset.py`, controllo igiene con `tools/check_repo.py`.
  Guide: `docs/INSTALL.md` (utenti) e `docs/PUBLISHING.md` (maintainer).
- **Runtime sfoltito**: `tools/trim_runtime.py` sposta in quarantena i pacchetti non usati
  (gradio, tensorboard, onnx/onnxruntime, DirectML): **−556,6 MB** sul runtime.
- **Screenshot UI** in `docs/img/` (dashboard, configurazione, monitor, modelli, cloud, avanzate),
  catturabili con `tools/screenshots.py`.
- **E2E reali**: `tests/e2e/run_real_conversion.py` (motore), `tests/e2e/run_api_e2e.py`
  (API, audio, Range, waveform, shutdown) e `tests/e2e/run_android_bridge.py` (telefono →
  AudioIn → PC → AudioOut, con FakeEngine).
- Documentazione: architettura, installazione per OS, cloud, troubleshooting, migrazione,
  contratto API, confronto con la 2.0.
- Test unitari/integrazione (193 test) e CI GitHub Actions su Windows/macOS/Linux, release tool.

### Cambiato

- Avvio senza console: la variante di debug è `run-console.bat`.
- Dati utente spostati in `data/` (portatile) con fallback alla cartella utente.
- `config.json` migrato in `data/config.json` (schema v3).
- Catalogo traduzioni unico in `locales/` (IT/EN) servito anche al backend.
- Runtime del motore gestito da `tools/bootstrap.py` (check/install/offline/restore).

### Rimosso / archiviato

- GUI CustomTkinter, script sparsi della 2.0, vecchi requirements, vecchie distribuzioni
  (Windows/macOS/Linux) e backup: spostati in `da_eliminare/` (nessuna cancellazione).
- Dipendenze inutilizzate: `customtkinter`, `dropbox` SDK, `gradio` residuo.

### Note

- PyTorch deve restare `< 2.6` (fairseq + `torch.load`).
- macOS/Linux richiedono Python 3.10 e la compilazione di fairseq (Xcode CLT / build-essential).
- Il modello `LoZio` della vecchia distribuzione è stato conservato in `Modelli/Archivio/Paolo/`.
