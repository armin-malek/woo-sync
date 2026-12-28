"""Artifact locations for a (source, destination) site pair.

Category ID maps and redirect maps are specific to a source/destination pair, so
each pair gets its own file. The legacy single-file map is migrated lazily the
first time a matching pair is loaded.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional

from sites_db import Site

ROOT = Path(__file__).resolve().parent
CATEGORIES_DIR = ROOT / "categories"
MAPS_DIR = CATEGORIES_DIR / "maps"
LEGACY_MAP_PATH = CATEGORIES_DIR / "category_id_map.json"


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", (text or "").strip())
    return cleaned.strip("_") or "site"


def pair_key(source: Site, destination: Site) -> str:
    return f"{_slug(source.name)}__{_slug(destination.name)}"


def category_map_path(source: Site, destination: Site) -> Path:
    return MAPS_DIR / f"{pair_key(source, destination)}.json"


def redirect_map_path(source: Site, destination: Site) -> Path:
    return MAPS_DIR / f"{pair_key(source, destination)}_redirects.csv"


def load_pair_map(source: Site, destination: Site) -> Optional[Dict[str, Any]]:
    """Load the saved category map for a pair, migrating the legacy map if matching."""
    path = category_map_path(source, destination)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if data.get("source") == source.domain and data.get("dest") == destination.domain:
            return data
        return None

    if LEGACY_MAP_PATH.exists():
        try:
            data = json.loads(LEGACY_MAP_PATH.read_text(encoding="utf-8"))
        except Exception:
            return None
        if data.get("source") == source.domain and data.get("dest") == destination.domain:
            save_pair_map(source, destination, data)
            return data
    return None


def save_pair_map(source: Site, destination: Site, payload: Dict[str, Any]) -> Path:
    path = category_map_path(source, destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
