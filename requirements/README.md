# Requirements

Pin del **runtime unificato** (Python 3.12, valido per Windows, macOS arm64 e Linux).

| File | Contenuto |
|---|---|
| `base.txt` | backend/API e audio comune (FastAPI, watchdog, soundfile, PyAV, numpy) |
| `runtime.txt` | motore RVC 3.12 (torch 2.7.1, transformers 4.57.3, faiss, torchfcpe, ...) + TTS (Qwen/Chatterbox/Audio8) |
| `training.txt` | solo training (`matplotlib`), saltato con `--no-training`; `scikit-learn` resta in `runtime.txt` (dipendenza di librosa) |
| `extras.txt` | pacchetti dei motori TTS (`chatterbox-tts`, `qwen-tts`, `s3tokenizer`), installati con `--no-deps` |
| `dev.txt` | pytest, ruff, httpx (mai in distribuzione) |
| `locks/windows-py312-runtime.txt` | freeze esatto del runtime Windows incluso (fonte di verità) |

## Come si installa

`tools/bootstrap.py --install` (chiamato da `setup.bat`, `scripts/linux/setup.sh` e dal bundle macOS):

1. `pip install --upgrade pip wheel setuptools`;
2. `-r base.txt`;
3. torch/torchaudio/torchvision dall'indice adatto (cu118 su Windows/Linux NVIDIA, CPU, o PyPI su macOS);
4. `-r runtime.txt` (torch da indice CPU/CUDA/PyPI secondo `--profile`);
5. `-r training.txt` (saltato con `--no-training`);
6. `--no-deps -r extras.txt`;
7. scarica gli asset RVC 3.12 (HuBERT Transformers e RMVPE) in `models/rvc312-base`.

Profili: `--profile cpu` (torch CPU), `--profile cuda118` (NVIDIA CUDA 11.8; default Windows),
`--profile auto` (PyPI su Linux/macOS), `--profile mps` (solo macOS). Se torch è già presente
con una variante diversa (es. `+cu118` → `+cpu`), il bootstrap la sostituisce.

## Vincoli

- **Python 3.12 esatto**: torch 2.7.1, transformers 4.57.3, RVC 3.12.
- **Niente fairseq**: il motore RVC 3.12 usa Transformers (HuBERT) e torch 2.7; il training
  usa lo stesso HuBERT Transformers di `models/rvc312-base`.
- **extras con `--no-deps`**: `chatterbox-tts` dichiara pin più vecchi (torch 2.6,
  transformers 4.46) ma funziona con quelli del runtime; `qwen-tts` dichiara
  transformers==4.57.3 e accelerate==1.12.0 (già presenti).
- **`setuptools==80.10.2`**: `resemble-perth` (watermark Chatterbox) importa `pkg_resources`,
  rimosso da setuptools 81+.
- **`av==15.1.0` e `soundfile==0.13.1`**: wheel con librerie incluse; niente
  ffmpeg/pkg-config/Homebrew.
- `ffmpeg-python` è richiesto dal modulo audio di RVC 3.12; in pratica si usano PyAV/torchaudio.
- macOS: solo arm64 (torch 2.7.1 non pubblica wheel Intel).
- `pkuseg` (cinese, dipendenza Chatterbox) non viene installato: non serve per l'italiano.

## Rigenerare il lock

Windows (runtime unificato):

```bat
runtime\python.exe -m pip freeze > requirements\locks\windows-py312-runtime.txt
```

POSIX (dopo `python tools/bootstrap.py --install`):

```bash
./runtime/bin/python3 -m pip freeze > requirements/locks/macos-arm64-runtime.txt
```
