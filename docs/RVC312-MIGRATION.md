# Migrazione motore RVC a Python 3.12 (RVC WebUI, MIT)

## Scoperta
Il repo RVC-Project/Retrieval-based-Voice-Conversion-WebUI (branch corrente) è già Python 3.12 e NON usa più fairseq: usa `transformers` per HuBERT (`infer/hubert.py`, `infer/vc/pipeline.py`) e `torchfcpe`/RMVPE. Il runtime `D:\AI\RVC1006Nvidia\runtime` è Python 3.12.10 + torch 2.7.1+cu118, senza fairseq/rvc_python: è il runtime di questa nuova versione. D è in sola lettura e non va modificato.

## Test eseguito (round 2-3)
- CLI `infer/cli.py` del repo nuovo su Python 3.12 di D (usato con `-B`, zero scritture in D), torch CUDA float16.
- Modello `Nicola_Spot_Locali.pth` + indice `added_IVF4074...`, 4 s input, `--f0-method rmvpe --index-rate 0.5 --protect 0.33`, output 373 KB.
- Esito Successo: feature 0.20 s, F0 1.75 s, sintesi 0.74 s.
- Serve `-X utf8` su console Windows per i log con caratteri cinesi.

## Inventario minimo sorgente
- `infer/`: 15 file .py, 0.18 MB (include `hubert.py`, `rmvpe.py`, `vc/pipeline.py`, `module/*`, `cli.py`).
- `train/`: 11 file .py, 0.11 MB (preprocess/train/train_index, dataset, utils, mel, loss).
- `configs/`: v1/v2 + config.py/json.
- Licenza e attribuzione del repo RVC WebUI (MIT) da includere.
- Da NON copiare: webui.py/Gradio, docs, RVCRealtimeVST, assets, i18n web, runtime D, asset D.

## Import esterni rilevati in infer+train
argparse, av, faiss, ffmpeg-python, librosa, matplotlib, numpy, onnxruntime (RMVPE ONNX), parselmouth (praat), scikit-learn, scipy, soundfile, torch, torchaudio, torchfcpe, transformers, torch_directml (solo Windows AMD/Intel), i18n locale RVC (da valutare modulo minimo).
Gradio/FastAPI/Gradio non servono per l'engine/CLI, solo per webui del repo.

## Requisiti 3.12 dal repo
- Windows/Linux NVIDIA: torch 2.7.1+cu118 (schede < RTX50) o +cu128 (RTX50), torchaudio corrispondente.
- Requirements: setuptools>=75,<81; wheel; numpy>=1.26.4,<2; transformers>=4.49,<4.50; torchfcpe; onnxruntime-gpu (CUDA 11 o 12); scipy>=1.13.1; scikit-learn>=1.6; matplotlib; librosa>=0.10.2; av>=15.1; soundfile>=0.13; praat-parselmouth; faiss-cpu; tensorboard; PyYAML; tqdm; sounddevice; pyworld non appare più nei requirements nuovi.
- CPU/AMD/Intel: requirements_cpu_py312; DirectML solo Windows.

## Piano di integrazione
1. Copiare solo `infer/`, `train/`, `configs/`, licenza in un namespace del progetto (`app/rvc312/`), adattando import/path a `AppPaths`; nessun hardcode K/D.
2. Asset (hubert_base, rmvpe) come componenti/asset relativi dell'app, scaricati con hash; non da D.
3. Nuovo worker RVC 3.12 che richiama il pipeline; mantenere il worker attuale 3.9 come fallback finché i test 3.12 non passano.
4. Training: adattare entrypoint e testare su GPU; su CPU/macOS documentare limiti.
5. Requirements separati per OS/CUDA + setup.bat/setup-tts.sh/setup.command che creano il runtime 3.12 locale; test puliti.
6. Solo dopo migrazione verificata, rimuovere runtime 3.9 (evitare doppione) e aggiornare installer.
7. macOS: supporto non dichiarato dal repo (Windows/Ubuntu); va testato, altrimenti va dichiarato non supportato per il motore RVC 3.12.

## Stato
- Sorgenti clonati in `data/tmp/rvc-webui` (solo studio temporaneo, da rimuovere a fine lavoro).
- Runtime D e asset D intatti (0 file recenti).
- Python 3.12 temporaneo e wheel fairseq rimossi.

## Stato finale (3.5.0 — 28/12/2026)

- **RVC 3.12 è il motore predefinito**: `app/rvc312/worker.py` viene usato da `create_engine`;
  il worker storico 3.9/fairseq resta solo con `RVC_ENGINE=legacy`.
- **Runtime unificato**: `runtime/` è Python 3.12.10 con torch 2.7.1+cu118, transformers
  4.57.3, RVC 3.12 e TTS (Qwen3/Chatterbox/Audio8). Il bundle macOS arm64 e
  `setup.bat`/`setup.sh` costruiscono lo stesso ambiente; niente più runtime laterale.
- **Training**: HuBERT via Transformers (`app/training/vendor/rvc/infer/hubert.py`), asset in
  `models/rvc312-base`, `torch.load(weights_only=False)` per i checkpoint di resume.
- **Verifiche**: 280 test unitari passati (7 saltati: e2e reale + 6 test del vecchio
  `rvc_python`); conversione RVC 3.12 reale su CPU e GPU; training smoke (preprocess, F0,
  HuBERT, 1 epoca, indice); TTS end-to-end su runtime unico; doctor `OK`.
