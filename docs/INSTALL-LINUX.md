# Installazione — Linux (x86_64)

## Requisiti (Debian/Ubuntu)

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv git
```

Per CUDA: driver NVIDIA proprietari installati (CUDA 11.8 compatibile) e `nvidia-smi` funzionante.
Nessun compilatore richiesto: tutte le dipendenze hanno wheel (`sox` e `jaconv` sono sdist
Python puri).

## Installazione

Scegli una cartella scrivibile, ad esempio `~/opt/rvc-portable`:

```bash
git clone https://github.com/Nicotina4ever/rvc-portable.git ~/opt/rvc-portable
cd ~/opt/rvc-portable
chmod +x scripts/linux/*.sh
./scripts/linux/setup.sh --profile cuda118    # oppure --profile cpu / auto
```

Il bootstrap crea `runtime/` (venv Python 3.12) con il **runtime unificato**: installa
`requirements/base.txt`, `runtime.txt`, `extras.txt` e `training.txt` (matplotlib; salta con
`--no-training`): torch 2.7.1, transformers 4.57.3, RVC 3.12 senza
fairseq, TTS Qwen3/Chatterbox/Audio8; scarica gli asset RVC 3.12
(HuBERT/RMVPE) in `models/rvc312-base` e verifica il motore.

Opzioni:

```bash
./scripts/linux/setup.sh --profile cpu           # nessuna GPU (torch CPU)
./scripts/linux/setup.sh --profile cuda118       # NVIDIA CUDA 11.8
./scripts/linux/setup.sh --profile auto          # PyPI (CUDA 12 per torch)
./scripts/linux/setup.sh --profile cpu --no-training  # niente matplotlib/pesi training
./scripts/linux/setup.sh --offline wheelhouse/   # installazione da wheel locali
```

## Avvio

```bash
./scripts/linux/run.sh
```

- Se Chrome/Chromium/Edge è presente si apre una finestra app dedicata; altrimenti il browser
  predefinito.
- Modalità server (no browser): `./scripts/linux/run.sh --headless --console` — stampa l'URL con il token.

## Configurazione iniziale

Per il flusso telefono **Android** ↔ Dropbox ↔ PC: tab **Cloud** → **Rileva Dropbox** → **Attiva preset**.

Per l'uso locale:

1. Tab **Configurazione**: cartella input, output, modello `.pth` e indice.
2. **Salva** → tab **Monitor** → **Avvia monitoraggio**.
3. Metti un file audio nella cartella input.

## Addestramento e REAPER

- **Addestramento**: tab **Addestramento** (richiede GPU NVIDIA; con `--profile cpu` il training
  è possibile ma molto lento). Dettagli: [TRAINING.md](TRAINING.md).
- **REAPER**: `Reaper/RVC_Portable.lua` + `Reaper/RVC_Portable_Settings.lua`. Nel dialog indica
  Python `~/opt/rvc-portable/runtime/bin/python3` e helper `~/opt/rvc-portable/tools/reaper_helper.py`.
  Dettagli: [../Reaper/README.md](../Reaper/README.md).

## Verifica

```bash
./runtime/bin/python3 -m app --doctor
./scripts/linux/run.sh --headless --console &
# poi: curl http://127.0.0.1:<porta>/api/health
```

Esito atteso `OK`: Python 3.12, torch 2.7, Motore RVC 3.12, Pesi base, Percorsi, UI.

## Aggiornare

```bash
cd ~/opt/rvc-portable
git pull
./scripts/linux/setup.sh        # reinstalla/aggiorna le dipendenze nel runtime
```

## Disinstallare

Elimina la cartella di installazione (conserva prima `Modelli/` e `data/config.json`).
Se hai usato la modalità non portatile: `~/.local/share/NLTools/RVC`.

## Problemi comuni

- **Errori "no matching distribution" o wheel mancanti** → stai usando Python diverso da 3.12.
- **CUDA non rilevata** → controlla `nvidia-smi` e i driver; usa `--profile cpu` nel frattempo.
- **Manca un browser** → `./scripts/linux/run.sh --browser none` e apri l'URL stampato.
- **Wayland/PipeWire** → se la finestra app non parte, usa il browser predefinito
  (`--browser default`).
