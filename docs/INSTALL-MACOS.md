# Installazione — macOS 12+ (Apple Silicon / Intel)

## Pacchetto pronto (RVC Portable.app)

Il modo più semplice è usare l'app già completa: `RVC-Portable-macOS-arm64.zip` per i Mac
Apple Silicon (M1/M2/M3/M4) e `RVC-Portable-macOS-x86_64.zip` per i Mac Intel. Si scarica
dalla pagina delle Release, oppure dagli artefatti della workflow **macOS Bundle** in
GitHub Actions.

Dentro c'è `RVC Portable.app` con:

- Python 3.10 portabile (nessuna installazione di sistema);
- tutte le librerie Python di backend e motore RVC (torch, torchaudio, fairseq,
  rvc-python, PyAV 12, faiss, librosa, ...);
- UI web, lingue e documentazione. Niente Homebrew, Xcode, pkg-config o ffmpeg.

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

- Il pacchetto non include i modelli vocali `.pth`/`.index`: si copiano in `Modelli/` o in
  una cartella scelta da Configurazione.
- La conversione su Mac va in CPU o MPS (sperimentale). Su Apple Silicon è più lenta che su
  una GPU NVIDIA.
- La parte TTS (vista Voce) resta sperimentale su macOS e non è inclusa nel pacchetto
  pronto. Per provarla dal sorgente: `./setup-tts.sh`.

## Installazione manuale dal sorgente

Serve solo Python **3.10** (esatto) e gli Xcode Command Line Tools. Non servono Homebrew,
pkg-config né ffmpeg: `av` e `soundfile` arrivano come wheel e solo `fairseq`/`pyworld`
compilano con il compilatore di sistema.

| Voce | Note |
|---|---|
| macOS | 12 Monterey o superiore (consigliato 13+) |
| Python | **3.10** da python.org o Homebrew (`brew install python@3.10`) |
| Xcode Command Line Tools | `xcode-select --install` (serve a compilare `fairseq` e `pyworld`) |
| Disco | ~7 GB liberi (runtime venv + spazio lavoro) |
| Modelli `.pth` | a parte, in `Modelli/` |

```bash
git clone https://github.com/Nicotina4ever/rvc-portable.git ~/Applications/RVC-Portable
cd ~/Applications/RVC-Portable
chmod +x setup.sh run.sh run.command setup.command
./setup.sh
```

`setup.sh` chiama `tools/bootstrap.py --install`:

1. controlla Python 3.10 e gli Xcode Command Line Tools;
2. crea `runtime/` come virtualenv Python 3.10;
3. installa `pip<24.1`, `wheel`, `setuptools<70` e `cython>=3`;
4. installa `requirements/base.txt` e `requirements/engine-posix.txt` (le compilazioni di
   `fairseq` e `pyworld` usano il numpy/Cython del venv, senza isolamento);
5. scarica i pesi base `hubert_base.pt` e `rmvpe.pt` (~350 MB, una volta sola);
6. verifica import e motore.

Opzioni:

```bash
./setup.sh --profile cpu      # forza CPU (torch CPU)
./setup.sh --profile mps      # Apple Silicon (sperimentale per RVC)
./setup.sh --profile cuda118  # eGPU NVIDIA (raro su Mac)
./setup.sh --offline wheelhouse/   # installazione offline da wheel locali
```

## Avvio (dal sorgente)

```bash
./run.command      # doppio click nel Finder oppure da terminale
./run.sh           # equivalente da terminale
```

- Si apre una finestra app dedicata se Chrome/Chromium/Edge è installato, altrimenti il
  browser predefinito.
- Modalità server: `./run.sh --headless --console` (stampa l'URL con il token).

## Configurazione iniziale

Per il flusso telefono **Android** ↔ Dropbox ↔ PC: tab **Cloud** → **Rileva Dropbox** → **Attiva preset**.

Per l'uso locale:

1. Tab **Configurazione**: cartella input, output, modello `.pth` e indice.
2. **Salva** → tab **Monitor** → **Avvia monitoraggio**.
3. Metti un file audio nella cartella input.

MPS è **sperimentale** con RVC: se la conversione fallisce o è instabile, imposta device `cpu`
nelle Avanzate (più lento ma affidabile).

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

Serve un Mac con Xcode Command Line Tools:

```bash
bash tools/build_macos_bundle.sh            # architettura del Mac (arm64 o x86_64)
bash tools/build_macos_bundle.sh arm64      # build su runner Apple Silicon
```

Crea `dist/RVC-Portable-macOS-<arch>.zip` con Python portabile, dipendenze, app e firma
ad-hoc. In CI lo fa la workflow **macOS Bundle** (`.github/workflows/macos-bundle.yml`) e
allega lo zip alla release pubblicata.

## Aggiornare

```bash
cd ~/Applications/RVC-Portable
git pull
./setup.sh        # solo se i requisiti sono cambiati
```

Per il pacchetto pronto: scarica la versione nuova e ripeti i primi passi (i modelli in
`Modelli/` e i dati vanno copiati a mano).

## Disinstallare

Elimina la cartella di installazione (conserva prima `Modelli/` e `data/config.json`).
Se hai usato la modalità non portatile: `~/Library/Application Support/NLTools/RVC`.

## Problemi comuni

- **`fairseq` o `pyworld` non compilano** → mancano gli Xcode Command Line Tools:
  `xcode-select --install`.
- **Errori su numpy/numba o "no matching distribution"** → stai usando Python 3.11 o 3.12:
  serve Python 3.10 esatto. Con l'app pronta non serve alcun Python di sistema.
- **Prima servivano Homebrew, pkg-config o ffmpeg** → non più: `av==12.3.0` e
  `soundfile==0.13.1` arrivano come wheel pronte.
- **La finestra non si apre** → guarda `data/logs/stdout.log`; prova `./run.sh --console`
  (o `run-console.command` nel pacchetto).
- **Gatekeeper blocca l'app** → clic destro → **Apri**, oppure togli l'attributo con `xattr -dr`.
