# Installazione — tutte le piattaforme

RVC Portable si installa **da solo** in una cartella a tua scelta: il repository GitHub e gli
archivi sono leggeri (~2 MB di sorgenti), mentre al primo avvio `runtime\prepare_runtime.bat`
o `setup.bat` (Windows) prepara una volta il **runtime Python 3.12 minimo** (~6 GB dopo
l'installazione: RVC 3.12 + TTS + training). Il pacchetto non contiene runtime, pesi né modelli.
Nessun installer amministrativo, nessuna cartella di sistema: tutto vive nella cartella che scegli.

- **Windows** (verificato): [INSTALL-WINDOWS.md](INSTALL-WINDOWS.md)
- **macOS** (Apple Silicon / Intel): [INSTALL-MACOS.md](INSTALL-MACOS.md)
- **Linux** (x86_64): [INSTALL-LINUX.md](INSTALL-LINUX.md)

## Requisiti minimi

| | Windows | macOS | Linux |
|---|---|---|---|
| Sistema | Windows 10/11 64 bit | macOS 12+ | distro 64 bit aggiornata |
| Python | **non richiesto** (`setup.bat` prepara Python 3.12 in `runtime/`) | **3.12** (o `RVC Portable.app` senza Python) | **3.12** |
| Strumenti | — | — | `python3.12-venv` |
| Disco | ~12 GB liberi durante l'installazione (~7 GB dopo) | ~7 GB | ~7 GB |
| GPU | opzionale; NVIDIA CUDA 11.8+ consigliata | opzionale; CPU (MPS non supportato dal motore) | opzionale; NVIDIA CUDA 11.8+ |
| Browser | Edge o Chrome | Safari/Chrome/Edge | Chrome/Chromium |

La conversione funziona **anche su CPU** (più lenta); la GPU è consigliata.

Tutti usano lo stesso **runtime unificato Python 3.12** (RVC 3.12 senza fairseq + TTS +
training). Su macOS c'è anche il **pacchetto pronto** `RVC Portable.app` (Python e librerie
già incorporati, niente Homebrew/Xcode/pkg-config): vedi [INSTALL-MACOS.md](INSTALL-MACOS.md).

## Scegliere la cartella di installazione

L'app è portatile: la cartella in cui metti i file **è** la cartella di installazione.
Scegline una scrivibile dall'utente, per esempio:

- Windows: `D:\App\RVC-Portable` (evita `C:\Program Files`)
- macOS: `~/Applications/RVC-Portable`
- Linux: `~/opt/rvc-portable`

Al primo avvio l'app crea al suo interno `data/` (config, log, stato). I modelli vocali
vanno in `Modelli/`. Non serve alcun permesso di amministratore.

## Windows: installazione in 3 passi

1. **Scarica il progetto**: `git clone https://github.com/Nicotina4ever/rvc-portable.git "D:\App\RVC-Portable"`
   oppure scarica lo ZIP dalla pagina GitHub e scompattalo nella cartella scelta.
2. **Doppio click su `runtime\prepare_runtime.bat`** (menu automatico/CPU/CUDA) oppure su
   `setup.bat`: scarica Python 3.12 portatile, installa i requirements adatti al PC in
   `runtime/` e controlla l'ambiente (la prima volta richiede qualche minuto).
3. **Doppio click su `run.bat`**: si apre la finestra dell'app, senza console.
4. Al primo avvio: **Cloud → Rileva Dropbox → Attiva preset** per il flusso telefono ↔ Dropbox ↔ PC (vedi [ANDROID-BRIDGE.md](ANDROID-BRIDGE.md)).

In alternativa, da terminale:

```bat
cd /d "D:\App\RVC-Portable"
setup.bat
run.bat
```

Se hai già un archivio runtime preconfezionato (opzionale, da creare tu):

```bat
set "RVC_RUNTIME_ZIP=D:\Download\RVC-Portable-runtime-windows-py312-cu118.zip"
setup.bat
```

## macOS e Linux

```bash
git clone https://github.com/Nicotina4ever/rvc-portable.git
cd rvc-portable
chmod +x scripts/linux/*.sh scripts/macos/*.command

./scripts/linux/setup.sh                  # crea runtime/ (venv Python 3.12) e installa il runtime unificato
./scripts/macos/run.command               # macOS: doppio click oppure da terminale
./scripts/linux/run.sh                    # Linux
```

Opzioni utili:

```bash
./scripts/linux/setup.sh --profile cpu       # forza CPU (nessuna GPU)
./scripts/linux/setup.sh --profile cuda118   # Linux con NVIDIA CUDA 11.8
./scripts/linux/setup.sh --profile mps       # macOS: build PyTorch Metal/CPU (RVC gira su CPU)
./scripts/linux/setup.sh --no-training       # salta matplotlib e i pesi training
./scripts/linux/setup.sh --offline wheelhouse/   # installazione da wheel locali
```

## Aggiornare

```bash
cd /percorso/rvc-portable
git pull
```

Se sono cambiati i requisiti, rilancia `runtime\python.exe -B tools\bootstrap.py --install`
(Windows) oppure `./scripts/linux/setup.sh`: il runtime viene riutilizzato se già presente. I tuoi dati in
`data/` e i modelli in `Modelli/` non vengono toccati.

## Disinstallare

1. Chiudi l'app.
2. Elimina la cartella di installazione (opzionale: conserva `Modelli/` e `data/config.json`).

## Verifica e problemi

```bat
runtime\python.exe -m app --doctor
```

```bash
./runtime/bin/python3 -m app --doctor
```

Diagnostica completa: `data/logs/` e [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
