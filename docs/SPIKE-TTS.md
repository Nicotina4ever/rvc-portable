# Spike TTS e QA (27/12/2026)

Misure reali sulla macchina di sviluppo: RTX 4060 Ti 8 GB, driver NVIDIA, Windows.
I pesi e gli output sono nella cartella del progetto (`models/`, `data/tmp/spike/`).

## Qwen3-TTS 1.7B Base (clonazione e continuita)

- Modello: `models/qwen3-tts/Qwen3-TTS-12Hz-1.7B-Base` (4,3 GB).
- Ambiente di prova: Python 3.11.9, torch 2.4.1+cu121, transformers 4.57.3, qwen-tts.
- Caricamento: **12,26 s**; sintesi di 4,64 s di audio italiano: **20,45 s**; picco VRAM
  **4185 MB**; unload verificato.
- Riferimento: campione pulito del dataset con `x_vector_only_mode` (trascrizione vuota).
  In produzione Base richiede audio + trascrizione; il worker supporta entrambi.

## Qwen3-TTS 1.7B CustomVoice (istruzioni di stile)

- Modello: `models/qwen3-tts/Qwen3-TTS-12Hz-1.7B-CustomVoice` (4,3 GB).
- Caricamento: **3,25 s**; sintesi di 4,40 s: **6,16 s**; picco VRAM **4123 MB**.
- `instruct` italiano applicato; output 24 kHz mono.

## LFM3-Audio-2B (QA ASR)

- Modello: `LFM3-Audio-2B-Q8_0.gguf` (2,0 GB) + `mmproj-LFM3-Audio-2B-Q8_0.gguf` (0,3 GB),
  scaricato in `models/lfm3-audio-2b/` dalla repo Hugging Face (licenza `lfm1.0`).
- llama.cpp locale: build 12977; comando `llama-cli --audio <wav> -sys "Perform ASR in Italian." -p "<__media__>" --temp 0`.
- Trascrizione del WAV generato da Qwen CustomVoice corretta:
  «Buongiorno, questa è una prova di voce italiana per il nostro spot.»
- Il modello locale `LFM3-Omni-2B` non c'entra: si usa LFM3-Audio-2B.

## Conseguenze tecniche

- Qwen e RVC vanno usati in sequenza: il TTS sale a ~4,2 GB, RVC dopo l'unload.
- Il QA LFM puo' girare dopo aver scaricato il modello TTS; il costo per chunk va misurato
  nella fase 3.
- Runtime TTS separato (Python 3.11/3.12 + qwen-tts) da impacchettare; il runtime 3.9 di
  RVC non viene toccato.
- Nessuna cache utente: modello, output e temporanei restano in `models/` e `data/tmp/`.
