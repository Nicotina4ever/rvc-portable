# Installazione — Windows 10/11 (x64)

## Requisiti

| Voce | Minimo | Consigliato |
|---|---|---|
| Sistema | Windows 10 64 bit (1803+) | Windows 11 |
| RAM | 8 GB | 16 GB |
| Disco | 14 GB liberi (download + runtime) | 18 GB |
| GPU | — (CPU funziona) | NVIDIA con driver CUDA 11.8+ (≥ 520) |
| Browser | Edge (preinstallato) | Edge o Chrome aggiornati |
| Python | **non richiesto** | — |

## Cosa fa `setup.bat`

`setup.bat` prepara nella cartella del progetto un **runtime unificato Python 3.12**
con tutto incluso: motore RVC 3.12 (senza fairseq), TTS Qwen3/Chatterbox/Audio8/LFM,
QA e training. Tutto resta nella cartella di download: niente Python di sistema, niente
`AppData`, niente permessi di amministratore.

1. **analizza il sistema**: se trova NVIDIA (`nvidia-smi`) usa CUDA 11.8, oppure CUDA 12.8 su Blackwell/Hopper
   (RTX 50+, compute capability ≥ 9); altrimenti usa il profilo CPU (AMD/Intel/NPU non hanno un backend RVC dedicato e ricadono su CPU). Un driver
   CUDA 13 è compatibile con il runtime cu118;
2. scarica Python 3.12 portatile (python-build-standalone, ~40 MB) in `.tmp\setup\` e lo
   estrae in `runtime\`, oppure usa il runtime CUDA già pronto nella release;
3. installa `requirements\base.txt` + `runtime.txt` + `extras.txt` (e `training.txt` con
   matplotlib, salvo `--no-training`): torch 2.7.1 CUDA 11.8 o CPU, transformers
   4.57.3, RVC 3.12, TTS;
4. scarica gli asset RVC 3.12 (HuBERT/RMVPE, ~370 MB) in `models\rvc312-base\`;
5. scarica i pesi base del training (v2 48 kHz) in `models\training\` (saltato con `--no-training`);
6. scarica i modelli TTS/QA di base **Qwen3-TTS Base + LFM3 + runtime llama** (~7 GB), salvo
   `--no-models`; Chatterbox, Audio8, CustomVoice e VoiceDesign restano scaricabili a richiesta;
7. verifica l'ambiente e lancia la diagnostica.

Chi preferisce può usare un archivio runtime già pronto (vedi *Installazione offline*).

Con `setup.bat` i modelli TTS/QA di base (Qwen3-TTS Base, LFM3 e runtime llama) vengono
scaricati automaticamente; `--no-models` salta questo passo. Gli altri motori (Chatterbox,
Audio8, Qwen CustomVoice/VoiceDesign) si scaricano e si rimuovono da **Spazio e manutenzione**
o dai pulsanti della vista Voce. I pesi training sono scaricati salvo `--no-training`.

## Installazione in 3 passi

Scegli una cartella **scrivibile** (es. `D:\App\RVC-Portable`); evita `C:\Program Files`.

1. **Scarica il progetto** in quella cartella:
   - con git: `git clone https://github.com/Nicotina4ever/rvc-portable.git "D:\App\RVC-Portable"`
   - oppure scarica lo ZIP dalla pagina GitHub (Code → Download ZIP) e scompattalo lì.
2. **Doppio click su `run.bat`**: parte l'app; se il runtime manca avvia da solo `setup.bat`,
   rileva CPU/GPU e scarica runtime + asset RVC + modelli TTS/QA di base. La prima volta
   richiede qualche minuto (dipende dalla connessione).
3. Le volte successive `run.bat` apre direttamente l'app, senza finestra CMD.

Da terminale:

```bat
cd /d "D:\App\RVC-Portable"
setup.bat
run.bat
```

### Profili runtime e training opzionale

```bat
setup.bat --profile cpu                :: solo CPU (torch CPU, download ridotto)
setup.bat --profile cuda118            :: NVIDIA CUDA 11.8 (RTX 40 e precedenti)
setup.bat --profile cuda128            :: NVIDIA CUDA 12.8 (RTX 50 / Blackwell / Hopper)
setup.bat --profile cpu --no-training  :: CPU + niente matplotlib/pesi training
```

Su un runtime già installato, `setup.bat --profile cpu` (o `cuda118`) cambia la variante
di torch; `--no-training` salta l'installazione dei pacchetti/pesi training; `--no-models`
salta il download dei modelli TTS/QA. Il profilo `cpu` funziona per conversione e TTS;
l'addestramento richiede una GPU NVIDIA con CUDA. Senza `--profile`, `auto` rileva NVIDIA
(`nvidia-smi`) e sceglie CUDA 12.8 per compute capability ≥ 9 (RTX 50/Hopper), CUDA 11.8 per le altre NVIDIA, CPU se non c'è NVIDIA.
Per ripristinare il training in un secondo momento: `runtime\python.exe -B tools\bootstrap.py --install`
(senza `--no-training`).

### Configurazione iniziale nell'app

Per il flusso telefono **Android** ↔ Dropbox ↔ PC: tab **Cloud** → **Rileva Dropbox** → **Attiva preset** (crea AudioIn/AudioOut, modelli.txt e config condiviso).

Per l'uso locale:

1. Tab **Configurazione**: imposta cartella input, output, modello `.pth` e indice `.index`.
2. Premi **Salva**.
3. Tab **Monitor**: **Avvia monitoraggio**.
4. Metti un file audio nella cartella input (o trascinalo nella Dashboard).

I modelli vanno in `Modelli/` (puoi anche puntare a un'altra cartella dalla UI).

## Installazione offline o con archivio locale

- Con un runtime già preparato (`RVC-Portable-runtime-windows-py312-cu118.zip`, creato con
  `runtime\python.exe -B tools\build_runtime_asset.py --repo Nicotina4ever/rvc-portable`):

  ```bat
  set "RVC_RUNTIME_ZIP=D:\Download\RVC-Portable-runtime-windows-py312-cu118.zip"
  setup.bat
  ```

- `setup.bat` riconosce anche `RVC_RUNTIME_URL`, `RVC_RUNTIME_SHA256`, `RVC_PYTHON_URL`
  (archivio Python alternativo), `RVC_PROFILE` (`cpu` per torch CPU, `auto` = CUDA 11.8)
  e `RVC_NO_TRAINING=1`.

## Verifica

```bat
runtime\python.exe -m app --doctor
```

Esito atteso `OK`: *Interprete del motore* (Python 3.12), *PyTorch* (2.7), *Motore RVC 3.12*,
*Pesi base*, *Percorsi*, *Interfaccia web*; *CUDA* se hai una GPU NVIDIA.

## Aggiornare

```bat
cd /d "D:\App\RVC-Portable"
git pull
runtime\python.exe -B tools\bootstrap.py --install
```

Se `setup.bat` trova `runtime\` già presente esegue solo la verifica: per aggiornare le
dipendenze usa il comando `bootstrap.py --install` qui sopra (reinstalla i requirements nel
runtime esistente); `setup.bat --profile ...` o `--no-training` aggiornano il profilo anche
se il runtime esiste. `data/` e `Modelli/` non vengono toccati.

## Debug

| Comando | Uso |
|---|---|
| `run.bat` | avvio normale senza console |
| `run-console.bat` | avvio con log a video (debug) |
| `runtime\python.exe -m app --doctor --doctor-json` | diagnostica in JSON |
| `runtime\python.exe -m app --headless --console` | solo server, stampa l'URL |
| `tools\bootstrap.py --check` | verifica rapida dell'ambiente |

Log: `data\logs\app.log`, `engine.log`, `stdout.log`, `fatal.log`.

## Sviluppo

```bat
:: strumenti di sviluppo nel runtime
runtime\python.exe -B tools\bootstrap.py --dev

:: test e lint
runtime\python.exe -B tools\dev.py test
runtime\python.exe -B tools\dev.py lint
```

## Disinstallazione

1. Chiudi l'app (finestra o pulsante Esci).
2. Elimina la cartella di installazione.
3. Se hai usato la modalità non portatile: elimina anche `%LOCALAPPDATA%\NLTools\RVC`.

I modelli in `Modelli/` sono tuoi: spostali prima di eliminare la cartella.

## Problemi comuni

Vedi [TROUBLESHOOTING.md](TROUBLESHOOTING.md). In sintesi:

- **`setup.bat` si chiude subito** → esegui da Esplora file e leggi il messaggio; controlla la
  connessione (servono ~4 GB di download) e che Windows 10 sia almeno 1803 (`tar.exe`).
- **Download interrotto** → rilancia `setup.bat`: riparte dal runtime mancante.
- **"Motore non disponibile"** → runtime incompleto: `runtime\python.exe -B tools\bootstrap.py --check`.
- **Nessuna finestra si apre** → guarda `data\logs\stdout.log` e `fatal.log`; prova `run-console.bat`.
- **CUDA non rilevata** → aggiorna i driver NVIDIA; l'app funziona comunque su CPU.
- **SmartScreen/antivirus** → l'app non è firmata: consenti l'esecuzione della cartella.
