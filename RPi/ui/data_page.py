"""
Data page — browse, add, update and delete records via the FastAPI backend.
"""
from __future__ import annotations

from datetime import datetime
import gradio as gr
import requests

from config import AppConfig
from ui.state import AppState

API = "http://localhost:8000"

# ── Helpers ───────────────────────────────────────────────────────────────────

def _get(endpoint: str, timeout: int = 4):
    try:
        r = requests.get(f"{API}/{endpoint}", timeout=timeout)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def _post(endpoint: str, payload: dict, timeout: int = 4):
    try:
        r = requests.post(f"{API}/{endpoint}", json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def _delete(endpoint: str, record_id, timeout: int = 4):
    try:
        r = requests.delete(f"{API}/{endpoint}/{record_id}", timeout=timeout)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


def _patch(endpoint: str, payload: dict, timeout: int = 4):
    try:
        r = requests.patch(f"{API}/{endpoint}", json=payload, timeout=timeout)
        r.raise_for_status()
        return r.json(), None
    except Exception as e:
        return None, str(e)


# ── Tab builders ──────────────────────────────────────────────────────────────

def _records_tab(cfg: AppConfig) -> None:
    gr.Markdown("### Records\nAll gesture detection events logged by the system.")

    df = gr.Dataframe(
        headers=["ID", "Timestamp", "Gesture", "Quarter", "Game ID"],
        datatype=["str", "str", "str", "str", "str"],
        value=[], interactive=False, wrap=True,
    )
    status = gr.Textbox(label="Status", value="", interactive=False)

    def _fetch():
        data, err = _get("records")
        if err:
            return [], f"❌ {err}"
        action_types, _ = _get("action_types")
        id_to_name = {a["id"]: a["class_name"] for a in (action_types or [])}
        rows = sorted(data, key=lambda x: x.get("id", 0), reverse=True)
        return [
            [str(r["id"]), str(r["timestamp"]),
             id_to_name.get(r["id_class"], f"Class {r['id_class']}"),
             str(r["quarter"]), str(r["id_game"])]
            for r in rows
        ], f"✅ {len(rows)} records loaded."

    with gr.Row():
        refresh_btn = gr.Button("Refresh", variant="secondary")

    timer = gr.Timer(value=cfg.data_refresh_interval_s, active=True)
    timer.tick(fn=_fetch, outputs=[df, status], show_progress="hidden")
    refresh_btn.click(fn=_fetch, outputs=[df, status])

    gr.Markdown("#### Add Record")
    with gr.Row():
        action_types_data, _ = _get("action_types")
        class_choices = [a["class_name"] for a in (action_types_data or [])] or \
                        ["Ball Left", "Ball Right", "Foul", "Jump Ball", "Shot-clock Violation", "Substitution"]
        add_class    = gr.Dropdown(choices=class_choices, label="Gesture class")
        add_quarter  = gr.Number(label="Quarter", value=1, minimum=1, maximum=4, precision=0)
        add_game_id  = gr.Number(label="Game ID", value=1, precision=0)
    add_btn = gr.Button("Add Record", variant="primary")

    def _add(class_name, quarter, game_id):
        action_types_data, _ = _get("action_types")
        name_to_id = {a["class_name"]: a["id"] for a in (action_types_data or [])}
        class_id = name_to_id.get(class_name, 1)
        payload = {
            "id_class": int(class_id),
            "timestamp": datetime.now().isoformat(),
            "quarter": int(quarter),
            "id_game": int(game_id),
        }
        result, err = _post("records", payload)
        if err:
            rows, _ = _fetch()
            return rows, f"❌ {err}"
        rows, _ = _fetch()
        return rows, f"✅ Record added (ID {result.get('inserted_id')})"

    add_btn.click(fn=_add, inputs=[add_class, add_quarter, add_game_id], outputs=[df, status])

    gr.Markdown("#### Delete Record")
    with gr.Row():
        del_id  = gr.Number(label="Record ID to delete", precision=0)
        del_btn = gr.Button("Delete", variant="stop")

    def _delete_record(record_id):
        _, err = _delete("records", int(record_id))
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Record {int(record_id)} deleted."

    del_btn.click(fn=_delete_record, inputs=[del_id], outputs=[df, status])


def _games_tab() -> None:
    gr.Markdown("### Games\nAll scheduled and completed games.")

    df = gr.Dataframe(
        headers=["ID", "Timestamp", "Home Team", "Away Team", "Location", "User"],
        datatype=["str", "str", "str", "str", "str", "str"],
        value=[], interactive=False, wrap=True,
    )
    status = gr.Textbox(label="Status", value="", interactive=False)

    def _fetch():
        data, err = _get("games")
        if err:
            return [], f"❌ {err}"
        rows = sorted(data, key=lambda x: x.get("id", 0), reverse=True)
        return [
            [str(r["id"]), str(r["timestamp"]), str(r["id_home_team"]),
             str(r["id_away_team"]), str(r["id_location"]), str(r["id_user"])]
            for r in rows
        ], f"✅ {len(rows)} games loaded."

    refresh_btn = gr.Button("Refresh", variant="secondary")
    refresh_btn.click(fn=_fetch, outputs=[df, status])
    gr.Timer(value=10.0, active=True).tick(fn=_fetch, outputs=[df, status], show_progress="hidden")

    gr.Markdown("#### Add Game")
    with gr.Row():
        g_home     = gr.Number(label="Home Team ID",  precision=0)
        g_away     = gr.Number(label="Away Team ID",  precision=0)
        g_location = gr.Number(label="Location ID",   precision=0)
        g_user     = gr.Number(label="User ID",       precision=0)
    add_btn = gr.Button("Add Game", variant="primary")

    def _add(home, away, location, user):
        payload = {
            "datetime": datetime.now().isoformat(),
            "id_home_team": int(home), "id_away_team": int(away),
            "id_location": int(location), "id_user": int(user),
        }
        result, err = _post("games", payload)
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Game added (ID {result.get('inserted_id')})"

    add_btn.click(fn=_add, inputs=[g_home, g_away, g_location, g_user], outputs=[df, status])

    gr.Markdown("#### Delete Game")
    with gr.Row():
        del_id  = gr.Number(label="Game ID to delete", precision=0)
        del_btn = gr.Button("Delete", variant="stop")

    def _delete_game(gid):
        _, err = _delete("games", int(gid))
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Game {int(gid)} deleted."

    del_btn.click(fn=_delete_game, inputs=[del_id], outputs=[df, status])


def _teams_tab() -> None:
    gr.Markdown("### Teams")

    # Pre-load for initial dropdown population
    initial_data, _ = _get("teams")
    initial_rows = sorted(initial_data or [], key=lambda x: x.get("id", 0))
    initial_table = [
        [str(r["id"]), r["team_name"], r.get("primary_color", ""), r.get("secondary_color", "")]
        for r in initial_rows
    ]
    initial_names = [r["team_name"] for r in initial_rows]

    df = gr.Dataframe(
        headers=["ID", "Team Name", "Primary Color", "Secondary Color"],
        datatype=["str", "str", "str", "str"],
        value=initial_table, interactive=False, wrap=True,
    )
    status = gr.Textbox(label="Status", value=f"✅ {len(initial_rows)} teams loaded.", interactive=False)

    def _fetch():
        data, err = _get("teams")
        if err:
            return [], gr.update(choices=[]), f"❌ {err}"
        rows = sorted(data, key=lambda x: x.get("id", 0))
        names = [r["team_name"] for r in rows]
        table = [
            [str(r["id"]), r["team_name"],
             r.get("primary_color", ""), r.get("secondary_color", "")]
            for r in rows
        ]
        return table, gr.update(choices=names), f"✅ {len(rows)} teams loaded."

    refresh_btn = gr.Button("Refresh", variant="secondary")

    gr.Markdown("#### Add Team")
    with gr.Row():
        t_name      = gr.Textbox(label="Team Name")
        t_primary   = gr.ColorPicker(label="Primary Color",   value="#FF0000")
        t_secondary = gr.ColorPicker(label="Secondary Color", value="#000000")
    add_btn = gr.Button("Add Team", variant="primary")

    def _add(name, primary, secondary):
        result, err = _post("teams", {
            "team_name": name, "primary_color": primary, "secondary_color": secondary
        })
        table, dd_update, msg = _fetch()
        return table, dd_update, f"❌ {err}" if err else f"✅ Team '{name}' added."

    gr.Markdown("#### Update Team Colors")
    with gr.Row():
        u_name      = gr.Dropdown(choices=initial_names, label="Team to update", allow_custom_value=False)
        u_primary   = gr.ColorPicker(label="New Primary Color",   value="#FF0000")
        u_secondary = gr.ColorPicker(label="New Secondary Color", value="#000000")
    update_btn = gr.Button("Update Colors", variant="primary")

    add_btn.click(fn=_add, inputs=[t_name, t_primary, t_secondary],
                  outputs=[df, u_name, status])
    
    def _update(name, primary, secondary):
        _, err = _patch(f"Teams/{name}", {
            "primary_color": primary, "secondary_color": secondary
        })
        table, dd_update, msg = _fetch()
        return table, dd_update, f"❌ {err}" if err else f"✅ Team '{name}' colors updated."

    update_btn.click(fn=_update, inputs=[u_name, u_primary, u_secondary],
                     outputs=[df, u_name, status])

    gr.Markdown("#### Delete Team")
    with gr.Row():
        del_id  = gr.Number(label="Team ID to delete", precision=0)
        del_btn = gr.Button("Delete", variant="stop")

    def _delete_team(tid):
        _, err = _delete("teams", int(tid))
        table, dd_update, msg = _fetch()
        return table, dd_update, f"❌ {err}" if err else f"✅ Team {int(tid)} deleted."

    del_btn.click(fn=_delete_team, inputs=[del_id], outputs=[df, u_name, status])
    refresh_btn.click(fn=_fetch, outputs=[df, u_name, status])


def _action_types_tab() -> None:
    gr.Markdown("### Action Types\nThe gesture classes the model can detect.")

    df = gr.Dataframe(
        headers=["ID", "Class Name"],
        datatype=["str", "str"],
        value=[], interactive=False, wrap=True,
    )
    status = gr.Textbox(label="Status", value="", interactive=False)

    def _fetch():
        data, err = _get("action_types")
        if err:
            return [], f"❌ {err}"
        return [[str(r["id"]), r["class_name"]] for r in data], f"✅ {len(data)} action types."

    refresh_btn = gr.Button("Refresh", variant="secondary")
    refresh_btn.click(fn=_fetch, outputs=[df, status])

    gr.Markdown("#### Add Action Type")
    with gr.Row():
        at_name = gr.Textbox(label="Class Name")
        add_btn = gr.Button("Add", variant="primary")

    def _add(name):
        result, err = _post("action_types", {"class_name": name})
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Action type '{name}' added."

    add_btn.click(fn=_add, inputs=[at_name], outputs=[df, status])

    gr.Markdown("#### Delete Action Type")
    with gr.Row():
        del_id  = gr.Number(label="Action Type ID to delete", precision=0)
        del_btn = gr.Button("Delete", variant="stop")

    def _del(aid):
        _, err = _delete("action_types", int(aid))
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Action type {int(aid)} deleted."

    del_btn.click(fn=_del, inputs=[del_id], outputs=[df, status])


def _locations_tab() -> None:
    gr.Markdown("### Locations")

    df = gr.Dataframe(
        headers=["ID", "Location Name"],
        datatype=["str", "str"],
        value=[], interactive=False, wrap=True,
    )
    status = gr.Textbox(label="Status", value="", interactive=False)

    def _fetch():
        data, err = _get("locations")
        if err:
            return [], f"❌ {err}"
        return [[str(r["id"]), r["location_name"]] for r in data], f"✅ {len(data)} locations."

    refresh_btn = gr.Button("Refresh", variant="secondary")
    refresh_btn.click(fn=_fetch, outputs=[df, status])

    gr.Markdown("#### Add Location")
    with gr.Row():
        loc_name = gr.Textbox(label="Location Name")
        add_btn  = gr.Button("Add", variant="primary")

    def _add(name):
        result, err = _post("locations", {"location_name": name})
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Location '{name}' added."

    add_btn.click(fn=_add, inputs=[loc_name], outputs=[df, status])

    gr.Markdown("#### Delete Location")
    with gr.Row():
        del_id  = gr.Number(label="Location ID to delete", precision=0)
        del_btn = gr.Button("Delete", variant="stop")

    def _del(lid):
        _, err = _delete("locations", int(lid))
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ Location {int(lid)} deleted."

    del_btn.click(fn=_del, inputs=[del_id], outputs=[df, status])


def _users_tab() -> None:
    gr.Markdown("### Authenticated Users\nRFID badge holders authorised to use the system.")

    df = gr.Dataframe(
        headers=["ID", "Badge UID", "User Name"],
        datatype=["str", "str", "str"],
        value=[], interactive=False, wrap=True,
    )
    status = gr.Textbox(label="Status", value="", interactive=False)

    def _fetch():
        data, err = _get("authenticated_users")
        if err:
            return [], f"❌ {err}"
        return [[str(r["id"]), r["badge_uid"], r["user_name"]] for r in data], f"✅ {len(data)} users."

    refresh_btn = gr.Button("Refresh", variant="secondary")
    refresh_btn.click(fn=_fetch, outputs=[df, status])

    gr.Markdown("#### Add User")
    with gr.Row():
        u_badge = gr.Textbox(label="Badge UID (e.g. A1B2C3D4)")
        u_name  = gr.Textbox(label="User Name")
        add_btn = gr.Button("Add", variant="primary")

    def _add(badge, name):
        result, err = _post("authenticated_users", {"badge_uid": badge, "user_name": name})
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ User '{name}' added."

    add_btn.click(fn=_add, inputs=[u_badge, u_name], outputs=[df, status])

    gr.Markdown("#### Delete User")
    with gr.Row():
        del_id  = gr.Number(label="User ID to delete", precision=0)
        del_btn = gr.Button("Delete", variant="stop")

    def _del(uid):
        _, err = _delete("authenticated_users", int(uid))
        rows, _ = _fetch()
        return rows, f"❌ {err}" if err else f"✅ User {int(uid)} deleted."

    del_btn.click(fn=_del, inputs=[del_id], outputs=[df, status])


def _stats_tab() -> None:
    import pandas as pd

    gr.Markdown("### Statistics")

    # ── Helpers ───────────────────────────────────────────────────────
    def _load_game_choices():
        games, err = _get("games")
        teams, _   = _get("teams")
        if err or not games:
            return {}, ["No games found"]
        id_to_name = {t["id"]: t["team_name"] for t in (teams or [])}
        choices = {}
        for g in sorted(games, key=lambda x: x.get("id", 0)):
            home = id_to_name.get(g["id_home_team"], f"Team {g['id_home_team']}")
            away = id_to_name.get(g["id_away_team"], f"Team {g['id_away_team']}")
            label = f"{home} — {away} (Game {g['id']})"
            choices[label] = g["id"]
        return choices, list(choices.keys())

    def _load_data(game_id: int | None = None):
        records, err = _get("records")
        if err or not records:
            return None, err
        action_types, _ = _get("action_types")
        id_to_name = {a["id"]: a["class_name"] for a in (action_types or [])}
        if game_id is not None:
            records = [r for r in records if r.get("id_game") == game_id]
        for r in records:
            r["gesture"] = id_to_name.get(r["id_class"], f"Class {r['id_class']}")
        return records, None

    def _counts_df(records, quarter=None):
        filtered = [r for r in records if quarter is None or r.get("quarter") == quarter]
        counts: dict[str, int] = {}
        for r in filtered:
            counts[r["gesture"]] = counts.get(r["gesture"], 0) + 1
        if not counts:
            return pd.DataFrame({"Gesture": [], "Count": []})
        return pd.DataFrame([{"Gesture": k, "Count": v} for k, v in sorted(counts.items())])

    # ── Game selector ─────────────────────────────────────────────────
    initial_choices_map, initial_choice_list = _load_game_choices()

    gr.Markdown("#### Select Game")
    with gr.Row():
        game_dropdown = gr.Dropdown(
            choices=initial_choice_list,
            value=initial_choice_list[0] if initial_choice_list else None,
            label="Game",
            scale=3,
        )
        reload_games_btn = gr.Button("Reload games", variant="secondary", scale=1)

    def _reload_games():
        _, choices = _load_game_choices()
        return gr.update(choices=choices, value=choices[0] if choices else None)

    reload_games_btn.click(fn=_reload_games, outputs=[game_dropdown])

    # ── Overall chart ─────────────────────────────────────────────────
    gr.Markdown("#### Overall — All Quarters")
    overall_plot = gr.BarPlot(
        x="Gesture", y="Count",
        title="Detections per Gesture Class (All Quarters)",
        tooltip=["Gesture", "Count"], height=320,
    )
    with gr.Row():
        total_box   = gr.Textbox(label="Total detections",    value="—", interactive=False, scale=1)
        top_gesture = gr.Textbox(label="Most common gesture", value="—", interactive=False, scale=2)
        games_box   = gr.Textbox(label="Games in DB",         value="—", interactive=False, scale=1)
    overall_status = gr.Textbox(label="Status", value="", interactive=False)

    def _fetch_overall(selected_label: str):
        choices_map, _ = _load_game_choices()
        game_id = choices_map.get(selected_label)
        records, err = _load_data(game_id)
        if err or not records:
            empty = pd.DataFrame({"Gesture": [], "Count": []})
            return empty, "—", "—", "—", f"❌ {err or 'No data.'}"
        df = _counts_df(records)
        top = df.loc[df["Count"].idxmax(), "Gesture"] if not df.empty else "—"
        games, _ = _get("games")
        return df, str(len(records)), top, str(len(games or [])), f"✅ {len(records)} records for this game."

    refresh_btn = gr.Button("Refresh stats", variant="secondary")
    refresh_btn.click(fn=_fetch_overall, inputs=[game_dropdown],
                      outputs=[overall_plot, total_box, top_gesture, games_box, overall_status])
    game_dropdown.change(fn=_fetch_overall, inputs=[game_dropdown],
                         outputs=[overall_plot, total_box, top_gesture, games_box, overall_status])
    gr.Timer(value=15.0, active=True).tick(
        fn=_fetch_overall, inputs=[game_dropdown],
        outputs=[overall_plot, total_box, top_gesture, games_box, overall_status],
        show_progress="hidden",
    )

    # ── Per-quarter breakdown ─────────────────────────────────────────
    gr.Markdown("#### Per-Quarter Breakdown")
    QUARTER_LABELS = {
        1: ("Quarter 1", 1),
        2: ("Quarter 2", 2),
        3: ("Halftime",  3),
        4: ("Quarter 3", 4),
        5: ("Quarter 4", 5),
    }

    for _, (label, db_quarter) in QUARTER_LABELS.items():
        with gr.Accordion(label, open=False):
            q_plot = gr.BarPlot(
                x="Gesture", y="Count",
                title=f"{label} — Detections per Gesture",
                tooltip=["Gesture", "Count"], height=280,
            )
            q_status = gr.Textbox(label="Status", value="", interactive=False)
            q_btn    = gr.Button(f"Load {label} stats", variant="secondary")

            def _make_fetch(quarter=db_quarter, lbl=label):
                def _fetch_q(selected_label: str):
                    choices_map, _ = _load_game_choices()
                    game_id = choices_map.get(selected_label)
                    records, err = _load_data(game_id)
                    if err or not records:
                        return pd.DataFrame({"Gesture": [], "Count": []}), f"❌ {err or 'No data.'}"
                    df = _counts_df(records, quarter=quarter)
                    count = int(df["Count"].sum()) if not df.empty else 0
                    return df, f"✅ {count} detections in {lbl}."
                return _fetch_q

            q_btn.click(fn=_make_fetch(db_quarter, label),
                        inputs=[game_dropdown],
                        outputs=[q_plot, q_status])
            

            
# ── Entry point ───────────────────────────────────────────────────────────────

def build_data_tab(state: AppState, cfg: AppConfig) -> None:
    gr.Markdown("## Data")

    with gr.Tabs():
        with gr.Tab("Records"):
            _records_tab(cfg)
        with gr.Tab("Games"):
            _games_tab()
        with gr.Tab("Teams"):
            _teams_tab()
        with gr.Tab("Action Types"):
            _action_types_tab()
        with gr.Tab("Locations"):
            _locations_tab()
        with gr.Tab("Authenticated Users"):
            _users_tab()
        with gr.Tab("Statistics"):
            _stats_tab()