"""Catalogo e gestione dei componenti opzionali (pesi training, runtime e modelli)."""

from __future__ import annotations

from .service import ComponentError, ComponentService, load_catalog

__all__ = ["ComponentError", "ComponentService", "load_catalog"]
