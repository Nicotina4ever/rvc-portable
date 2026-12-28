# Stato del progetto — 23 novembre 2026

Questo documento è il punto di riferimento per capire **cosa è pronto, cosa è stato testato e
cosa resta da verificare**. Aggiornalo a ogni rilascio.

## Versioni

| Componente | Versione | Release |
|---|---|---|
| RVC Portable (PC) | **3.5.0** | <https://github.com/Nicotina4ever/rvc-portable/releases/tag/v3.5.0> |
| Runtime Windows | unificato Python 3.12 (preparato al volo da `runtime\prepare_runtime.bat` / `setup.bat`; nessun asset pesante di default) | — |
| RVC-Droid (Android) | **4.0** | <https://github.com/Nicotina4ever/rvc-droid/releases/tag/v4.0> |
| Motore | RVC 3.12 (Transformers) + torch 2.7.1+cu118 + transformers 4.57.3 | — |

## Cosa è pronto

### PC

- **Addestramento RVC** (tab Addestramento): da cartella/ZIP a `.pth` + `.index`, con preset,
  avanzamento per stadio, log, annulla/riprendi e test del modello.
  Guida: [TRAINING.md](TRAINING.md).
- **REAPER**: `Reaper/RVC_Portable.lua` converte gli item selezionati e li importa in una traccia
  figlia (`RVC_out/`), con auto-test e formant. Guida: [../Reaper/README.md](../Reaper/README.md).
- **Auto-test parametri** (`app/tuning/auto_tune.py`, `--auto` dell'helper): griglia
  metodo/index/protect misurata su intonazione, timbro, articolazione e clipping.
- **Formant shift** (−12…+12) via pyworld, disponibile su PC, Android e REAPER.
- **Indice manuale per modello**: dalla vista Modelli puoi assegnare qualsiasi `.index` a un
  `.pth`, anche con nome diverso; l'elenco degli indici è sempre disponibile.
- **Log di training a fine pagina**: la vista Addestramento mostra le ultime righe con
  auto-scroll, copia e scelta del numero di righe.
- **Confronto checkpoint** e **rifinitura di un modello esistente** con backup automatico.
- **Un solo training attivo alla volta**: il backend rifiuta un secondo job e la UI mostra
  il badge "TRAINING ATTIVO"; i job annullati si possono eliminare dalla lista.
- **Suggerimenti in GUI**: pulsanti "?" accanto ai campi di Addestramento, Configurazione e
  Modelli, con consigli pratici (F0, epoche, indice manuale, formant, dataset).
- **Menu adattivo**: sotto i 1440 px la navigazione si compatta dietro un pulsante hamburger
  (mostra/nascondi), evitando sovrapposizioni con stato/lingua/tema.
- **System tray Windows**: icona con menu Mostra, Avvia/Ferma monitoraggio, Ferma monitoraggio
  e motore, Scarica motore, Apri cartelle, Esci. Chiudendo la finestra l'app resta attiva.
- **Stile più sobrio**: meno gradienti e aloni neon su pulsanti, progress e stati attivi.
- **GUI**: pulsanti "?" compatti; menu sempre visibile su due righe (niente hamburger);
  **Continua training** sui job completati (epoche extra dal checkpoint) e **Riprendi**
  su quelli interrotti; pulizia cache con avviso di non-ripresa.
- **Fine-tune ben visibile** nel form Addestramento e **pulizia cache** per singolo job o per
  tutti i job chiusi, con conferma: libera dataset copiato, feature, checkpoint intermedi e
  output temporanei; il modello finale in Modelli/ resta.
- **Monitor silenzioso**: niente avvio automatico, log di ciclo a DEBUG, stop su inattività.
- **Distribuzione Linux/macOS**: archivi dedicati, `scripts/linux/setup.sh` / `scripts/macos/setup.command`, download pesi base.

### Android

- RVC-Droid 4.0: schermate **Registra / Tracce / Voce**, menu **Altro**, rotazione libera e layout
  a due colonne in orizzontale.
- **Gobbo sopra il video** (script sincronizzato alla riproduzione).
- **Regioni**: pulsante REGIONI in Tracce → export locale o batch RVC via Dropbox.
- **Formant** nella configurazione remota.

## Cosa è stato verificato

| Verifica | Esito |
|---|---|
| Test PC (`pytest`) | **241 passed, 1 skipped** |
| Ruff | pulito |
| Training end-to-end | sì: preprocess → F0 → HuBERT → train 1 epoca → indice, `.pth` + `.index` prodotti |
| REAPER portable | sì: item convertito, `RVC_out/test_RVC.wav` creato, traccia figlia “Voce [RVC]” |
| Auto-test su voce reale | sì: metriche sensate (F0 ~238 cents, centroide ~1.01, HF ~1.02) |
| Formant su conversione reale | sì (`--formant 2`) |
| Build APK release | sì, firmato (versionCode 8, versionName 4.0) |
| Dataset spot | 502 file, **165,7 min**, 48 kHz, pronto (1 file <3 s ignorato) |
| Cura dataset (campione) | analisi qualità/musica/duplicati verificata su 12 file |
| Dataset pulito generato | `Modelli/Dataset_Spot_Locali_pulito`: 497 training + 5 validation, 165,7 min |
| Confronto checkpoint | due passate su campione, scelta del migliore (test su checkpoint reale) |
| Fine-tune | conversione `.pth` e backup automatico verificati |

## Cosa NON è stato verificato

- APK 4.0 su **telefono reale** (nessun device ADB collegato durante lo sviluppo).
- Archivi Linux/macOS su **VM** (li testerà l'utente).
- **Training completo** del dataset spot: 2h45m di audio, durerebbe ore di GPU. Il test ha usato
  un dataset sintetico da 12 s per validare la pipeline, non la qualità del modello.

## Ottimizzazione e spazio

- `tools/cleanup_project.py` sposta gli artefatti rigenerabili in `da_eliminare/`:
  - `--dry-run` (default): mostra il piano;
  - `--apply`: esegue;
  - `--report`: solo spazio occupato.
  - `--purge` (con `--apply`): elimina invece di spostare in quarantena;
  - `--external`: mostra anche i residui esterni (VHDX WSL, temporanei pytest);
  - `--apply --external --clean-external`: elimina i temporanei pytest;
  - `--compact-wsl Ubuntu-K-Drive`: esegue `wsl --shutdown` e
    `wsl --manage <distro> --compact` sul VHDX (WSL 3.0+).
- Non tocca mai `Modelli/`, `Progetto/`, `runtime/`, `Reaper/portable/` e `data/state/`.
- **Pulizia esterna (28/12/2026)**: rimossa la cache pip WSL creata dai test (3,0 GB, lasciata
  quella preesistente di luglio); `K:\wsl\ext4.vhdx` compattato da 45 GiB a 22,2 GiB e
  riportato non-sparse; rimossi i temporanei pytest. Cache HF/Torch e `TMP`/`TEMP` dei worker
  RVC, TTS e training sono ora confinati in `models/.hf`, `models/.torch`, `models/.cache` e
  `data/tmp/` (niente più scritture in `%USERPROFILE%\.cache`).
- Spazio tipico del progetto dopo la pulizia: `runtime/` 7,1 GB, `models/` 16,6 GB (modelli
  TTS/RVC), `Modelli/` 2,5 GB (dati dell'utente); il repository Git resta leggero (~2,8 MB di
  `.git`). `da_eliminare/` è locale e non versionata.

## Prossimi passi consigliati

1. Provare l'APK 4.0 su un telefono e l'archivio Linux/macOS su VM.
2. Con il dataset spot: creare il modello con preset **Qualità** (o Bilanciato per una prova),
   togliendo musica/jingle; poi usare l'auto-test per scegliere `index_rate`/`protect`/formant.
3. Valutare restauro audio / TTS per le parole dove il modello fatica (progetto separato).


### Fase 0 e avvio Fase 2 (27/12/2026)

- **Spike TTS riuscito** sulla RTX 4060 Ti: Qwen3-TTS 1.7B Base (caricamento 12,3 s, 4,6 s
  audio in 20,5 s, picco 4185 MB) e CustomVoice 1.7B (3,3 s / 6,2 s, 4123 MB), unload ok.
  LFM3-Audio-2B Q8_0 + mmproj con llama.cpp build 12977 trascrive correttamente l'italiano.
  Dettagli: `docs/SPIKE-TTS.md`.
- Modelli scaricati in `models/qwen3-tts/` e `models/lfm3-audio-2b/`; output di prova in
  `data/tmp/spike/`. Nessuna release pubblicata per queste modifiche.
- **Nucleo TTS** (senza UI e senza worker di coda): adapter con capacità dichiarate,
  preparatore prompt italiano, chunker, WER/diff, progetti persistenti con requisito
  esplicito di audio+trascrizione per Base, worker JSONL Qwen e client con cache/temp nel
  progetto, API progetti/prompt/riferimento. Test unitari e di integrazione verdi.
- **Batch automatico dalla VRAM** con unload del motore RVC prima del training;
  interruttore in Addestramento per tornare al valore manuale.
- **Da fare**: coda TTS e coordinatore GPU, runtime laterale impacchettato, catalogo
  componenti TTS/LFM, UI editor + anteprima continua, QA, RVC-only, Android, aggiornamenti.
  Nessun bump di versione fino a completamento.

## Fase 1 del piano (27/12/2026)

- **Pesi training**: il pacchetto v2 48 kHz è scaricabile su richiesta (`--with-training` o UI)
  dalla release `v3.5.0`. Per l'addestramento nuovo sono supportati solo **v2 a 48 kHz**;
  i pacchetti v1/32k/40k sono stati rimossi dal catalogo.
- **Tutto nella cartella del progetto**: modelli e download in `models/`, temporanei di
  `setup.bat` in `.tmp/setup`, niente cache di sistema. Impostazioni → **Spazio e manutenzione**
  mostra lo spazio liberabile e pulisce temporanei, cache download e job chiusi.
- **Auto-stop overtraining**: patience 50 (preset 20/50/60), salvataggio del miglior
  generatore, selezione checkpoint e log nel job. `Continua training` azzera il conteggio.
- **Scheda modello** `Modelli/<nome>.meta.json` con dataset, campione voce e parametri.
- **Palette del logo** (viola `#7531fe`, rosa `#e4469b`) in tema scuro e chiaro;
  `tools/check_copy.py` e `tools/check_ui.py` in CI.
- Guida componenti: `docs/COMPONENTS.md`; regole: `docs/UI-STYLE.md`, `docs/COPY-STYLE.md`.
- **Da fare nelle fasi successive**: catalogo TTS, runtime Qwen3-TTS, editor a chunk,
  QA LFM, anteprima continua, Android remoto, aggiornamenti sicuri.

## Punto di arrivo (23/11/2026)

- App **3.3.2** in esecuzione con una sola istanza; nessun training attivo.
- **Dataset pulito**: `Modelli/Dataset_Spot_Locali_pulito` (497 training + 5 validation, 165,7 min,
  WAV 48 kHz mono). L'originale in `Modelli/Dataset_Spot_Locali` è intatto.
- **Spazio**: `runtime/` 5,7 GB, `Modelli/` 3,5 GB (originale + pulito), `data/` ~0,02 GB,
  `da_eliminare/` ~0,45 GB (cancellabile quando vuoi), `dist/` solo gli archivi 3.3.2.
- **GUI**: suggerimenti "?" su Addestramento/Configurazione/Modelli, log di training con
  auto-scroll, confronto checkpoint e fine-tune con backup.
- **Un solo training alla volta**: il backend risponde `409 training_busy`; i job annullati
  possono essere eliminati dalla lista.
- **Release**: [PC 3.4.1](https://github.com/Nicotina4ever/rvc-portable/releases/tag/v3.4.1) ·
  [Android 4.0](https://github.com/Nicotina4ever/rvc-droid/releases/tag/v4.0).

## Motori TTS opzionali (28/12/2026)

- **Catalogo 1.5.0**: aggiunti `chatterbox-multilingual` (MIT, 3,21 GB) e
  `audio8-realistic-air` (Apache-2.0, 2,57 GB), con 6 e 13 file verificati via SHA-256.
  Installati in locale sotto `models/chatterbox/multilingual` e
  `models/audio8/Realistic-Air-0.6B` e registrati con `adopt()`.
- **Quattro motori**: Qwen3-TTS (Base/CustomVoice/VoiceDesign), Chatterbox Multilingual,
  Audio8 Realistic-Air 0.6B, LFM3-Audio 2B TTS (nuova variante che riusa il componente QA).
  `find_caps` risolve le varianti su tutti gli adapter; il servizio sceglie worker e runtime
  per variante; i worker nuovi sono `chatterbox_worker.py`, `audio8_worker.py`,
  `lfm_tts_worker.py`.
- **UI Voce**: note per variante derivate dalle capacità, runtime secondario Python 3.12
  mostrato nel riquadro runtime, selettore voce LFM (maschile/femminile), blocco riferimento
  per Chatterbox e Audio8, suggerimenti per i tag inline. Nessun ramo fisso per motore.
- **Verifiche**: test IT→IT Chatterbox (6,52 s @ 24 kHz) e Audio8 (7,94 s @ 44,1 kHz);
  worker LFM TTS su CPU (7,68 s @ 24 kHz in 12,6 s); API end-to-end LFM, Chatterbox con
  clonazione (26,3 s) e Audio8 (11,3 s); test unitari e controlli copy/UI verdi.
  Dettaglio: [MOTORI-TTS.md](MOTORI-TTS.md).
- **Da fare**: giudizio di ascolto dell'utente; pulizia finale.

## Runtime unificato Python 3.12 (28/12/2026)

- **Un solo runtime**: `runtime/` è Python 3.12.10 con torch 2.7.1+cu118, transformers 4.57.3,
  RVC 3.12 (senza fairseq), TTS Qwen3/Chatterbox/Audio8, training e QA. Rimossi
  `runtime-py39-backup/`, l'overlay `runtime/cbdeps`, il runtime laterale `runtime312/` e
  `tools/install_tts_runtime.py`. Creata `runtime/Lib/site-packages/_rvc_portable_root.pth`
  per il Python portabile Windows (`-m app`).
- **Motore RVC 3.12 predefinito** (`RVC_ENGINE=legacy` per il worker storico); doctor, probe
  e training adattati (HuBERT via Transformers, `weights_only=False` sui resume, asset in
  `models/rvc312-base`).
- **Requirements riorganizzati**: `base.txt`, `runtime.txt`, `extras.txt`, `dev.txt`, lock
  `requirements/locks/windows-py312-runtime.txt`; `setup.bat` costruisce il runtime nella
  cartella (python-build-standalone) e il bundle macOS è arm64 con Python 3.12.
- **Verifiche**: `pytest` 280 passati / 7 saltati; ruff pulito; doctor esito `OK`;
  Qwen3-TTS CustomVoice (CPU e API GPU 2,08 s), Chatterbox con clonazione, Audio8, LFM via API;
  RVC 3.12 su CPU (3,98 s in 10,3 s) e via `reaper_helper` su GPU; training smoke completo
  (preprocess, F0, HuBERT, 1 epoca, indice).

## Installazione pulita, modelli e profili (28/12/2026)

- **Test da zero (Windows)**: copia pulita dei sorgenti, `setup.bat --profile cpu
  --no-training --no-pause` → PBS Python 3.12.16, torch 2.7.1+cpu, transformers 4.57.3,
  RVC 3.12, TTS; asset RVC 3.12 (353 MB); doctor senza errori (solo `paths` WARN perché
  manca ancora un modello).
- **Modelli**: da installazione pulita tutti i componenti risultano `missing`; scaricati e
  rimossi con le API/UI: `training-pretrained-v2-48k` (0,44 GB in 24 s), `lfm3-audio-2b-q8`
  (2,15 GB in 42 s), `llama-runtime-win-x64` (0,67 GB in 55 s). Dopo la rimozione i file
  sono spariti e i componenti tornano `missing` (liberati 2.150 + 848 + 437 MB).
  LFM3 TTS ha sintetizzato sulla CPU pulita (risposta audio di 30.764 byte in 29,3 s).
- **Problema trovato e risolto**: la release `runtime-components-v1.0` non esisteva e
  `llama-runtime-win-x64` dava 404. Ricostruito l'archivio (670.877.616 byte, SHA-256
  `9e05d45c…`), pubblicata la release con l'asset e aggiornato il catalogo a **1.5.1**
  (niente più parti `.001`).
- **Profili**: `--profile cpu` installa torch `+cpu`; `--profile cuda118` CUDA 11.8 (default
  Windows); `--profile auto` PyPI su Linux/macOS; `--profile mps` solo macOS. `setup.bat`
  accetta `--profile` e `--no-training`; il bootstrap sostituisce la variante di torch se
  già presente. `--no-training` salta `matplotlib` e i pesi training; `scikit-learn` resta
  perché richiesto da librosa. MPS resta sperimentale per RVC e non usato dai worker TTS;
  il training richiede NVIDIA CUDA. Il runtime llama è disponibile come componente Windows.

## Avvio e UI (28/12/2026)

- `run.bat` apre la finestra app Chrome/Edge (`--app`) con tray; se esiste un'altra istanza,
  la riapre nella stessa modalità invece di aprire una scheda nel browser predefinito.
- Voce mostra una barra compatta dei motori TTS con il pulsante **Controlla i motori TTS**
  che porta a **Spazio e manutenzione → Modelli e componenti** (scroll automatico).
- Spazio raggruppa i componenti in Motori TTS, QA e runtime, Addestramento; niente più
  identificatori tecnici (`tts-model`, `qa-model`) nelle righe.
- Asset statici con `Cache-Control: no-cache`; test: 290 passati, 7 saltati; check web/UI/copy/i18n verdi.
- Design pass anti-slop: palette dal logo (viola/rosa) sulle superfici scure, etichette in
  minuscolo naturale, badge e raggi più sobri, card piatte, niente glow/animazioni decorative,
  dropzone a nastro; nel footer resta solo "Powered by Nicola Lanci" → sito, con i contatti
  completi in Aiuto → Contatti.
