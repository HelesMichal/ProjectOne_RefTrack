"""
constants.py — all tuneable magic values in one place, grouped by module.
Change a value here and it takes effect everywhere.
"""

# ── api_client ────────────────────────────────────────────────────────────────
API_BASE_URL = "http://localhost:8000"

# ── camera ────────────────────────────────────────────────────────────────────
CAM_CAPTURE_WIDTH      = 640    # camera capture resolution
CAM_CAPTURE_HEIGHT     = 480    # camera capture resolution
CAM_CAPTURE_FPS        = 30
CAM_DISPLAY_WIDTH      = 640    # frame size passed to YOLO and shown in UI
CAM_DISPLAY_HEIGHT     = 480    # frame size passed to YOLO and shown in UI
CAM_IOU                = 0.35   # YOLO IOU threshold
CAM_CONFIDENCE_FLOOR   = 0.73   # minimum confidence — overrides config if config is lower
CAM_INFERENCE_SLEEP    = 0.15   # seconds between YOLO runs (~4 FPS)
CAM_NO_FRAME_SLEEP     = 0.02   # sleep when no frame is available yet
CAM_STABLE_THRESHOLD   = 0.05   # seconds a detection must be held before triggering
CAM_POST_TRIGGER_PAUSE = 0.3    # pause after a trigger to prevent double-reads
CAM_COOLDOWN_DEFAULT   = 4.0    # default min seconds between inserts of the same class
CAM_ARROW_EVENTS       = frozenset({"Jump ball", "Ball Left", "Ball Right"})

# ── possession widget ─────────────────────────────────────────────────────────
POSSESSION_DIM_COLOR   = "#1e3a5f"  # colour for the inactive side of the jump-ball arrow

# Animation sleep durations must match CSS: duration × iteration-count
#   jb-blink: 0.34s × 6 = 2.04 s  →  round up slightly so the animation finishes
#   bl-blink: 0.35s × 7 = 2.45 s
ANIM_JUMP_BLINK_SLEEP  = 2.05
ANIM_BALL_BLINK_SLEEP  = 2.45

# ── feed ──────────────────────────────────────────────────────────────────────
FEED_EMPTY_HTML = "<p style='color:#94a3b8;font-style:italic;margin:8px 0;'>No records yet.</p>"

# ── quarters ──────────────────────────────────────────────────────────────────
QUARTER_MAP = {"1st": 1, "2nd": 2, "Halftime": 2, "3rd": 3, "4th": 4}

# ── led ───────────────────────────────────────────────────────────────────────
LED_SHINE_DURATION = 1.0   # seconds the LED stays on after a manual record insert
