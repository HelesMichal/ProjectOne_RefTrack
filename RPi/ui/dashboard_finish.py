"""
dashboard_finish.py - Gradio UI for the Live Match Console.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime

import gradio as gr

from config import AppConfig
from hardware.button import ButtonService
from hardware.led import LedService
from hardware.rfid import RfidService
from ui.state import AppState
from ui.api_client import _safe_get, _safe_post, _safe_delete
from ui.constants import (
    ANIM_BALL_BLINK_SLEEP,
    ANIM_JUMP_BLINK_SLEEP,
    CAM_CONFIDENCE_FLOOR,
    FEED_EMPTY_HTML as _FEED_EMPTY_HTML,
    LED_SHINE_DURATION,
    QUARTER_MAP,
)
from ui.feed import _fetch_feed_rows, _merge_rows, _current_max_id, _rows_to_html
from ui.possession import _render_possession_html
from ui.camera import _cam_shared, _camera_worker


def build_match_console_tab(
    button: ButtonService,
    led: LedService,
    rfid: RfidService,
    state: AppState,
    cfg: AppConfig,
) -> None:
    """
    Constructs the Live Match Console UI:
    Stage A — RFID authentication
    Stage B — game setup (teams, location, time)
    Stage C — live match dashboard (feed, camera, stats)
    """

    # ── Gradio state ──────────────────────────────────────────────────
    active_game_id   = gr.State(None)
    auth_user_id     = gr.State(None)
    home_team_name   = gr.State("Home")
    away_team_name   = gr.State("Away")
    home_team_color  = gr.State(None)
    away_team_color  = gr.State(None)
    feed_cutoff_id   = gr.State(0)
    feed_rows_state  = gr.State([])
    possession_side  = gr.State("home")
    ball_side        = gr.State(None)

    # ── STAGE A: Authentication ───────────────────────────────────────
    with gr.Column(visible=True) as match_auth_section:
        gr.Markdown("### Access Verification")
        with gr.Row():
            match_uid_input = gr.Textbox(
                placeholder="Scan your RFID badge or enter an authorised token ID manually...",
                label="System Token ID",
                scale=5,
                elem_classes=["vkbd-target"],
            )
        match_login_btn = gr.Button("Submit Token", variant="primary", scale=1)
        match_auth_err  = gr.Markdown("", visible=False)
        with gr.Row():
            gr.HTML("")
            stage_a_refresh_btn = gr.Button("↻ Refresh page", variant="secondary", size="sm", scale=0, min_width=150)

    # ── STAGE B: Game Setup ───────────────────────────────────────────
    with gr.Column(visible=False) as match_setup_section:
        gr.Markdown("## Configure New Match Details")
        with gr.Row():
            gr.Markdown("#### HOME TEAM")
            gr.Markdown("#### AWAY TEAM")

        with gr.Row():
            with gr.Group():
                m_home_name  = gr.Dropdown(choices=[], label="Team Selection", allow_custom_value=True)
                m_home_color = gr.Radio(choices=[], label="Jersey Color", elem_classes=["jersey-color-menu"])
            with gr.Group():
                m_away_name  = gr.Dropdown(choices=[], label="Team Selection", allow_custom_value=True)
                m_away_color = gr.Radio(choices=[], label="Jersey Color", elem_classes=["jersey-color-menu"])

        with gr.Group():
            m_game_location = gr.Dropdown(choices=[], label="Location - Arena", allow_custom_value=True)
            m_manual_time   = gr.Textbox(
                label="Date & Time",
                placeholder="MM/DD HH:MM  —  leave blank to use now",
                elem_classes=["vkbd-target"],
            )
        m_setup_error    = gr.Markdown("", visible=False)
        m_start_game_btn = gr.Button("START GAME", variant="primary", size="md")

    # ── STAGE C: Active Match Dashboard ──────────────────────────────
    with gr.Column(visible=False) as match_active_dashboard:
        gr.HTML("<div id='rt-anchor-top'></div>")
        m_match_header = gr.HTML(value="")
        gr.HTML(
            "<p style='text-align:center;font-weight:700;font-size:1em;"
            "color:#e2e8f0;letter-spacing:1px;text-transform:uppercase;margin:4px 0 2px;'>SELECT QUARTER</p>"
        )
        match_quarter_select = gr.Radio(
            choices=["1st", "2nd", "Halftime", "3rd", "4th"],
            value="1st",
            show_label=False,
            interactive=True,
            elem_classes=["quarter-menu"],
        )
        gr.HTML("<div style='margin-bottom:14px;'></div>")

        with gr.Tabs():
            # ── Tab 1: Live Feed ──────────────────────────────────────
            with gr.TabItem("Live Feed"):
                gr.HTML("<div id='rt-anchor-main'></div>")
                with gr.Row():
                    m_arrow_display = gr.HTML(value=_render_possession_html("home", None, None, None))
                    with gr.Column(scale=0, min_width=150):
                        m_switch_jump = gr.Button("Switch Side",  variant="primary", size="sm")
                        m_delete_last = gr.Button("Delete Last",  variant="stop",    size="sm")
                with gr.Row():
                    with gr.Column(scale=4):
                        gr.HTML("<p style='margin:0 0 4px 0;font-weight:600;font-size:0.85em;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;'>Action Feed</p>")
                        m_live_feed_html = gr.HTML(value=_FEED_EMPTY_HTML)
                    with gr.Column(scale=0, min_width=150):
                        m_add_sub        = gr.Button("+ Substitution",  variant="secondary", elem_classes=["action-btn"])
                        m_add_foul       = gr.Button("+ Foul",          variant="secondary", elem_classes=["action-btn"])
                        m_add_violation  = gr.Button("+ 24s Violation", variant="secondary", elem_classes=["action-btn"])
                        m_add_ball_left  = gr.Button("+ Ball Left",     variant="secondary", elem_classes=["action-btn"])
                        m_add_ball_right = gr.Button("+ Ball Right",    variant="secondary", elem_classes=["action-btn"])
                        m_add_jump_ball  = gr.Button("+ Jump Ball",     variant="secondary", elem_classes=["action-btn"])
                        gr.HTML("<hr style='border:1px solid #334155;margin:1px 0;'/>")
                        m_clear_feed  = gr.Button("Clear Table",  variant="stop", elem_classes=["action-btn"])

                gr.HTML("<div style='margin-top:20px;'></div>")
                gr.HTML("<div id='rt-anchor-camera'></div>")
                with gr.Row():
                    gr.HTML("<p style='margin:0;font-weight:600;font-size:0.85em;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;'>AI Camera Feed</p>")
                    m_cam_status = gr.HTML("<p style='color:#94a3b8;font-size:0.9em;margin:0;text-align:right;'>● Off</p>")
                m_cam_toggle = gr.Button("▶ Start Camera", variant="primary", size="sm")
                m_cam_timer  = gr.Timer(value=0.05, active=False)
                gr.HTML("<div style='margin-top:2px;'></div>")
                m_cam_feed = gr.Image(label=None, interactive=False, show_label=False)

            # ── Tab 2: Statistics ─────────────────────────────────────
            with gr.TabItem("Statistics"):
                m_refresh_stats = gr.Button("Refresh Stats", variant="secondary")
                with gr.Row():
                    m_stats_q1 = gr.Dataframe(label="Q1", headers=["Stat", "Count"], interactive=False)
                    m_stats_q2 = gr.Dataframe(label="Q2", headers=["Stat", "Count"], interactive=False)
                gr.HTML("<p style='text-align:center;font-weight:600;font-size:1.2em;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;margin:6px 0 4px;'>Halftime</p>")
                with gr.Row():
                    m_stats_q3 = gr.Dataframe(label="Q3", headers=["Stat", "Count"], interactive=False)
                    m_stats_q4 = gr.Dataframe(label="Q4", headers=["Stat", "Count"], interactive=False)

        with gr.Row():
            gr.HTML("")
            match_reset_btn = gr.Button("GAME FINISHED", variant="stop", size="lg", scale=0, min_width=200)


    # ── Handlers ─────────────────────────────────────────────────────

    def _update_team_colors(selected_team_name: str, default: str = "Primary"):
        if not selected_team_name:
            return gr.update(choices=[], value=None)
        teams_data, err = _safe_get("teams")
        choices = ["Primary", "Secondary"]
        if err or not teams_data:
            return gr.update(choices=choices, value=default)
        for team in teams_data:
            if team.get("team_name") == selected_team_name:
                return gr.update(choices=choices, value=default)
        return gr.update(choices=choices, value=default)

    def _update_home_location(home_team_name: str):
        """Try to pre-select a location whose name contains a word from the home team name."""
        if not home_team_name:
            return gr.update()
        locations_data, err = _safe_get("locations")
        if err or not locations_data:
            return gr.update(label=f"Location - Arena ({home_team_name})")
        locations_list = [l["location_name"] for l in locations_data if "location_name" in l]
        words = [w for w in home_team_name.split() if len(w) >= 2]
        for word in words:
            for loc in locations_list:
                if word.lower() in loc.lower():
                    return gr.update(value=loc, label=f"Location - Arena ({word})")
        return gr.update(label=f"Location - Arena ({home_team_name})")

    def _on_home_name_change(n: str):
        return _update_team_colors(n, "Primary"), _update_home_location(n)

    m_home_name.change(_on_home_name_change,                          [m_home_name], [m_home_color, m_game_location])
    m_away_name.change(lambda n: _update_team_colors(n, "Secondary"), [m_away_name], [m_away_color])

    def _tab5_auth_check(uid: str):
        uid = uid.strip().upper()
        if not uid:
            return {match_auth_err: gr.update(value="!! Token field cannot be blank !!", visible=True)}

        user_data, err = _safe_get("authenticated_users")
        if err:
            return {match_auth_err: gr.update(value=f"❌ Connection Timeout: {err}", visible=True)}

        matched_user = next(
            (u for u in (user_data or []) if u["badge_uid"].strip().upper() == uid), None
        )
        if not matched_user:
            return {match_auth_err: gr.update(value="❌ Access Denied — Unregistered token.", visible=True)}

        state.add_hw_event("match_console_login", f"Console unlocked by {matched_user['user_name']}.")

        teams_data,     _ = _safe_get("teams")
        locations_data, _ = _safe_get("locations")
        teams_list     = [t["team_name"] for t in (teams_data     or []) if "team_name"     in t]
        locations_list = [l["location_name"] for l in (locations_data or []) if "location_name" in l]

        now_str = datetime.now().strftime("%m/%d %H:%M")
        return {
            match_auth_section:  gr.update(visible=False),
            match_setup_section: gr.update(visible=True),
            match_auth_err:      gr.update(visible=False),
            auth_user_id:        matched_user["id"],
            m_home_name:         gr.update(choices=teams_list, value=teams_list[0] if teams_list else None),
            m_away_name:         gr.update(choices=teams_list, value=teams_list[1] if len(teams_list) > 1 else None),
            m_game_location:     gr.update(choices=locations_list, value=locations_list[0] if locations_list else None),
            m_home_color:        _update_team_colors(teams_list[0] if teams_list else None, "Primary"),
            m_away_color:        _update_team_colors(teams_list[1] if len(teams_list) > 1 else None, "Secondary"),
            m_manual_time:       gr.update(placeholder=f"MM/DD HH:MM  —  leave blank to use now ({now_str})"),
        }

    def _tab5_start_match(home, home_c, away, away_c, loc, t_stamp, user_id):
        _EMPTY = (gr.update(),) * 8

        if not home or not away:
            return (*_EMPTY, gr.update(value="!! Team designations required !!", visible=True), gr.update(), gr.update(), gr.update())

        teams_data,     _ = _safe_get("teams")
        locations_data, _ = _safe_get("locations")
        home_team = next((t for t in (teams_data or []) if t.get("team_name") == home), None)
        away_team = next((t for t in (teams_data or []) if t.get("team_name") == away), None)
        home_id   = home_team["id"] if home_team else None
        away_id   = away_team["id"] if away_team else None
        loc_id    = next((l["id"] for l in (locations_data or []) if l["location_name"] == loc), None)

        if not all([home_id, away_id, loc_id]):
            return (*_EMPTY, gr.update(value="❌ Could not resolve team or location IDs.", visible=True), gr.update(), gr.update(), gr.update())

        home_hex = home_team.get("primary_color") if home_c == "Primary" else home_team.get("secondary_color", "#888888")
        away_hex = away_team.get("primary_color") if away_c == "Primary" else away_team.get("secondary_color", "#888888")

        def _parse_match_time(raw: str):
            raw = (raw or "").strip()
            if not raw:
                return datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), None
            try:
                dt = datetime.strptime(f"{datetime.now().year}/{raw}", "%Y/%m/%d %H:%M")
            except ValueError:
                return None, "Invalid date/time — use MM/DD HH:MM (e.g. 06/15 11:00)"
            if not (1 <= dt.month <= 12 and 1 <= dt.day <= 31):
                return None, "Date out of range — month 1-12, day 1-31"
            if not (0 <= dt.hour <= 23 and 0 <= dt.minute <= 59):
                return None, "Time out of range — hour 0-23, minute 0-59"
            return dt.strftime("%Y-%m-%dT%H:%M:00"), None

        parsed_time, time_err = _parse_match_time(t_stamp)
        if time_err:
            return (*_EMPTY, gr.update(value=f"!! {time_err} !!", visible=True), gr.update(), gr.update(), gr.update())

        res, err = _safe_post("games", {
            "datetime":     parsed_time,
            "id_home_team": home_id,
            "id_away_team": away_id,
            "id_location":  loc_id,
            "id_user":      user_id,
        })
        if err:
            return (*_EMPTY, gr.update(value=f"❌ Sync Failure: {err}", visible=True), gr.update(), gr.update(), gr.update())

        new_game_id = res.get("inserted_id") or res.get("id", int(time.time()))
        cutoff      = _current_max_id(new_game_id)
        header_html = (
            f"<h2 style='text-align:center;margin:0 0 4px 0;font-size:2em;"
            f"letter-spacing:1px;font-weight:bold;color:#e2e8f0;'>"
            f"{home.upper()} <span style='color:#94a3b8;font-weight:100;'>vs</span> {away.upper()}</h2>"
        )
        return (
            gr.update(visible=False),
            gr.update(visible=True),
            new_game_id,
            home, away,
            home_hex, away_hex,
            cutoff,
            gr.update(value="", visible=False),
            gr.update(value=header_html),
            gr.update(visible=True),
            gr.update(value=_render_possession_html("home", None, home_hex, away_hex, home_name=home, away_name=away)),
        )

    def _poll_feed(game_id, cutoff_id, current_rows):
        fetched = _fetch_feed_rows(game_id, cutoff_id)
        if fetched is None:
            return gr.update(), current_rows
        rows = _merge_rows(current_rows or [], fetched, cutoff_id)
        return gr.update(value=_rows_to_html(rows)), rows

    feed_timer = gr.Timer(value=cfg.data_refresh_interval_s, active=True)
    feed_timer.tick(_poll_feed, [active_game_id, feed_cutoff_id, feed_rows_state],
                    [m_live_feed_html, feed_rows_state], show_progress="hidden")

    def _tab5_clear_feed(game_id):
        return gr.update(value=_FEED_EMPTY_HTML), [], _current_max_id(game_id)

    m_clear_feed.click(_tab5_clear_feed, [active_game_id],
                       [m_live_feed_html, feed_rows_state, feed_cutoff_id])

    def _tab5_delete_last(game_id, cutoff_id, current_rows):
        if not current_rows:
            return gr.update(), current_rows
        _safe_delete(f"records/{int(current_rows[-1][0])}")
        updated = _fetch_feed_rows(game_id, cutoff_id) or []
        return gr.update(value=_rows_to_html(updated)), updated

    m_delete_last.click(_tab5_delete_last, [active_game_id, feed_cutoff_id, feed_rows_state],
                        [m_live_feed_html, feed_rows_state])

    def _post_record_and_merge(event_name, game_id, quarter, cutoff_id, current_rows):
        if not led._stub_mode:
            threading.Thread(
                target=lambda: [led.turn_on(), time.sleep(LED_SHINE_DURATION), led.turn_off()],
                daemon=True,
            ).start()
        classes_data, _ = _safe_get("action_types")
        id_class = next(
            (c["id"] for c in (classes_data or []) if c["class_name"] == event_name), None
        )
        if id_class is None:
            return None
        now = datetime.now()
        res, err = _safe_post("records", {
            "id_game":   int(game_id),
            "id_class":  id_class,
            "timestamp": now.strftime("%Y-%m-%dT%H:%M:%S"),
            "quarter":   QUARTER_MAP.get(quarter, 1),
        })
        if err:
            return None
        fetched = _fetch_feed_rows(game_id, cutoff_id) or []
        rows    = _merge_rows(current_rows or [], fetched, cutoff_id)
        new_id  = (res or {}).get("inserted_id")
        if new_id and not any(int(r[0]) == int(new_id) for r in rows):
            rows.append([str(new_id), event_name, now.strftime("%H:%M:%S")])
        return rows, now

    def _tab5_push_event(event_name, game_id, quarter, cutoff_id,
                         current_rows, jump_side, ball_side_val, hc, ac, hn, an):
        if not game_id:
            return gr.update(), current_rows, gr.update(), jump_side, ball_side_val
        result = _post_record_and_merge(event_name, game_id, quarter, cutoff_id, current_rows)
        if result is None:
            return gr.update(), current_rows, gr.update(), jump_side, ball_side_val
        rows, _ = result
        new_ball = "home" if event_name == "Ball Left" else ("away" if event_name == "Ball Right" else ball_side_val)
        return (gr.update(value=_rows_to_html(rows)), rows,
                gr.update(value=_render_possession_html(jump_side, new_ball, hc, ac, home_name=hn, away_name=an)),
                jump_side, new_ball)

    def _tab5_jump_ball_event(game_id, quarter, cutoff_id,
                              current_rows, jump_side, ball_side_val, hc, ac, hn, an):
        if not game_id:
            yield gr.update(), current_rows, gr.update(), jump_side, ball_side_val; return
        result = _post_record_and_merge("Jump ball", game_id, quarter, cutoff_id, current_rows)
        if result is None:
            yield gr.update(), current_rows, gr.update(), jump_side, ball_side_val; return
        rows, _ = result
        new_jump = "away" if jump_side == "home" else "home"
        yield (gr.update(value=_rows_to_html(rows)), rows,
               gr.update(value=_render_possession_html(jump_side, ball_side_val, hc, ac, animating=True, home_name=hn, away_name=an)),
               jump_side, ball_side_val)
        time.sleep(ANIM_JUMP_BLINK_SLEEP)
        yield (gr.update(), rows,
               gr.update(value=_render_possession_html(new_jump, ball_side_val, hc, ac, home_name=hn, away_name=an)),
               new_jump, ball_side_val)

    def _tab5_ball_side_event(event_name, game_id, quarter, cutoff_id,
                              current_rows, jump_side, ball_side_val, hc, ac, hn, an):
        if not game_id:
            yield gr.update(), current_rows, gr.update(), jump_side, ball_side_val; return
        result = _post_record_and_merge(event_name, game_id, quarter, cutoff_id, current_rows)
        if result is None:
            yield gr.update(), current_rows, gr.update(), jump_side, ball_side_val; return
        rows, _ = result
        new_ball = "home" if event_name == "Ball Left" else "away"
        yield (gr.update(value=_rows_to_html(rows)), rows,
               gr.update(value=_render_possession_html(jump_side, new_ball, hc, ac, ball_animating=new_ball, home_name=hn, away_name=an)),
               jump_side, new_ball)
        time.sleep(ANIM_BALL_BLINK_SLEEP)
        yield (gr.update(), rows,
               gr.update(value=_render_possession_html(jump_side, new_ball, hc, ac, home_name=hn, away_name=an)),
               jump_side, new_ball)

    def _tab5_switch_jump(jump_side, ball_side_val, hc, ac, hn, an):
        new_jump = "away" if jump_side == "home" else "home"
        return gr.update(value=_render_possession_html(new_jump, ball_side_val, hc, ac, home_name=hn, away_name=an)), new_jump

    _ADD_INPUTS  = [active_game_id, match_quarter_select, feed_cutoff_id, feed_rows_state,
                    possession_side, ball_side, home_team_color, away_team_color,
                    home_team_name, away_team_name]
    _ADD_OUTPUTS = [m_live_feed_html, feed_rows_state, m_arrow_display, possession_side, ball_side]

    m_add_sub.click(lambda *a: _tab5_push_event("Substitution",       *a), _ADD_INPUTS, _ADD_OUTPUTS)
    m_add_foul.click(lambda *a: _tab5_push_event("Foul",              *a), _ADD_INPUTS, _ADD_OUTPUTS)
    m_add_violation.click(lambda *a: _tab5_push_event("Shot-clock violation", *a), _ADD_INPUTS, _ADD_OUTPUTS)
    m_add_ball_left.click(lambda *a: (yield from _tab5_ball_side_event("Ball Left",  *a)), _ADD_INPUTS, _ADD_OUTPUTS)
    m_add_ball_right.click(lambda *a: (yield from _tab5_ball_side_event("Ball Right", *a)), _ADD_INPUTS, _ADD_OUTPUTS)
    m_add_jump_ball.click(lambda *a: (yield from _tab5_jump_ball_event(*a)), _ADD_INPUTS, _ADD_OUTPUTS)
    m_switch_jump.click(_tab5_switch_jump,
                        [possession_side, ball_side, home_team_color, away_team_color,
                         home_team_name, away_team_name],
                        [m_arrow_display, possession_side])

    # ── Camera ────────────────────────────────────────────────────────

    def _toggle_camera(game_id, quarter):
        if _cam_shared.get("active"):
            _cam_shared["active"] = False
            return ("<p style='color:#94a3b8;font-size:0.9em;margin:0;text-align:right;'>● Off</p>",
                    gr.update(value="▶ Start Camera", variant="primary"),
                    gr.update(active=False))
        _cam_shared.update({"active": True, "game_id": game_id, "quarter": quarter,
                             "last_insert": {}, "frame_rgb": None})
        threading.Thread(
            target=_camera_worker,
            args=(cfg.camera_device, cfg.camera_index, cfg.model_path,
                  max(cfg.confidence_threshold, CAM_CONFIDENCE_FLOOR)),
            daemon=True,
        ).start()
        return ("<p style='color:#22c55e;font-size:0.9em;margin:0;text-align:right;'>● Running</p>",
                gr.update(value="⏹ Stop Camera", variant="stop"),
                gr.update(active=True))

    def _poll_cam_frame(game_id, quarter, jump_side, ball_side_val, hc, ac, hn, an):
        _cam_shared["game_id"] = game_id
        _cam_shared["quarter"] = quarter
        frame  = _cam_shared.get("frame_rgb")
        events = _cam_shared["pending_events"]
        if not events:
            yield frame, gr.update(), jump_side, ball_side_val
            return
        _cam_shared["pending_events"] = []
        new_jump = jump_side
        new_ball = ball_side_val
        for event in events:
            if event == "Jump ball":
                new_jump_after = "away" if new_jump == "home" else "home"
                yield (frame, gr.update(value=_render_possession_html(new_jump, new_ball, hc, ac, animating=True, home_name=hn, away_name=an)), new_jump, new_ball)
                time.sleep(ANIM_JUMP_BLINK_SLEEP)
                new_jump = new_jump_after
            elif event in ("Ball Left", "Ball Right"):
                new_ball = "home" if event == "Ball Left" else "away"
                yield (frame, gr.update(value=_render_possession_html(new_jump, new_ball, hc, ac, ball_animating=new_ball, home_name=hn, away_name=an)), new_jump, new_ball)
                time.sleep(ANIM_BALL_BLINK_SLEEP)
        yield (frame, gr.update(value=_render_possession_html(new_jump, new_ball, hc, ac, home_name=hn, away_name=an)), new_jump, new_ball)

    _CAM_INPUTS  = [active_game_id, match_quarter_select, possession_side, ball_side,
                    home_team_color, away_team_color, home_team_name, away_team_name]
    _CAM_OUTPUTS = [m_cam_feed, m_arrow_display, possession_side, ball_side]

    m_cam_toggle.click(_toggle_camera, [active_game_id, match_quarter_select],
                       [m_cam_status, m_cam_toggle, m_cam_timer])
    m_cam_timer.tick(_poll_cam_frame, _CAM_INPUTS, _CAM_OUTPUTS, show_progress="hidden")

    # ── Statistics ────────────────────────────────────────────────────

    def _tab5_calc_metrics(game_id):
        if not game_id:
            return [], [], [], []
        all_events, _   = _safe_get("records")
        classes_data, _ = _safe_get("action_types")
        classes_map     = {c["id"]: c["class_name"] for c in (classes_data or [])}
        events = [ev for ev in (all_events or []) if ev.get("id_game") == int(game_id)]

        def _counts_for_quarter(q_num):
            counts = {"Ball Left": 0, "Ball Right": 0, "Substitution": 0,
                      "Jump ball": 0, "Foul": 0, "24s violation": 0}
            for ev in events:
                if ev.get("quarter") == q_num:
                    name = classes_map.get(ev.get("id_class"), "")
                    if name in counts:
                        counts[name] += 1
            return [[k, str(v)] for k, v in counts.items()]

        return _counts_for_quarter(1), _counts_for_quarter(2), _counts_for_quarter(3), _counts_for_quarter(4)

    m_refresh_stats.click(_tab5_calc_metrics, [active_game_id],
                          [m_stats_q1, m_stats_q2, m_stats_q3, m_stats_q4])

    # ── Game finished ─────────────────────────────────────────────────

    match_reset_btn.click(
        lambda: (gr.update(visible=True), gr.update(visible=False), gr.update(visible=False),
                 "", gr.update(visible=False)),
        None,
        [match_auth_section, match_setup_section, match_active_dashboard,
         match_uid_input, match_reset_btn],
    )

    # ── Auth wiring ───────────────────────────────────────────────────

    stage_a_refresh_btn.click(fn=None, inputs=[], outputs=[], js="() => window.location.reload()")

    match_login_btn.click(
        _tab5_auth_check, [match_uid_input],
        [match_auth_section, match_setup_section, match_auth_err, auth_user_id,
         m_home_name, m_away_name, m_game_location,
         m_home_color, m_away_color, m_manual_time],
    )

    m_start_game_btn.click(
        _tab5_start_match,
        [m_home_name, m_home_color, m_away_name, m_away_color,
         m_game_location, m_manual_time, auth_user_id],
        [match_setup_section, match_active_dashboard, active_game_id,
         home_team_name, away_team_name, home_team_color, away_team_color,
         feed_cutoff_id, m_setup_error, m_match_header, match_reset_btn, m_arrow_display],
    )

    # ── RFID hardware watcher ─────────────────────────────────────────

    def _sync_hardware_watcher_ticks(current_uid_val: str):
        uid = state.consume_rfid_match()
        if uid:
            auth_result = _tab5_auth_check(uid)
            return (
                uid,
                auth_result.get(match_auth_section,  gr.update()),
                auth_result.get(match_setup_section, gr.update()),
                auth_result.get(match_auth_err,      gr.update()),
                auth_result.get(auth_user_id,        gr.update()),
                auth_result.get(m_home_name,         gr.update()),
                auth_result.get(m_away_name,         gr.update()),
                auth_result.get(m_game_location,     gr.update()),
                auth_result.get(m_home_color,        gr.update()),
                auth_result.get(m_away_color,        gr.update()),
                auth_result.get(m_manual_time,       gr.update()),
            )
        return (current_uid_val,
                gr.update(), gr.update(), gr.update(), gr.update(),
                gr.update(), gr.update(), gr.update(),
                gr.update(), gr.update(), gr.update())

    gr.Timer(value=0.25, active=True).tick(
        _sync_hardware_watcher_ticks, [match_uid_input],
        [match_uid_input, match_auth_section, match_setup_section, match_auth_err,
         auth_user_id, m_home_name, m_away_name, m_game_location,
         m_home_color, m_away_color, m_manual_time],
    )
