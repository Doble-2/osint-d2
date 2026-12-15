"""Cargador de recursos/datasets (Fase 2).

Este módulo vive en `core/` porque:
- centraliza el *qué* datos necesitamos (manifest/listas) sin acoplarse a la CLI
- evita duplicar lógica de paths/descarga en adaptadores.

No incluye datasets en el repo; los descarga a `data/` (ignorarlo en git).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import httpx

from core.config import get_user_config_dir


SHERLOCK_MANIFEST_COMMIT = "8d04b636979db6f0895c16e2526e7e21f0184526"
SHERLOCK_MANIFEST_SHA256 = "3fdfc6694c5cd99798881215554b09e617c6d5284a6219fae309882566a9fb30"
SHERLOCK_MANIFEST_URL = (
    "https://raw.githubusercontent.com/sherlock-project/sherlock/"
    f"{SHERLOCK_MANIFEST_COMMIT}/sherlock_project/resources/data.json"
)


def _project_root() -> Path:
    # core/resources_loader.py -> core -> src -> <project_root>
    return Path(__file__).resolve().parents[2]


def _data_dir() -> Path:
    """Directorio de datos en runtime.

    Reglas:
    - Si OSINT_D2_DATA_DIR está definido, se usa tal cual.
    - Si estamos en modo "frozen" (PyInstaller), usar un path escribible del usuario.
    - En desarrollo, usar <project_root>/data.
    """

    override = (os.environ.get("OSINT_D2_DATA_DIR") or "").strip()
    if override:
        return Path(override)

    if getattr(sys, "frozen", False):
        return get_user_config_dir() / "data"

    return _project_root() / "data"


def get_default_list_path(filename: str) -> Path | None:
    """Busca un dataset por defecto en ubicaciones comunes.

    Orden:
    1) ./data/<filename> (en el project root)
    2) ../blackbird/data/<filename> (si existe al lado)
    3) ./<filename> (cwd)
    """

    root = _project_root()
    user_data = get_user_config_dir() / "data"
    candidates = [
        root / "data" / filename,
        user_data / filename,
        root.parent / "blackbird" / "data" / filename,
        Path.cwd() / filename,
    ]
    for p in candidates:
        if p.exists() and p.is_file():
            return p
    return None


def load_sherlock_data(*, refresh: bool = False, url: str = SHERLOCK_MANIFEST_URL) -> dict:
    """Carga el manifest de Sherlock (400+ sitios).

    Lógica:
    - Usa la caché solo si coincide con el SHA-256 fijado.
    - Descarga y verifica los bytes originales antes de reemplazar la caché.

    Devuelve:
    - dict con la estructura del manifest (con `$schema` si viene en el JSON).
    """

    data_dir = _data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)

    out_path = data_dir / "sherlock.json"

    if out_path.exists() and not refresh:
        cached = out_path.read_bytes()
        if hashlib.sha256(cached).hexdigest() == SHERLOCK_MANIFEST_SHA256:
            return json.loads(cached)

    resp = httpx.get(
        url,
        timeout=30.0,
        headers={
            "User-Agent": "osint-d2/0.1 (+https://local)",
            "Accept": "application/json",
        },
        follow_redirects=False,
    )
    resp.raise_for_status()

    content = resp.content
    if hashlib.sha256(content).hexdigest() != SHERLOCK_MANIFEST_SHA256:
        raise ValueError("Sherlock manifest SHA-256 mismatch")
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("Sherlock manifest must be a JSON object")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=data_dir, delete=False) as temp:
            temp_path = Path(temp.name)
            temp.write(content)
        os.replace(temp_path, out_path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return data
