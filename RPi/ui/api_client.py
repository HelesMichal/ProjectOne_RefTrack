"""
api_client.py — thin wrappers around the FastAPI backend.
"""
from __future__ import annotations

from typing import Any

import requests

from ui.constants import API_BASE_URL

API = API_BASE_URL  # re-exported for any code that imports it directly


def _safe_post(endpoint: str, json_data: dict) -> tuple[dict | None, str | None]:
    try:
        r = requests.post(f"{API_BASE_URL}/{endpoint}", json=json_data, timeout=4)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def _safe_get(endpoint: str) -> tuple[Any | None, str | None]:
    try:
        r = requests.get(f"{API_BASE_URL}/{endpoint}", timeout=4)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def _safe_delete(endpoint: str) -> str | None:
    try:
        r = requests.delete(f"{API_BASE_URL}/{endpoint}", timeout=4)
        r.raise_for_status()
        return None
    except Exception as e:
        return str(e)
