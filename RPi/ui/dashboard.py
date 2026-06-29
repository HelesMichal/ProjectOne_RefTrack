"""
dashboard.py — assembles all tabs into the Gradio Blocks app.

All visual styling is done through gr.themes.Base() parameters below.
To change the look, edit the THEME section — no CSS knowledge needed.
"""
from __future__ import annotations

import gradio as gr

from config import AppConfig
from hardware.button import ButtonService
from hardware.led import LedService
from hardware.rfid import RfidService
from ui.about_page import build_about_tab
from ui.data_page import build_data_tab
from ui.debug_page import build_debug_tab
from ui.operating_page import build_operating_tab
from ui.dashboard_finish import build_match_console_tab
from ui.state import AppState


_THEME = gr.themes.Base(
    # ── Accent / brand colour ─────────────────────────────────────────
    primary_hue=gr.themes.colors.amber,   # buttons, highlights, active tab
    secondary_hue=gr.themes.colors.gray,
    neutral_hue=gr.themes.colors.gray,

    # ── Font ──────────────────────────────────────────────────────────
    font=gr.themes.GoogleFont("Inter"),
    font_mono=gr.themes.GoogleFont("IBM Plex Mono"),

    # ── Corner rounding ───────────────────────────────────────────────
    radius_size=gr.themes.sizes.radius_lg,

    # ── Text size ─────────────────────────────────────────────────────
    text_size=gr.themes.sizes.text_lg,

    # ── Spacing ───────────────────────────────────────────────────────
    spacing_size=gr.themes.sizes.spacing_md,
).set(
    # ── Page background ───────────────────────────────────────────────
    body_background_fill="#3B3E54",
    body_background_fill_dark="#4A4B4E",

    # ── Main text colour ──────────────────────────────────────────────
    body_text_color="#dbfbfc",
    body_text_color_dark="#5c5c5c",
    body_text_color_subdued="#888888",
    body_text_color_subdued_dark="#888888",

    # ── Component (block) backgrounds ────────────────────────────────
    block_background_fill="#141414",
    block_background_fill_dark="#141414",
    background_fill_primary="#0f0f0f",
    background_fill_primary_dark="#0f0f0f",
    background_fill_secondary="#1a1a1a",
    background_fill_secondary_dark="#1a1a1a",

    # ── Component borders ─────────────────────────────────────────────
    block_border_color="#2a2a2a",
    block_border_color_dark="#2a2a2a",
    border_color_primary="#2a2a2a",
    border_color_primary_dark="#2a2a2a",

    # ── Component label text ──────────────────────────────────────────
    block_label_text_color="#aaaaaa",
    block_label_text_color_dark="#aaaaaa",
    block_title_text_color="#e8e2d9",
    block_title_text_color_dark="#e8e2d9",

    # ── Input fields ──────────────────────────────────────────────────
    input_background_fill="#161616",
    input_background_fill_dark="#161616",
    input_border_color="#2e2e2e",
    input_border_color_dark="#2e2e2e",
    input_placeholder_color="#555555",
    input_placeholder_color_dark="#555555",

    # ── Primary button (variant="primary") ───────────────────────────
    button_primary_background_fill="#DE9608F9",
    button_primary_background_fill_dark="#D6A100",
    button_primary_background_fill_hover="#ff9533",
    button_primary_background_fill_hover_dark="#ff9533",
    button_primary_text_color="#000000",
    button_primary_text_color_dark="#000000",
    button_primary_border_color="#ff7b00",
    button_primary_border_color_dark="#ff7b00",

    # ── Secondary button (variant="secondary") ────────────────────────
    button_secondary_background_fill="#1e1e1e",
    button_secondary_background_fill_dark="#1e1e1e",
    button_secondary_background_fill_hover="#2a2a2a",
    button_secondary_background_fill_hover_dark="#2a2a2a",
    button_secondary_text_color="#e8e2d9",
    button_secondary_text_color_dark="#e8e2d9",
    button_secondary_border_color="#3a3a3a",
    button_secondary_border_color_dark="#3a3a3a",

    # ── Cancel/stop button (variant="stop") ───────────────────────────
    button_cancel_background_fill="#3a0000",
    button_cancel_background_fill_dark="#3a0000",
    button_cancel_background_fill_hover="#4a0000",
    button_cancel_background_fill_hover_dark="#4a0000",
    button_cancel_text_color="#ff6b6b",
    button_cancel_text_color_dark="#ff6b6b",
    button_cancel_border_color="#5a1010",
    button_cancel_border_color_dark="#5a1010",

    # ── Accordion ─────────────────────────────────────────────────────
    accordion_text_color="#e8e2d9",
    accordion_text_color_dark="#e8e2d9",

    # ── Shadow ────────────────────────────────────────────────────────
    block_shadow="none",
    block_shadow_dark="none",
)
# ─────────────────────────────────────────────────────────────────────────────

# Shared styles used by both the dev dashboard (7860) and the main kiosk (7861).
_CSS_BASE = """
/* Enable native single-finger scroll; two-finger handled by JS */
html, body { touch-action: pan-y; -webkit-overflow-scrolling: touch; }

/* LCD: larger touch targets and readable text */
button { min-height: 52px !important; font-size: 1.15em !important; font-weight: 600 !important; }
.gr-radio label span, label span { font-size: 1.1em !important; }

/* Action record buttons: smaller and square */
.action-btn { min-height: 50px !important; font-size: 1.05em !important; font-weight: 600 !important; border-radius: 4px !important; padding: 6px 8px !important; }

/* Quarter selector: no box, centered equal-width choices */
.quarter-menu { background: transparent !important; border: none !important; padding: 0 !important; }
.quarter-menu > .wrap, .quarter-menu .wrap { display: flex !important; justify-content: center !important; gap: 6px !important; flex-wrap: nowrap !important; }
.quarter-menu label { flex: 1 !important; text-align: center !important; justify-content: center !important; font-size: 1.05em !important; font-weight: 600 !important; padding: 10px 4px !important; border-radius: 6px !important; border: 2px solid #334155 !important; background: #0d1b2a !important; color: #94a3b8 !important; }
.quarter-menu label:has(input:checked) { background: #DE9608 !important; color: #000 !important; border-color: #DE9608 !important; }

/* Jersey color selector */
.jersey-color-menu > .wrap, .jersey-color-menu .wrap { display: flex !important; justify-content: center !important; gap: 6px !important; flex-wrap: nowrap !important; }
.jersey-color-menu label { flex: 1 !important; text-align: center !important; justify-content: center !important; font-size: 1.05em !important; font-weight: 600 !important; padding: 10px 4px !important; border-radius: 6px !important; border: 2px solid #334155 !important; background: #0d1b2a !important; color: #94a3b8 !important; }
.jersey-color-menu label:has(input:checked) { background: #DE9608 !important; color: #000 !important; border-color: #DE9608 !important; }

/* Table headers */
.svelte-1yi3ig6 thead tr th, .table-wrap thead tr th, div[class*="table"] thead tr th, table thead tr th {
    background: #1a1a2e !important; color: #e0e0e0 !important; font-weight: bold !important;
}

/* Table rows */
.svelte-1yi3ig6 tbody tr td, .table-wrap tbody tr td, div[class*="table"] tbody tr td, table tbody tr td,
.cell-wrap, [class*="cell"], .gr-dataframe td, .gr-dataframe tr {
    background: #16213e !important; color: #e0e0e0 !important;
}

/* Alternating rows */
table tbody tr:nth-child(even) td, .svelte-1yi3ig6 tbody tr:nth-child(even) td { background: #161616 !important; }

/* Table container */
.gr-dataframe, .dataframe-container, div[class*="dataframe"], .overflow-y-auto,
.scroll-hide, .table-wrap, .svelte-1yi3ig6 { background: #16213e !important; }
"""

# Kiosk CSS — extends base with cursor hide for the touchscreen (7861 only).
_CSS = _CSS_BASE + """
/* Hide cursor — touchscreen kiosk, no mouse pointer */
*, *::before, *::after { cursor: none !important; }
"""

def build_dashboard(
    button: ButtonService,
    led: LedService,
    rfid: RfidService,
    state: AppState,
    cfg: AppConfig,
) -> gr.Blocks:
    
    with gr.Blocks(title="RefTrack — Referee Gesture Classification System") as demo:

        gr.Markdown("# RefTrack — Referee Gesture Classification System")

        with gr.Tabs():
            with gr.TabItem("About"):
                build_about_tab(button, led, rfid)

            with gr.TabItem("Data"):
                build_data_tab(state, cfg)

            with gr.TabItem("Operating"):
                build_operating_tab(cfg)

            with gr.TabItem("Debugging"):
                build_debug_tab(led, rfid, state, cfg)

            with gr.TabItem("Live Game Control"):
                build_match_console_tab(button, led, rfid, state, cfg)

    return demo