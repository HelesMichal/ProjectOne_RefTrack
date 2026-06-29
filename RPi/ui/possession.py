"""
possession.py — jump-ball / ball-possession arrow HTML widget.
"""
from __future__ import annotations

from ui.constants import POSSESSION_DIM_COLOR as _DIM_COLOR


def _render_possession_html(
    jump_side: str,
    ball_side,
    home_color,
    away_color,
    animating: bool = False,
    ball_animating=None,
    home_name=None,
    away_name=None,
) -> str:
    hc = (home_color or "#2dd4bf").strip()
    ac = (away_color or "#93c5fd").strip()
    hn = (home_name or "HOME TEAM").strip()
    an = (away_name or "AWAY TEAM").strip()

    lc = hc if jump_side == "home" else _DIM_COLOR
    rc = ac if jump_side == "away" else _DIM_COLOR

    hl = "#e2e8f0" if ball_side == "home" else "#475569"
    al = "#e2e8f0" if ball_side == "away" else "#475569"
    hf = "bold"    if ball_side == "home" else "normal"
    af = "bold"    if ball_side == "away" else "normal"

    css = ""
    if animating:
        css += "@keyframes jb-blink{0%,100%{opacity:1}50%{opacity:0.08}}.jb-blink{animation:jb-blink 0.34s ease-in-out 6;}"
    if ball_animating:
        css += "@keyframes bl-blink{0%,100%{opacity:1}50%{opacity:0.1}}.bl-blink{animation:bl-blink 0.35s ease-in-out 7;}"
    style_block = f"<style>{css}</style>" if css else ""

    jb_cls  = "jb-blink" if animating else ""
    hbl_cls = "bl-blink" if ball_animating == "home" else ""
    abl_cls = "bl-blink" if ball_animating == "away" else ""

    return (
        f"{style_block}"
        f"<div class='{jb_cls}' style='background:#0a1628;border-radius:8px;"
        f"padding:12px 20px;user-select:none;'>"
        f"<div style='text-align:center;font-size:0.9em;font-weight:600;color:#94a3b8;letter-spacing:1px;margin-bottom:6px;margin-top:4px;'>JUMPBALL</div>"
        f"<div style='display:flex;align-items:center;height:48px;'>"
        f"<div style='width:0;height:0;border-top:24px solid transparent;"
        f"border-bottom:24px solid transparent;border-right:30px solid {lc};flex-shrink:0;'></div>"
        f"<div style='flex:1;height:24px;background:{lc};'></div>"
        f"<div style='flex:1;height:24px;background:{rc};'></div>"
        f"<div style='width:0;height:0;border-top:24px solid transparent;"
        f"border-bottom:24px solid transparent;border-left:30px solid {rc};flex-shrink:0;'></div>"
        f"</div>"
        f"<div style='display:flex;justify-content:space-between;margin-top:8px;'>"
        f"<div class='{hbl_cls}' style='color:{hl};font-weight:{hf};font-size:1.2em;'>&#9664; {hn} ball</div>"
        f"<div class='{abl_cls}' style='color:{al};font-weight:{af};font-size:1.2em;'>{an} ball &#9654;</div>"
        f"</div></div>"
    )
