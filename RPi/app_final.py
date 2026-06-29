"""
app_final.py — Standalone Live Game Control dashboard (Tab 5 only).
"""
from __future__ import annotations

import argparse
import atexit

from config import AppConfig

DEFAULT_BUTTON_PIN = 17
DEFAULT_LED_PIN    = 22
DEFAULT_HOST       = "0.0.0.0"
DEFAULT_PORT       = 7861


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Live Game Control — standalone")
    p.add_argument("--host",       default=DEFAULT_HOST)
    p.add_argument("--port",       type=int, default=DEFAULT_PORT)
    p.add_argument("--button-pin", type=int, default=DEFAULT_BUTTON_PIN)
    p.add_argument("--led-pin",    type=int, default=DEFAULT_LED_PIN)
    return p.parse_args()


def main() -> None:
    args = parse_args()

    # ── LED blinks immediately — before heavy imports slow things down ────
    import threading
    import time
    from hardware.led import LedService

    led        = LedService(pin=args.led_pin)
    _boot_done = threading.Event()

    def _startup_blink() -> None:
        while not _boot_done.is_set():
            led.turn_on()
            time.sleep(0.25)
            led.turn_off()
            time.sleep(0.25)

    threading.Thread(target=_startup_blink, daemon=True).start()

    # ── Heavy imports (LED already blinking while these load) ─────────────
    import gradio as gr
    from hardware.button import ButtonService
    from hardware.rfid import RfidService
    from ui.dashboard_finish import build_match_console_tab
    from ui.state import AppState
    from ui.dashboard import _THEME, _CSS

    # ── Hardware ──────────────────────────────────────────────────────────
    button = ButtonService(pin=args.button_pin)
    rfid   = RfidService()

    stub_summary = []
    if button._stub_mode: stub_summary.append("button")
    if led._stub_mode:    stub_summary.append("LED")
    if rfid.is_stub():    stub_summary.append("RFID")
    if stub_summary:
        print(f"[app_final] Stub mode active for: {', '.join(stub_summary)}")
    else:
        print("[app_final] All hardware detected — running in LIVE mode")

    # ── Shared state ──────────────────────────────────────────────────────
    cfg   = AppConfig()
    state = AppState(cfg=cfg)

    def _global_rfid_handler(tag_id: int, text: str):
        uid = text.strip().upper() if text else str(tag_id)
        state.set_rfid_scan(uid)

    rfid.start_scanning(_global_rfid_handler)

    # ── Cleanup ───────────────────────────────────────────────────────────
    def _cleanup():
        print("[app_final] Cleaning up hardware...")
        button.stop_monitoring()
        led.turn_off()
        led.cleanup()
        rfid.stop_scanning()

    atexit.register(_cleanup)

    # ── Build ─────────────────────────────────────────────────────────────
    _SCROLL_HEAD = """
<script>
(function() {
    var _ty = 0;
    document.addEventListener('touchstart', function(e) {
        if (e.touches.length === 2)
            _ty = (e.touches[0].clientY + e.touches[1].clientY) / 2;
    }, {capture: true, passive: true});
    document.addEventListener('touchmove', function(e) {
        if (e.touches.length === 2) {
            var cy = (e.touches[0].clientY + e.touches[1].clientY) / 2;
            window.scrollBy(0, _ty - cy);
            _ty = cy;
            e.preventDefault();
        }
    }, {capture: true, passive: false});
})();
</script>
"""

    # Numeric on-screen keyboard — passed via js= so it runs after Gradio mounts.
    # Uses focusin (capture) as primary trigger: fires whenever any input gains
    # focus regardless of how the touch event was handled by Gradio's components.
    _KEYBOARD_JS = """
(function() {
    var KEYS = ['1','2','3','4','5','6','7','8','9','/','0',':','⌫','SPC','✓'];
    var _inp = null, _ov = null;

    function build() {
        if (_ov || !document.body) return;
        _ov = document.createElement('div');
        _ov.id = '_vkbd';
        _ov.style.cssText = 'position:fixed;bottom:0;left:0;right:0;background:#0a0f1a;border-top:2px solid #334155;padding:12px 16px 18px;z-index:99999;display:none;touch-action:manipulation;';

        var grid = document.createElement('div');
        grid.style.cssText = 'display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:420px;margin:0 auto;';

        KEYS.forEach(function(k) {
            var b = document.createElement('button');
            b.textContent = k;
            var isConfirm = k === '✓', isDel = k === '⌫', isSpc = k === 'SPC';
            b.style.cssText = 'height:62px;border-radius:8px;font-size:1.45em;font-weight:700;touch-action:manipulation;cursor:none;' +
                'color:' + (isConfirm ? '#000' : '#e2e8f0') + ';' +
                'background:' + (isConfirm ? '#DE9608' : (isDel || isSpc) ? '#1a2535' : '#1e293b') + ';' +
                'border:1px solid ' + (isConfirm ? '#DE9608' : '#334155') + ';';
            b.addEventListener('pointerdown', function(e) {
                e.preventDefault(); e.stopPropagation();
                if (!_inp) return;
                if (isDel) {
                    _inp.value = _inp.value.slice(0, -1);
                } else if (isConfirm) {
                    hideKbd(); return;
                } else if (isSpc) {
                    _inp.value += ' ';
                } else if (k) {
                    _inp.value += k;
                }
                _inp.dispatchEvent(new Event('input',  {bubbles: true}));
                _inp.dispatchEvent(new Event('change', {bubbles: true}));
            });
            grid.appendChild(b);
        });

        _ov.appendChild(grid);
        document.body.appendChild(_ov);

        function showKbd(el) {
            _inp = el;
            _ov.style.display = 'block';
            // Add padding so the page can scroll far enough to reveal the input
            requestAnimationFrame(function() {
                var kbdH  = _ov.offsetHeight;
                var gap   = 16;
                // Give the page extra bottom space equal to keyboard height
                document.body.style.paddingBottom = (kbdH + gap) + 'px';
                // Now scroll until the input bottom sits just above the keyboard
                var rect  = el.getBoundingClientRect();
                var limit = window.innerHeight - kbdH - gap;
                if (rect.bottom > limit) {
                    window.scrollBy({top: rect.bottom - limit, behavior: 'smooth'});
                }
            });
        }

        function hideKbd() {
            _ov.style.display = 'none';
            document.body.style.paddingBottom = '';
            _inp = null;
        }

        document.addEventListener('focusin', function(e) {
            var el = e.target;
            if ((el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') && el.closest('.vkbd-target')) showKbd(el);
        }, true);

        document.addEventListener('focusout', function(e) {
            setTimeout(function() {
                if (!_ov) return;
                var a = document.activeElement;
                if (a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA' || _ov.contains(a))) return;
                hideKbd();
            }, 150);
        }, true);
    }

    // Try immediately, then after DOM ready, then after full load, then delayed
    build();
    document.addEventListener('DOMContentLoaded', build);
    window.addEventListener('load', build);
    setTimeout(build, 1000);
    setTimeout(build, 3000);
})();
"""

    _DELETE_RECORD_JS = """
(function() {
    function fireDelete(id) {
        var inp = document.querySelector('#rt-del-record-id textarea')
               || document.querySelector('#rt-del-record-id input');
        if (!inp) return;
        inp.value = String(id);
        inp.dispatchEvent(new Event('input',  {bubbles: true}));
        inp.dispatchEvent(new Event('change', {bubbles: true}));
        var btn = document.querySelector('#rt-del-record-btn button');
        if (btn) btn.click();
    }

    document.addEventListener('click', function(e) {
        var btn = e.target.closest('.rt-del-btn');
        if (!btn) return;
        var id = btn.getAttribute('data-id');
        if (id) fireDelete(id);
    }, true);
})();
"""

    _JUMP_NAV_JS = """
(function() {
    var ANCHORS = [
        {id: 'rt-anchor-top',    icon: '▲', title: 'Quarter selector'},
        {id: 'rt-anchor-main',   icon: '●', title: 'Live feed'},
        {id: 'rt-anchor-camera', icon: '▼', title: 'Camera feed'},
    ];

    function buildNav() {
        if (document.getElementById('rt-jump-nav') || !document.body) return;
        var nav = document.createElement('div');
        nav.id = 'rt-jump-nav';
        nav.style.cssText = 'position:fixed;right:12px;top:50%;transform:translateY(-50%);'
            + 'z-index:99999;display:none;flex-direction:column;gap:10px;touch-action:manipulation;';

        ANCHORS.forEach(function(a) {
            var btn = document.createElement('button');
            btn.textContent = a.icon;
            btn.title = a.title;
            btn.style.cssText = 'width:46px;height:46px;border-radius:50%;background:#1e293b;'
                + 'border:2px solid #334155;color:#94a3b8;font-size:1.25em;cursor:pointer;'
                + 'display:flex;align-items:center;justify-content:center;touch-action:manipulation;';
            btn.addEventListener('pointerdown', function(e) {
                e.preventDefault();
                var target = document.getElementById(a.id);
                if (target) target.scrollIntoView({behavior: 'smooth'});
            });
            nav.appendChild(btn);
        });

        document.body.appendChild(nav);

        function syncNav() {
            var anchor = document.getElementById('rt-anchor-top');
            if (!anchor) { nav.style.display = 'none'; return; }
            var el = anchor, hidden = false;
            while (el) {
                if (getComputedStyle(el).display === 'none') { hidden = true; break; }
                el = el.parentElement;
            }
            nav.style.display = hidden ? 'none' : 'flex';
        }

        new MutationObserver(syncNav).observe(document.body,
            {subtree: true, attributes: true, attributeFilter: ['style', 'class']});
        syncNav();
    }

    buildNav();
    document.addEventListener('DOMContentLoaded', buildNav);
    window.addEventListener('load', buildNav);
    setTimeout(buildNav, 1000);
    setTimeout(buildNav, 3000);
})();
"""

    with gr.Blocks(title="Live Game Control") as demo:
        build_match_console_tab(button, led, rfid, state, cfg)

    # ── Stop blinking only once Gradio actually serves the page ──────────
    def _watch_for_ready() -> None:
        import urllib.request
        url = f"http://localhost:{args.port}"
        while not _boot_done.is_set():
            try:
                urllib.request.urlopen(url, timeout=1)
                time.sleep(2.0)  # extra 2 s of blinking after page is up
                _boot_done.set()
                led.turn_off()
            except Exception:
                time.sleep(0.5)

    threading.Thread(target=_watch_for_ready, daemon=True).start()

    print(f"[app_final] Starting Gradio on http://{args.host}:{args.port}")
    demo.queue().launch(
        server_name=args.host,
        server_port=args.port,
        show_error=True,
        theme=_THEME,
        css=_CSS,
        head=_SCROLL_HEAD,
        js=_KEYBOARD_JS + _JUMP_NAV_JS + _DELETE_RECORD_JS,
    )


if __name__ == "__main__":
    main()
