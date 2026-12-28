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

## Cosa fa `setup.bat` / `runtime\prepare_runtime.bat`

Il pacchetto è **leggero** (~2 MB): non contiene runtime, pesi né modelli. Lo script prepara
in `runtime\` un **runtime Python 3.12 minimo** e installa solo i requirements adatti al PC.
Tutto resta nella cartella del progetto: niente Python di sistema, niente `AppData`, niente
permessi di amministratore. Il runtime completo occuperà ~6 GB dopo l'installazione.

Nella cartella principale restano solo `run.bat` e `setup.bat`. Gli script di debug e
manutenzione sono in `scripts\windows\` (vedi [scripts/README.md](../scripts/README.md)).

1. **analizza il sistema**: se trova NVIDIA (`nvidia-smi`) usa CUDA 11.8, oppure CUDA 12.8 su Blackwell/Hopper
   (RTX 50+, compute capability ≥ 9); altrimenti usa il profilo CPU (AMD/Intel/NPU non hanno un backend RVC dedicato e ricadono su CPU). Un driver
   CUDA 13 è compatibile con il runtime cu118;
2. scarica Python 3.12 portatile (python-build-standalone, ~40 MB) in `.tmp\setup\` e lo
   estrae in `runtime\` (aggiungendolo a `runtime\prepare_runtime.bat`);
3. installa `requirements\base.txt` + `runtime.txt` + `extras.txt` (e `training.txt` con
   matplotlib, salvo `--no-training`): torch 2.7.1 CUDA 11.8 o CPU, transformers
   4.57.3, RVC 3.12, TTS;
4. scarica gli asset RVC 3.12 (HuBERT/RMVPE, ~350 MB) in `models\rvc312-base\`;
5. verifica l'ambiente e lancia la diagnostica.

**Non vengono scaricati di default** i pesi del training (~400 MB) e i modelli TTS/QA
(~7 GB): scegli `--with-training` e `--with-models` quando servono, oppure scaricali dalla UI
(**Spazio e manutenzione** o pulsanti della vista Voce). `--no-training` salta anche
`requirements\training.txt` (matplotlib). Ciò che serve alla conversione RVC è già compreso.

## Installazione in 3 passi

Scegli una cartella **scrivibile** (es. `D:\App\RVC-Portable`); evita `C:\Program Files`.

1. **Scarica il progetto** in quella cartella:
   - con git: `git clone https://github.com/Nicotina4ever/rvc-portable.git "D:\App\RVC-Portable"`
   - oppure scarica lo ZIP dalla pagina GitHub (Code → Download ZIP) e scompattalo lì.
2. **Prepara il runtime**: doppio click su `runtime\prepare_runtime.bat` (menu: automatico,
   CPU, CUDA 11.8, CUDA 12.8) oppure direttamente su `setup.bat`/`run.bat`. `run.bat` avvia
   da solo `setup.bat` se il runtime non è pronto. Scarica Python 3.12 portatile e i
   requirements: la prima volta richiede qualche minuto (dipende dalla connessione).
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
setup.bat --with-training              :: aggiunge i pesi training v2 48 kHz (~400 MB)
setup.bat --with-models                :: aggiunge Qwen3-TTS Base + LFM3 + llama (~7 GB)
setup.bat --profile cpu --no-training  :: CPU + niente matplotlib (requirements training)
```

Su un runtime già installato, `setup.bat --profile cpu` (o `cuda118`/`cuda128`) aggiorna la
variante di torch; `--with-training` installa anche i pesi training (e i requirements del
training se mancavano); `--with-models` scarica i modelli TTS/QA; `--no-training` salta
matplotlib. Il profilo `cpu` funziona per conversione e TTS; l'addestramento richiede una
GPU NVIDIA con CUDA. Senza `--profile`, `auto` rileva NVIDIA (`nvidia-smi`) e sceglie CUDA
12.8 per compute capability ≥ 9 (RTX 50/Hopper), CUDA 11.8 per le altre NVIDIA, CPU se non
c'è NVIDIA. Per aggiornare le dipendenze in un secondo momento:
`runtime\python.exe -B tools\bootstrap.py --install`.

### Configurazione iniziale nell'app

Per il flusso telefono **Android** ↔ Dropbox ↔ PC: tab **Cloud** → **Rileva Dropbox** → **Attiva preset** (crea AudioIn/AudioOut, modelli.txt e config condiviso).

Per l'uso locale:

1. Tab **Configurazione**: imposta cartella input, output, modello `.pth` e indice `.index`.
2. Premi **Salva**.
3. Tab **Monitor**: **Avvia monitoraggio**.
4. Metti un file audio nella cartella input (o trascinalo nella Dashboard).

I modelli vanno in `Modelli/` (puoi anche puntare a un'altra cartella dalla UI).

## Installazione offline o con archivio locale (opzionale)

Gli archivi pubblicati non includono un runtime preconfezionato. Se ne hai creato uno tuo
(`runtime\python.exe -B tools\build_runtime_asset.py --repo Nicotina4ever/rvc-portable`):

  ```bat
  set "RVC_RUNTIME_ZIP=D:\Download\RVC-Portable-runtime-windows-py312-cu118.zip"
  setup.bat
  ```

- `setup.bat` riconosce anche `RVC_RUNTIME_URL`, `RVC_RUNTIME_SHA256`, `RVC_PYTHON_URL`
  (archivio Python alternativo), `RVC_PROFILE` (`cpu`/`cuda118`/`cuda128`/`auto`) e
  `RVC_NO_TRAINING=1`.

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

Se `setup.bat` trova `runtime\` già pronto esegue solo la verifica: per aggiornare le
dipendenze usa il comando `bootstrap.py --install` qui sopra (reinstalla i requirements nel
runtime esistente); `setup.bat --profile ...` o `--with-training` aggiornano il profilo anche
se il runtime esiste. `data/` e `Modelli/` non vengono toccati.

## Debug

| Comando | Uso |
|---|---|
| `run.bat` | avvio normale senza console |
| `scripts\windows\run-console.bat` | avvio con log a video (debug) |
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
- **Nessuna finestra si apre** → guarda `data\logs\stdout.log` e `fatal.log`; prova `scripts\windows\run-console.bat`.
- **CUDA non rilevata** → aggiorna i driver NVIDIA; l'app funziona comunque su CPU.
- **SmartScreen/antivirus** → l'app non è firmata: consenti l'esecuzione della cartella.
