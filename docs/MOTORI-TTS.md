# Motori TTS — integrazione e stato (28/12/2026)

Questo documento descrive i motori TTS integrati in RVC Portable, come si scaricano e
rimuovono, e cosa è stato provato in italiano. Le scelte sono state fatte dopo lo studio
in `docs/ENGINE-STUDY.md` e gli esperimenti in `docs/SPIKE-TTS.md`.

## Matrice dei motori

| Motore | Variante | Licenza | Runtime | Campione | Clonazione | Istruzioni/tag | Dati | Profilo |
|---|---|---|---|---|---|---|---|---|
| Qwen3-TTS 1.7B Base | `qwen3-tts-1.7b-base` | Apache-2.0 (verificata) | `runtime/` (Python 3.12, torch 2.7.1) | 24 kHz | sì (audio + trascrizione) | no | 4,54 GB | A (min 6 GB VRAM) |
| Qwen3-TTS 1.7B CustomVoice | `qwen3-tts-1.7b-customvoice` | Apache-2.0 (verificata) | `runtime/` | 24 kHz | no | istruzioni di stile; 9 voci | 4,52 GB | A |
| Qwen3-TTS 1.7B VoiceDesign | `qwen3-tts-1.7b-voicedesign` | Apache-2.0 (verificata) | `runtime/` | 24 kHz | no | descrizione della voce | 4,52 GB | A |
| Chatterbox Multilingual | `chatterbox-multilingual` | MIT (verificata) | `runtime/` unico (Python 3.12) | 24 kHz | sì (audio) | tag inline (`[laugh]`, `[sigh]`); 23 lingue | 3,21 GB | A (min 3,5 GB, consigliati 6) |
| Audio8 Realistic-Air 0.6B | `audio8-realistic-air-0.6b` | Apache-2.0 (verificata) | `runtime/` unico (Python 3.12) | 44,1 kHz | opzionale (audio + trascrizione) | no; 23 lingue | 2,57 GB | A (min 1,5 GB, consigliati 3) |
| LFM3-Audio 2B TTS | `lfm3-audio-2b-tts` | LFM Open License v1.0 (in revisione) | `runtime/` + `runtime/llama/llama-tts.exe` | 24 kHz | no | no; voci maschile/femminile; 18 lingue | 2,15 GB (riusa il componente QA) | B (CPU-first) |

Tutti i motori girano nello stesso **runtime unificato**: Python 3.12.10, torch 2.7.1+cu118,
transformers 4.57.3 (`runtime/`, con `runtime/llama/` per LFM).

LFM usa il componente `llama-runtime-win-x64` (Windows) e il modello `lfm3-audio-2b-q8`,
entrambi scaricabili/rimovibili da **Spazio e manutenzione**; su macOS/Linux il runtime
llama per LFM non è disponibile. RVC usa CUDA o CPU (MPS non supportato dal motore 3.12); i worker TTS usano
CUDA se presente, altrimenti CPU.

## Come funziona l'integrazione

- Ogni motore è un adapter in `app/tts/engines.py` con capacità dichiarate: clonazione,
  trascrizione richiesta, istruzioni, tag inline, rolling context, lingua, campione,
  licenza, VRAM minima/consigliata, profilo, worker e runtime.
- `find_caps(variant_id)` risolve una variante su tutti gli adapter; il servizio
  (`app/tts/service.py`) sceglie il worker (`caps.worker`) e il runtime (`caps.runtime`)
  dalla variante. Nessun ramo per-motore è fisso nelle viste.
- I worker sono processi JSONL con lo stesso protocollo di `qwen_worker.py`:
  `load`, `synthesize`, `unload`, `shutdown`. Il client è `app/tts/worker_client.py`.
- `app/tts/projects.py` riallinea `engine_id` e rolling context alla variante a ogni
  salvataggio (`_normalize_tts`), quindi cambiare motore da UI non lascia campi incoerenti.

### Worker

| Motore | File | Note |
|---|---|---|
| Qwen3-TTS | `app/tts/qwen_worker.py` | invariato |
| Chatterbox | `app/tts/chatterbox_worker.py` | `ChatterboxMultilingualTTS.from_local`; patch `LLAMA_CONFIGS["Llama_520M"]["attn_implementation"] = "eager"` prima di T3 (transformers 4.57 rifiuta `output_attentions` con sdpa); dipendenze `chatterbox-tts` nel runtime unificato (`extras.txt`) |
| Audio8 | `app/tts/audio8_worker.py` | `AutoProcessor`/`AutoModel` con `trust_remote_code`; `generate(...)` + `decode_audio(output.codes)`; clonazione con `reference_audio` + `reference_text` |
| LFM3-Audio | `app/tts/lfm_tts_worker.py` | nessun torch: invoca `runtime/llama/llama-tts.exe -m <gguf> -mm <mmproj> -p <testo> --tts-lang <iso> --tts-voice male\|female -o <wav> -ngl <N>` |

Variabili d'ambiente utili: `RVC_TTS_PYTHON` (forza l'interprete), `RVC_TTS_WORKER`
(forza lo script worker), `RVC_CHATTERBOX_DEPS` (overlay Chatterbox), `RVC_LFM_NGL`
(layer GPU per llama-tts; default `0`, CPU).

### Profili hardware

- **Profilo A** (RTX 4060 Ti 8 GB VRAM, 32 GB RAM): Qwen3-TTS 1.7B (Base per clonazione,
  CustomVoice per istruzioni e voci pronte, VoiceDesign per creare una voce) seguito da RVC;
  motori opzionali Chatterbox (tag/emozioni) e Audio8 (clonazione a 44,1 kHz). GPU usata
  in sequenza: il TTS sale a ~4,2 GB, poi si scarica prima di RVC.
- **Profilo B** (solo CPU): LFM3-Audio 2B TTS come motore leggero e Qwen3-TTS come fallback;
  Audio8 e Chatterbox restano selezionabili ma lenti in CPU.
- `recommend_variants(vram, ram, wants_tags)` in `app/tts/engines.py`: con ≥ 8 GB VRAM
  (o 0 VRAM e ≥ 16 GB RAM) propone Qwen Base (e Chatterbox con `wants_tags`); tra 2 e 8 GB
  propone Audio8; sotto 4 GB propone LFM3 + Qwen Base.

## Componenti e spazio

I pesi sono componenti del catalogo (`app/components/catalog.json`, versione **1.5.1**),
scaricabili e rimovibili dall'app; ogni file ha URL, dimensione e SHA-256:

| Componente | Contenuto | Percorso |
|---|---|---|
| `qwen3-tts-base-1.7b` / `-customvoice-1.7b` / `-voicedesign-1.7b` | pesi Qwen3-TTS | `models/qwen3-tts/Qwen3-TTS-12Hz-1.7B-*` |
| `chatterbox-multilingual` | `ve.pt`, `t3_23lang.safetensors`, `s3gen.pt`, `mtl_tokenizer.json`, `conds.pt`, `Cangjie5_TC.json` | `models/chatterbox/multilingual` |
| `audio8-realistic-air` | checkpoint, codec, tokenizer e codice `trust_remote_code` | `models/audio8/Realistic-Air-0.6B` |
| `lfm3-audio-2b-q8` | GGUF Q8_0 + mmproj (anche per il QA LFM) | `models/lfm3-audio-2b` |

I componenti opzionali sono stati installati in locale dalla cache HF del progetto con
verifica SHA-256 e registrazione in `models/.components/`. La rimozione libera i file del
marcatore e non tocca i modelli RVC in `Modelli/`.

Dopo l'installazione verificata, la cache HF duplicata di Chatterbox e Audio8
(`models/.hf/hub/models--ResembleAI--chatterbox` e `models--Edge0--Audio8-TTS-Realistic-Air`)
è stata rimossa: i worker caricano direttamente da `models/chatterbox/multilingual` e
`models/audio8/Realistic-Air-0.6B`. Circa 11,5 GB liberati.

Il runtime unico (`runtime/`, Python 3.12) non è un download del catalogo: è escluso da Git
come gli altri runtime e viene creato da `setup.bat` / `./scripts/linux/setup.sh`, oppure è incluso in
`RVC Portable.app` per macOS. Senza runtime nessun motore è utilizzabile.

## Verifiche eseguite

| Data | Verifica | Esito |
|---|---|---|
| 27/12/2026 | Qwen3-TTS Base: 4,64 s di audio italiano in 20,45 s, picco 4185 MB | riuscito (`data/tmp/spike/`) |
| 27/12/2026 | Qwen3-TTS CustomVoice: 4,40 s in 6,16 s, picco 4123 MB | riuscito |
| 27/12/2026 | LFM3-Audio-2B QA (`llama-cli`): trascrizione italiana corretta | riuscito |
| 27/12/2026 | Chatterbox Multilingual IT→IT (voce di default `conds.pt`) | `data/tmp/chatterbox_it_test.wav`, 6,52 s a 24 kHz |
| 27/12/2026 | Audio8 Realistic-Air 0.6B IT→IT senza riferimento | `data/tmp/audio8_it_test.wav`, 7,94 s a 44,1 kHz |
| 28/12/2026 | Worker LFM3-Audio TTS JSONL su CPU (`-ngl 0`), testo italiano | `data/tmp/lfm_it_test.wav`, 7,68 s a 24 kHz, sintesi in 12,6 s |
| 28/12/2026 | Worker Audio8 JSONL su GPU: load 13,4 s, sintesi di 6,46 s in 21,2 s, picco 2200 MB | `data/tmp/audio8_worker_it.wav`, 44,1 kHz |
| 28/12/2026 | Worker Chatterbox JSONL su CPU (`map_location`): load 11,2 s, sintesi di 5,84 s in 19,0 s | `data/tmp/chatterbox_worker_it.wav`, 24 kHz |
| 28/12/2026 | API end-to-end Chatterbox con clonazione (riferimento LFM): 0,96 s in 26,3 s totali | progetto temporaneo eliminato |
| 28/12/2026 | API end-to-end Audio8 senza riferimento: 0,65 s in 11,3 s totali | progetto temporaneo eliminato |
| 28/12/2026 | API end-to-end LFM: chunk di 0,64 s in 2,7 s; cambio variante sincronizza `engine_id` e rolling context | progetto temporaneo eliminato |
| 28/12/2026 | Installazione locale componenti + `adopt` | Chatterbox 3,21 GB, Audio8 2,57 GB: `installed=true` |
| 28/12/2026 | Test unitari registro motori e nucleo TTS | passati |
| 28/12/2026 | Runtime unificato 3.12: Qwen3-TTS su CPU (load 20 s, 3,92 s audio in 16,5 s) e via API su GPU (2,08 s) | riuscito |
| 28/12/2026 | Runtime unificato: RVC 3.12 su CPU (3,98 s in 10,3 s) e conversione via `reaper_helper` | riuscito |
| 28/12/2026 | Runtime unificato: training smoke (preprocess, F0, HuBERT Transformers, 1 epoca, indice) | riuscito |
| 28/12/2026 | Runtime unificato: API end-to-end LFM, Chatterbox (clonazione), Audio8, Qwen CustomVoice | riuscito |

| 28/12/2026 | GUI completa: poesia italiana di 14 versi (7 chunk) con Qwen3-TTS Base, riferimento MP3 trascritto da LFM; QA LFM su 7 chunk (WER 0% tranne chunk 4 al 7%); 2 varianti LFM con feedback sul chunk 4 (42 s); take t0003 scelto; RVC 3.12 `Nicola_Spot_Locali` + indice su 7 chunk (0 falliti); anteprima 7 segmenti e export WAV 35,5 s a 48 kHz | riuscito |
| 28/12/2026 | API end-to-end motori italiani: Qwen CustomVoice 2,24 s in 19,1 s; Chatterbox con tag `[laugh]` 4,40 s in 22,0 s; Audio8 4,78 s in 21,0 s; LFM3 TTS 4,00 s in 10,1 s | riusciti; progetti temporanei eliminati |
| 28/12/2026 | Suite completa `RVC_E2E=1 pytest tests`: E2E reale RVC (10,0 s) e 6 test unitari del worker precedentemente saltati | 297 passed, 0 skipped |

## Motori valutati e non integrati

- **Higgs Audio v3**: ~5,3 GB di download, ~7 GB VRAM; prova italiano→inglese deludente.
  Resta fuori dai profili.
- **Fish Audio Drama 3**: 35B MoE, ~21,4 GB di download, 21,9 GB di VRAM con tutti gli esperti
  su GPU (oppure 18 GB di esperti in RAM + 32 GB RAM) e licenza restrittiva. Escluso.
- **Supertonic 3**: valutato dallo studio come fallback leggero senza clonazione; non
  integrato.
- **Speech Studio / dub-studio**: usati solo come riferimento di studio (MIT); nessuna
  dipendenza runtime, nessun server MCP, nessun programma esterno obbligatorio.

## Limiti noti e verifiche rimaste

- Tutti i motori sono stati eseguiti in italiano in data 28/12/2026 (GUI o API end-to-end).
  La qualità percepita e il gradimento della voce restano da giudicare all'ascolto: i test
  automatici verificano esecuzione, file, durata, QA/WER e assenza di errori, non il gusto.
- I test E2E dipendono dai modelli: con i pesi opzionali rimossi per risparmiare spazio,
  `RVC_E2E=1` richiede di riscaricarli o di riavere `Modelli/` e `models/` popolati.
- LFM3-Audio non supporta la clonazione in questo modello: `--tts-speaker-file` non è
  garantito per LFM3-Audio-2B, quindi l'opzione resta disattivata. La licenza
  LFM Open License v1.0 è segnata come "review" finché non viene rivista dal titolare.
- In assenza di GPU, Chatterbox richiede la mappatura `map_location` durante il caricamento
  dei pesi (gestita nel worker); Audio8 e Chatterbox restano lenti ma funzionanti in CPU.

## Test in precedenza saltati

- I 7 test saltati nella suite precedente erano: 1 E2E reale (spento senza `RVC_E2E=1`) e 6 test unitari del worker che richiedevano `rvc_python`, ormai assente dal runtime 3.12. L'E2E ora usa `create_engine` (motore RVC 3.12) e i 6 test usano un probe runtime iniettato con worker finto: con `RVC_E2E=1` la suite esegue tutti i test, 297 passed, 0 skipped.
