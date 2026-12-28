# Installazione — macOS 12+ (Apple Silicon)

## Pacchetto pronto (RVC Portable.app)

Il modo più semplice è usare l'app già completa: `RVC-Portable-macOS-arm64.zip` per i Mac
Apple Silicon (M1/M2/M3/M4), dalla pagina delle Release oppure dagli artefatti della
workflow **macOS Bundle** in GitHub Actions.

Dentro c'è `RVC Portable.app` con il **runtime unificato Python 3.12**: torch 2.7.1,
transformers 4.57.3, RVC 3.12 (senza fairseq), TTS Qwen3/Chatterbox/Audio8, training e QA.
Niente Homebrew, Xcode, pkg-config, ffmpeg o compilazioni: tutte wheel pronte.

### Primi passi

1. Scompatta lo zip e trascina `RVC Portable.app` in `Applicazioni` (o in una cartella tua).
2. Al primo avvio fai **clic destro sull'app → Apri → Apri**: l'app non è firmata con un
   certificato Apple, quindi macOS chiede conferma una volta. In alternativa:

   ```bash
   xattr -dr com.apple.quarantine "/Applications/RVC Portable.app"
   ```

   Apri l'app da `Applicazioni` (non dalla cartella `Download`): da lì macOS la avvierebbe
   in una copia di sola lettura.
3. I modelli RVC (`.pth` + `.index`) vanno in `Modelli/` dentro il pacchetto: clic destro su
   `RVC Portable.app` → **Mostra contenuto pacchetto** → `Contents/Resources/Modelli`.
   In alternativa scegli una cartella esterna da **Configurazione**.
4. Configurazione, log e cache restano in `Contents/Resources/data`.

Per vedere i log e avviare da Terminale: doppio clic su
`Contents/Resources/run-console.command` (stessa cartella di `Modelli/`), oppure:

```bash
cd "/Applications/RVC Portable.app/Contents/Resources"
./runtime/bin/python3 launch.py --console
```

### Limiti

- Solo **Apple Silicon (arm64)**: torch 2.7.1 non pubblica wheel macOS Intel.
- Il pacchetto non include i modelli vocali `.pth`/`.index` (si copiano in `Modelli/`).
- Il motore **RVC 3.12 gira su CPU** su macOS: **MPS non è supportato** dal motore (non è
  offerto nelle impostazioni). Su Apple Silicon la CPU è più lenta di una GPU NVIDIA.
- I worker TTS usano CUDA se disponibile, altrimenti **CPU** (non usano MPS).
- **LFM3 TTS/QA** richiede i binari `llama-cli`/`llama-tts`, non inclusi nel bundle macOS (il
  componente runtime llama è disponibile solo per Windows): su macOS LFM non è utilizzabile.
- Il **training** richiede una GPU NVIDIA CUDA: su macOS non è utilizzabile; `--no-training`
  evita di installare `matplotlib` e i pesi training.

## Installazione manuale dal sorgente

Serve solo **Python 3.12**: niente Xcode, Homebrew o compilatori. Tutti i pin hanno wheel
anche su macOS arm64.

| Voce | Note |
|---|---|
| macOS | 12 Monterey o superiore (consigliato 13+), Apple Silicon |
| Python | **3.12** da python.org o Homebrew (`brew install python@3.12`) |
| Disco | ~10 GB liberi |
| Modelli `.pth` | a parte, in `Modelli/` |

```bash
git clone https://github.com/Nicotina4ever/rvc-portable.git ~/Applications/RVC-Portable
cd ~/Applications/RVC-Portable
chmod +x scripts/linux/*.sh scripts/macos/*.command
./scripts/linux/setup.sh
```

`scripts/linux/setup.sh` chiama `tools/bootstrap.py --install`:

1. controlla Python 3.12;
2. crea `runtime/` come virtualenv Python 3.12;
3. installa `requirements/base.txt`, `runtime.txt`, `training.txt` e `extras.txt`: torch 2.7.1
   da PyPI con MPS, transformers 4.57.3, RVC 3.12, training e TTS (Chatterbox, Qwen3-TTS);
4. scarica gli asset RVC 3.12 (HuBERT/RMVPE) in `models/rvc312-base`;
5. verifica import e motore.

Opzioni:

```bash
./scripts/linux/setup.sh --profile cpu       # torch CPU
./scripts/linux/setup.sh --profile mps       # default su macOS (PyPI con Metal/MPS)
./scripts/linux/setup.sh --no-training       # niente matplotlib/pesi training (training non usabile)
./scripts/linux/setup.sh --offline wheelhouse/   # installazione offline da wheel locali
```

## Avvio (dal sorgente)

```bash
./scripts/macos/run.command      # doppio click nel Finder oppure da terminale
./scripts/linux/run.sh           # equivalente da terminale
```

- Si apre una finestra app dedicata se Chrome/Chromium/Edge è installato, altrimenti il
  browser predefinito.
- Modalità server: `./scripts/linux/run.sh --headless --console` (stampa l'URL con il token).

## Configurazione iniziale

Per il flusso telefono **Android** ↔ Dropbox ↔ PC: tab **Cloud** → **Rileva Dropbox** → **Attiva preset**.

Per l'uso locale:

1. Tab **Configurazione**: cartella input, output, modello `.pth` e indice.
2. **Salva** → tab **Monitor** → **Avvia monitoraggio**.
3. Metti un file audio nella cartella input.

## Addestramento e REAPER

- **Addestramento**: il tab esiste e funziona, ma su Mac gira su **CPU**: per dataset reali è
  molto lento, quindi è consigliato creare il modello su un PC NVIDIA e copiare il `.pth` in `Modelli/`.
  Dettagli: [TRAINING.md](TRAINING.md).
- **REAPER**: carica `Reaper/RVC_Portable.lua`; nel dialog indica
  `~/Applications/RVC-Portable/runtime/bin/python3` e `.../tools/reaper_helper.py`.
  Dettagli: [../Reaper/README.md](../Reaper/README.md).

## Verifica

```bash
./runtime/bin/python3 -m app --doctor
```

Esito atteso `OK`. In caso di problemi: `data/logs/` e [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Costruire il pacchetto .app

Serve un Mac Apple Silicon con Python 3.12 (per lo script di build):

```bash
bash tools/build_macos_bundle.sh arm64
```

Crea `dist/RVC-Portable-macOS-arm64.zip` con Python 3.12 portabile, dipendenze, asset RVC
3.12, app e firma ad-hoc. In CI lo fa la workflow **macOS Bundle**
(`.github/workflows/macos-bundle.yml`) e allega lo zip alla release pubblicata.

## Aggiornare

```bash
cd ~/Applications/RVC-Portable
git pull
./scripts/linux/setup.sh        # reinstalla/aggiorna le dipendenze nel runtime
```

Per il pacchetto pronto: scarica la versione nuova e ripeti i primi passi (i modelli in
`Modelli/` e i dati vanno copiati a mano).

## Disinstallare

Elimina la cartella di installazione (conserva prima `Modelli/` e `data/config.json`).
Se hai usato la modalità non portatile: `~/Library/Application Support/NLTools/RVC`.

## Problemi comuni

- **Errori "no matching distribution" o wheel mancanti** → stai usando Python diverso da 3.12.
- **La finestra non si apre** → guarda `data/logs/stdout.log`; prova `./scripts/linux/run.sh --console`
  (o `run-console.command` nel pacchetto).
- **Gatekeeper blocca l'app** → clic destro → **Apri**, oppure togli l'attributo con `xattr -dr`.
- **Mac Intel** → il runtime unificato (torch 2.7.1) non supporta macOS x86_64.
