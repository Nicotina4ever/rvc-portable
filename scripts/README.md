# Script di avvio e manutenzione

Nella cartella principale restano solo i due file che servono per l'avvio normale su
Windows:

- `run.bat` — avvia l'app in modalità GUI senza finestra console;
- `setup.bat` — prepara o verifica il runtime Windows (lo chiama anche `run.bat` se manca).

Tutti gli altri script sono divisi per sistema in questa cartella. Gli script Unix
calcolano da soli la radice del progetto, quindi puoi lanciarli da qualsiasi posizione.

## Windows

| File | A cosa serve |
|---|---|
| `run.bat` (radice) | Avvio normale dell'app (GUI), senza console. |
| `setup.bat` (radice) | Scarica Python 3.12 portatile e installa i requirements in base all'hardware; verifica l'ambiente. |
| `runtime\prepare_runtime.bat` | Menu interattivo: automatico, CPU, CUDA 11.8 o CUDA 12.8. Creato da `setup.bat` dentro `runtime\`. |
| `scripts\windows\run-console.bat` | Avvio con console e log a video, solo per debug. |
| `scripts\windows\PUBBLICA.bat` | Strumento del maintainer: commit e push del progetto PC. |
| `scripts\windows\PUBBLICA-TUTTO.bat` | Strumento del maintainer: pubblica PC e Android (`android\` accanto a rvc-portable, oppure `RVC_DROID_DIR`). |

Esempi:

```bat
cd /d "D:\App\RVC-Portable"
run.bat
```

```bat
setup.bat --profile auto
setup.bat --with-training
setup.bat --with-models
```

Opzioni principali di `setup.bat` / `runtime\prepare_runtime.bat`:

- `--profile auto` (default): NVIDIA RTX 40 e precedenti → CUDA 11.8; RTX 50/Hopper
  (compute capability ≥ 9) → CUDA 12.8; senza NVIDIA/AMD/Intel/NPU → CPU;
- `--profile cpu`, `--profile cuda118`, `--profile cuda128`: scelta manuale;
- `--with-training`: scarica i pesi base del training (~400 MB, solo se servono);
- `--with-models`: scarica Qwen3-TTS Base, LFM3 e runtime llama (~7 GB, solo se servono);
- `--no-training`: salta `requirements/training.txt` (matplotlib).

I comandi di pubblicazione sono per il maintainer; per l'uso normale dell'app non servono.

## Linux

| File | A cosa serve |
|---|---|
| `scripts/linux/setup.sh` | Crea/aggiorna il runtime unificato Python 3.12 (venv) e verifica l'ambiente. |
| `scripts/linux/run.sh` | Avvia l'app; `--headless --console` per il solo server. |
| `scripts/linux/setup-tts.sh` | Script sperimentale: installa Qwen TTS e prova a compilare llama.cpp in `runtime/llama`. Normalmente non serve. |

```bash
cd ~/opt/rvc-portable
chmod +x scripts/linux/setup.sh scripts/linux/run.sh scripts/linux/setup-tts.sh
./scripts/linux/setup.sh --profile cuda118   # oppure cpu / auto
./scripts/linux/run.sh
```

## macOS

Le scorciatoie per il doppio click nel Finder sono in `scripts/macos/`; usano gli stessi
script Unix di `scripts/linux/`.

| File | A cosa serve |
|---|---|
| `scripts/macos/setup.command` | Doppio click: prepara/verifica il runtime (chiama `scripts/linux/setup.sh`). |
| `scripts/macos/run.command` | Doppio click: avvia l'app (chiama `scripts/linux/run.sh`). |

```bash
cd ~/Applications/RVC-Portable
chmod +x scripts/linux/setup.sh scripts/linux/run.sh scripts/linux/setup-tts.sh \
         scripts/macos/setup.command scripts/macos/run.command
./scripts/macos/setup.command
./scripts/macos/run.command
```

In alternativa, dal Terminale:

```bash
./scripts/linux/setup.sh
./scripts/linux/run.sh
```

Se usi il pacchetto pronto `RVC Portable.app` (release macOS arm64), non servono questi
script: apri l'app. Il runtime è già incluso.

## Note

- I launcher `.command` e gli script `.sh` sono per Linux/macOS: su Windows non funzionano.
- Su Windows l'avvio normale è solo `run.bat`; se qualcosa non parte, usa
  `scripts\windows\run-console.bat` per leggere il log.
- Il download di modelli e pesi è sempre su richiesta: di default l'installazione resta
  minima e non scarica i modelli TTS né i pesi training.
- `setup.bat` / `scripts/linux/setup.sh` usano `tools/bootstrap.py --install`; per
  aggiornare le dipendenze di un runtime esistente puoi chiamarlo direttamente.
