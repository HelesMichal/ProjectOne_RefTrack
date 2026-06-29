"""
feed.py — live action feed: data fetching, merging, and HTML rendering.
"""
from __future__ import annotations

from ui.api_client import _safe_get
from ui.constants import FEED_EMPTY_HTML as _FEED_EMPTY_HTML


def _fetch_feed_rows(game_id: int, cutoff_id: int) -> list | None:
    """Return records for game_id with id > cutoff_id, or None if the fetch failed."""
    if not game_id:
        return []
    events, err = _safe_get("records")
    if err:
        return None
    classes_data, _ = _safe_get("action_types")
    classes_map = {c["id"]: c["class_name"] for c in (classes_data or [])}
    rows = [
        [str(ev["id"]), classes_map.get(ev["id_class"], "?"), ev["timestamp"][11:19]]
        for ev in (events or [])
        if ev.get("id_game") == int(game_id) and int(ev.get("id", 0)) > int(cutoff_id)
    ]
    return sorted(rows, key=lambda r: int(r[0]))


def _df_to_rows(df_val) -> list:
    """Normalise a Gradio Dataframe value (pandas or list) to a list of rows."""
    if df_val is None:
        return []
    if hasattr(df_val, "values"):
        df_val = df_val.values.tolist()
    return [[str(c) for c in row] for row in df_val]


def _merge_rows(current: list, fetched: list, cutoff_id) -> list:
    """Union of currently-visible and freshly-fetched rows, deduped by ID."""
    by_id = {}
    for r in (current + fetched):
        try:
            rid = int(r[0])
        except (ValueError, IndexError):
            continue
        if rid > int(cutoff_id or 0):
            by_id[rid] = [str(r[0]), r[1], r[2]]
    return [by_id[k] for k in sorted(by_id)]


def _current_max_id(game_id: int) -> int:
    """Return the highest record id currently in the DB for this game."""
    if not game_id:
        return 0
    events, _ = _safe_get("records")
    ids = [int(ev["id"]) for ev in (events or []) if ev.get("id_game") == int(game_id)]
    return max(ids, default=0)


def _rows_to_html(rows: list) -> str:
    if not rows:
        return _FEED_EMPTY_HTML
    th = "style='text-align:left;padding:7px 12px;color:#94a3b8;border-bottom:1px solid #334155;font-size:1.1em;'"
    td = "style='padding:6px 12px;border-bottom:1px solid #1e293b;font-size:1.1em;'"
    header = f"<tr><th {th}>ID</th><th {th}>NAME</th><th {th}>TIME</th></tr>"
    body = "".join(
        f"<tr><td {td}>{r[0]}</td><td {td}>{r[1]}</td><td {td}>{r[2]}</td></tr>"
        for r in sorted(rows, key=lambda r: int(r[0]), reverse=True)
    )
    return f"<table style='width:100%;border-collapse:collapse;'>{header}{body}</table>"
