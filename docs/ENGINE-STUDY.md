# Studio motori TTS — conclusioni (20/12/2026)

> Documento storico: dalla 3.5.0 tutti i motori usano il **runtime unificato Python 3.12**
> (`runtime/`), senza runtime laterali né overlay `cbdeps`.

Fonti studiate in locale (poi rimosse per spazio; sorgenti MIT su GitHub):
- `github.com/timoncool/speech-studio` (MIT, Rust/C++ nativo, sei motori, MCP locale e API OpenAI-compatibile; solo riferimento, nessuna dipendenza runtime).
- `github.com/timoncool/dub-studio` (MIT; drama-rs con esperti in RAM; audio.cpp/Higgs).
- `github.com/debpalash/VoiceStudio` (AGPL; solo idee, nessun codice copiato).

Benchmark dichiarati Speech Studio (RTX 4090):
| Motore | Download | VRAM picco | Velocità | Device |
|---|---:|---:|---:|---|
| Qwen3-TTS 1.7B | 2,2 GB | 3,1 GB | 12x | CUDA/Vulkan/CPU/Metal |
| Higgs Audio v3 | 5,3 GB | ~7 GB | 3,4x | CUDA/Vulkan/CPU/Metal |
| Fish Audio Drama 3 | 21,4 GB | intero 21,9 GB; da 6 GB con 18 GB esperti in RAM e 32 GB RAM | 7,0x | solo CUDA 13 |
| Audio8 TTS | 1,5 GB | 2,0 GB | 5,8x | CUDA/Vulkan/CPU/Metal |
| Supertonic 3 | 0,1 GB | 1,0 GB | 168x | CUDA/Vulkan/CPU/Metal |

Scelte da verificare in italiano→italiano:
- Profilo A (8 GB VRAM/32 GB RAM): default Qwen3-TTS 1.7B (verificato in italiano) + RVC; candidati Higgs Audio v3 (emozioni/tag) e Drama 3 solo opzione massima qualità (21 GB disco, 32 GB RAM).
- Profilo B (CPU): Qwen3-TTS 1.7B CPU come base; candidato Audio8 TTS (23 lingue, 2 GB) da testare in italiano; Supertonic 3 come fallback veloce senza clonazione.
- Nessun motore extra va dichiarato integrato finché non è testato in italiano e disponibile come estensione diretta in-app, senza MCP e senza programmi esterni.

## Verifica Chatterbox (round 26)
- `chatterbox-tts` 0.1.7 (PyPI): `Requires-Python >=3.10`, pinna `torch==2.6.0`, `torchaudio==2.6.0`, `transformers==5.2.0`.
- `chatterbox-tts` 0.1.3 (ultima con `Requires-Python >=3.9`): pinna comunque `torch==2.6.0`, `torchaudio==2.6.0`, `transformers==4.46.3`, `numpy>=1.26`.
- Conclusione: non installabile nel runtime unico Python 3.9 / torch 2.2.2 / transformers 4.57.3 senza rompere Qwen/RVC. Integrabile solo come motore nativo separato (come Speech Studio) o con un runtime dedicato, che l'utente non vuole duplicare.
- Italiano: Chatterbox Multilingual dichiara 23 lingue tra cui `it` (fonte README PyPI), ma il test italiano reale resta non eseguito.

## Verifiche 27-28/12/2026 e decisioni

- **Runtime laterale Python 3.12**: `runtime312/` (Python 3.12.10, torch 2.7.1+cu118,
  transformers 4.57.3) con overlay `runtime312/cbdeps` (chatterbox 0.1.3 + dipendenze).
  Non tocca il runtime 3.9 di Qwen/RVC.
- **Chatterbox Multilingual** (MIT, verificata): test italiano→italiano riuscito con voce di
  default `conds.pt` (`data/tmp/chatterbox_it_test.wav`, 6,52 s a 24 kHz). Clonazione da
  riferimento, tag inline ed emozioni; richiede la patch `attn_implementation="eager"` per
  transformers 4.57. Integrato come variante `chatterbox-multilingual` (3,21 GB).
- **Audio8 Realistic-Air 0.6B** (Apache-2.0, verificata): test italiano→italiano senza
  riferimento riuscito (`data/tmp/audio8_it_test.wav`, 7,94 s a 44,1 kHz). Clonazione
  zero-shot con audio e trascrizione esatta; 23 lingue. Integrato come variante
  `audio8-realistic-air-0.6b` (2,57 GB).
- **LFM3-Audio-2B come motore TTS**: `llama-tts` supporta `--tts-lang` (italiano tra le 18
  lingue) e `--tts-voice male|female`; worker JSONL su CPU verificato
  (`data/tmp/lfm_it_test.wav`, 7,68 s a 24 kHz, 12,6 s). Riusa il componente QA
  `lfm3-audio-2b-q8`; clonazione non garantita per questo modello, quindi disattivata.
- **Higgs Audio v3**: IT→EN deludente, escluso.
- **Fish Audio Drama 3**: 35B MoE, ~21,4 GB di download, 21,9 GB VRAM (o 18 GB in RAM +
  32 GB RAM) e licenza restrittiva; escluso e documentato in `MOTORI-TTS.md`.
- **Profilo A** (RTX 4060 Ti 8 GB): Qwen3-TTS 1.7B come base + RVC; Chatterbox e Audio8
  come motori opzionali. **Profilo B** (CPU): LFM3-Audio TTS + Qwen come fallback.
