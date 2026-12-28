# Componenti scaricabili

RVC Portable separa il codice dai pesi grandi. Il catalogo è `app/components/catalog.json`:
ogni voce dichiara versione, famiglia, licenza, file, URL, dimensione e SHA-256.

## Pesi per l'addestramento

| Componente | Contenuto | Installazione |
|---|---|---|
| `training-pretrained-v2-48k` | `f0G48k.pth`, `f0D48k.pth`, `G48k.pth`, `D48k.pth` | **opzionale**: lo scarica `setup.bat` (saltato con `--no-training`); per addestrare v2 a 48 kHz con o senza F0 |

## Motori TTS e QA (catalogo 1.5.1)

| Componente | Contenuto | Percorso |
|---|---|---|
| `qwen3-tts-base-1.7b` | Qwen3-TTS 1.7B Base (clonazione e continuità) | `models/qwen3-tts/Qwen3-TTS-12Hz-1.7B-Base` |
| `qwen3-tts-customvoice-1.7b` | Qwen3-TTS 1.7B CustomVoice (voci pronte e istruzioni) | `models/qwen3-tts/Qwen3-TTS-12Hz-1.7B-CustomVoice` |
| `qwen3-tts-voicedesign-1.7b` | Qwen3-TTS 1.7B VoiceDesign (voce da descrizione) | `models/qwen3-tts/Qwen3-TTS-12Hz-1.7B-VoiceDesign` |
| `chatterbox-multilingual` | Chatterbox Multilingual (clonazione, tag, 23 lingue) | `models/chatterbox/multilingual` |
| `audio8-realistic-air` | Audio8 Realistic-Air 0.6B (clonazione, 44,1 kHz) | `models/audio8/Realistic-Air-0.6B` |
| `lfm3-audio-2b-q8` | LFM3-Audio-2B Q8_0 + mmproj (QA ASR e motore TTS LFM) | `models/lfm3-audio-2b` |
| `llama-runtime-win-x64` | `runtime/llama/` (llama-cli, llama-tts) | `runtime/llama` |

I primi cinque pesano in tutto circa 19 GB; LFM e il runtime llama servono anche al QA.
Dettagli, licenze e stato dei test: [MOTORI-TTS.md](MOTORI-TTS.md).

Tutti i motori girano nel **runtime unificato** Python 3.12 (torch 2.7.1, transformers
4.57.3) in `runtime/`, escluso da Git: su Windows lo prepara `setup.bat`, su macOS/Linux
`tools/bootstrap.py` e su macOS il bundle pronto `RVC Portable.app`. Senza runtime i motori
restano visibili ma disattivati.

I file stanno in `models/training/<famiglia>/`, con un marcatore in
`models/.components/`. Archivi e file parziali in `models/.downloads/`; temporanei dell'app in
`data/tmp/` e di `setup.bat` in `.tmp/setup/` (tutto dentro la cartella di installazione). Il download verifica dimensione e SHA-256; un file
corrotto non viene mai spostato nella cartella finale.

`setup.bat` installa il pacchetto predefinito; per un archivio locale:

```bat
set RVC_TRAINING_PACK=K:\percorso\RVC-Portable-training-pretrained-v2-48k.zip
setup.bat
```

Da riga di comando:

```bat
runtime\python.exe -B tools\install_components.py --list
runtime\python.exe -B tools\install_components.py --component training-pretrained-v2-48k
runtime\python.exe -B tools\install_components.py --remove training-pretrained-v2-48k
```

## In RVC Portable

Su un'installazione nuova i modelli TTS/QA sono tutti da scaricare (nessuno è incluso nel
runtime): per LFM3 scarica anche `llama-runtime-win-x64`.

Nella vista **Spazio e manutenzione** ogni componente del catalogo mostra stato, dimensione
e i pulsanti **Scarica**/**Rimuovi** (API `/api/components`); la vista **Addestramento** e la
vista **Voce** offrono gli stessi pulsanti per i rispettivi modelli. I modelli si possono
scaricare e rimuovere singolarmente in qualsiasi momento (se non ci sono job/training attivi);
la rimozione libera lo spazio dei file elencati nel marcatore e non tocca i modelli in `Modelli/`.
Gli asset base RVC 3.12 (HuBERT/RMVPE) sono invece scaricati automaticamente in
`models/rvc312-base` dal bootstrap o al primo uso.

## Licenze

I pesi derivano da RVC1006Nvidia (MIT). Prima di pubblicare un pacchetto verificare la
fonte upstream e mantenere le attribuzioni. Il codice applicativo resta nei sorgenti;
runtime e modelli TTS saranno componenti separati nelle fasi successive.

## Spazio e manutenzione

In Configurazione il pannello **Spazio e manutenzione** elenca temporanei, cache download e cache
dei job chiusi con la dimensione e il pulsante di pulizia. I modelli in `models/` e i modelli RVC
in `Modelli/` non vengono toccati. I download riusciti eliminano l'archivio temporaneo.
