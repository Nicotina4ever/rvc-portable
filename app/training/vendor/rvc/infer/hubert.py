"""HuBERT/ContentVec per il training, via Transformers (niente fairseq).

Usa lo stesso checkpoint Transformers di RVC312
(``models/rvc312-base/hubert_base``, scaricato da ``app/rvc312/rvc312_assets.py``).
RVC v1 usa il layer 9 con ``final_proj``; RVC v2 usa l'ultimo layer (768 dimensioni),
come in RVC312.
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Optional

import numpy as np
import torch
from torch import nn
from transformers import AutoFeatureExtractor, HubertModel

logger = logging.getLogger(__name__)


def resolve_hubert_path() -> str:
    """Cartella del checkpoint Transformers (con ``config.json``)."""
    explicit = os.environ.get("RVC_HUBERT_PATH", "").strip()
    if explicit:
        if os.path.isdir(explicit) and os.path.isfile(os.path.join(explicit, "config.json")):
            return explicit
        parent = os.path.dirname(explicit)
        if os.path.isfile(os.path.join(parent, "config.json")):
            return parent
    raise FileNotFoundError(
        "HuBERT Transformers non trovato: imposta RVC_HUBERT_PATH alla cartella con config.json "
        "(models/rvc312-base/hubert_base)"
    )


class HubertModelWithFinalProj(HubertModel):
    def __init__(self, config):
        super().__init__(config)
        self.final_proj = nn.Linear(config.hidden_size, config.classifier_proj_size)


@lru_cache(maxsize=1)
def hubert_audio_requires_normalization() -> bool:
    try:
        feature_extractor = AutoFeatureExtractor.from_pretrained(
            resolve_hubert_path(), local_files_only=True
        )
        return bool(feature_extractor.do_normalize)
    except Exception:
        return False


def load_hubert_model(device, is_half: bool = False):
    """Carica HuBERT (Transformers) e lo porta su ``device`` (fp16 opzionale)."""
    path = resolve_hubert_path()
    dtype = torch.float16 if is_half else torch.float32
    logger.info("Loading HuBERT (Transformers) from %s on %s", path, device)
    model = HubertModelWithFinalProj.from_pretrained(
        path, local_files_only=True, torch_dtype=dtype
    )
    model = model.to(device)
    model.eval()
    return model


def extract_hubert_features(
    model,
    source,
    version: str = "v2",
    padding_mask=None,
    device=None,
    is_half: bool = False,
) -> np.ndarray:
    """Estrae feature 256-D (v1) o 768-D (v2) da audio 16 kHz.

    ``source`` puo' essere 1-D o con forma ``(1, N)``. Restituisce un array
    ``(T, dim)`` pronto per ``np.save``.
    """
    if version not in ("v1", "v2"):
        raise ValueError("versione feature non supportata: %r" % (version,))
    audio = np.asarray(source, dtype=np.float32)
    if audio.ndim == 2:
        audio = audio[0]
    if device is None:
        device = next(model.parameters()).device
    tensor = torch.from_numpy(np.ascontiguousarray(audio)).float().view(1, -1).to(device)
    if is_half:
        tensor = tensor.half()
    if hubert_audio_requires_normalization():
        tensor = torch.nn.functional.layer_norm(tensor, tensor.shape)
    attention_mask = None
    if padding_mask is not None and bool(torch.any(padding_mask).item()):
        attention_mask = (~padding_mask.bool()).long().to(device)
    with torch.no_grad():
        if version == "v1":
            outputs = model(
                input_values=tensor,
                attention_mask=attention_mask,
                output_hidden_states=True,
                return_dict=True,
            )
            feats = model.final_proj(outputs.hidden_states[9])
        else:
            outputs = model(
                input_values=tensor, attention_mask=attention_mask, return_dict=True
            )
            feats = outputs.last_hidden_state
    return feats[0].detach().float().cpu().numpy()
