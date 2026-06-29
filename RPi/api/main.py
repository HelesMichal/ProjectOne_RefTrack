"""Kickoff FastAPI — health checks and PostgreSQL connectivity."""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status, Body
from pydantic import BaseModel, Field

# Load RPi/api/.env (local uvicorn). In Docker, compose env_file wins (no override).
_ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(_ENV_PATH)

app = FastAPI(title="CTAI Project One API", version="0.1.0")


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        msg = f"Missing {name} in RPi/api/.env — copy .env.example to .env and fill it in."
        raise RuntimeError(msg)
    return value


DATABASE_URL = _require_env("DATABASE_URL")


@contextmanager
def _db_connection() -> Iterator[Any]:
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "api"}


@app.get("/db-health")
def db_health() -> dict[str, Any]:
    """Verify the API container can reach PostgreSQL."""
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                row = cur.fetchone()
        return {
            "status": "ok",
            "database": "connected",
            "check": row[0] if row else None,
        }
    except Exception as exc:
        return {
            "status": "error",
            "database": "disconnected",
            "detail": str(exc),
        }

@app.get("/full-database")
def dump_whole_database() -> dict[str, Any]:
    """Dynamically fetches all tables and dumps their rows as a dictionary safely."""
    try:
        entire_db_dict = {}

        with _db_connection() as conn:
            with conn.cursor() as cur:
                # 1. Fetch all public base tables
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                      AND table_type = 'BASE TABLE';
                """)
                tables = [row[0] for row in cur.fetchall()]

                # 2. Loop through each table safely
                for table in tables:
                    query = sql.SQL("SELECT * FROM {}").format(sql.Identifier(table))
                    cur.execute(query)
                    rows = cur.fetchall()

                    columns = [desc[0] for desc in cur.description]

                    table_data = []
                    for row in rows:
                        row_dict = {}
                        for col_name, val in zip(columns, row):
                            if hasattr(val, 'isoformat'):  
                                val = val.isoformat()
                            elif type(val).__name__ == 'Decimal':  
                                val = float(val)
                            elif type(val).__name__ == 'UUID':  
                                val = str(val)
                            
                            row_dict[col_name] = val
                        
                        table_data.append(row_dict)

                    entire_db_dict[table] = table_data

        return {
            "status": "success",
            "total_tables": len(entire_db_dict),
            "data": entire_db_dict
        }

    except Exception as exc:
        return {
            "status": "error",
            "database": "failed_to_dump",
            "detail": str(exc)
        }


def _serialize_row(columns, row):
    row_dict = {}
    for col_name, val in zip(columns, row):
        if hasattr(val, 'isoformat'):
            val = val.isoformat()
        elif type(val).__name__ == 'Decimal':
            val = float(val)
        elif type(val).__name__ == 'UUID':
            val = str(val)
        row_dict[col_name] = val
    return row_dict


def generate_table_endpoints():
    """Queries the DB schema on startup and binds individual GET and DELETE endpoints for every table."""
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                      AND table_type = 'BASE TABLE';
                """)
                tables = [row[0] for row in cur.fetchall()]
    except Exception:
        return

    for table_name in tables:
        def make_get_route(t_name=table_name):
            @app.get(f"/{t_name}", tags=["Dynamic Tables"], summary=f"Get all items from {t_name}")
            def get_table_data():
                try:
                    with _db_connection() as conn:
                        with conn.cursor() as cur:
                            query = sql.SQL("SELECT * FROM {}").format(sql.Identifier(t_name))
                            cur.execute(query)
                            rows = cur.fetchall()
                            columns = [desc[0] for desc in cur.description]
                            return [_serialize_row(columns, row) for row in rows]
                except Exception as exc:
                    raise HTTPException(status_code=500, detail=f"Database error: {str(exc)}")
            return get_table_data

        def make_delete_route(t_name=table_name):
            @app.delete(f"/{t_name}/{{record_id}}", tags=["Dynamic Tables"], summary=f"Delete an item from {t_name} by ID")
            def delete_table_record(record_id: int | str):
                try:
                    with _db_connection() as conn:
                        with conn.cursor() as cur:
                            query = sql.SQL("DELETE FROM {} WHERE id = %s RETURNING id;").format(sql.Identifier(t_name))
                            cur.execute(query, (record_id,))
                            deleted_row = cur.fetchone()
                            conn.commit()
                            
                            if not deleted_row:
                                raise HTTPException(
                                    status_code=404, 
                                    detail=f"Record with id '{record_id}' not found in table '{t_name}'"
                                )
                                
                            return {"status": "success", "message": f"Record {record_id} deleted from {t_name}"}
                except HTTPException:
                    raise
                except Exception as exc:
                    raise HTTPException(status_code=500, detail=f"Database error: {str(exc)}")
            return delete_table_record

        make_get_route()
        make_delete_route()

generate_table_endpoints()


# --- Models ---
class RecordModel(BaseModel):
    id_class: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    quarter: int
    id_game: int

class GameModel(BaseModel):
    datetime: datetime
    id_home_team: int
    id_away_team: int
    id_location: int
    id_user: int

class TeamUpdateColorsModel(BaseModel):
    primary_color: str | None = None
    secondary_color: str | None = None


# --- Explicit API Endpoints ---

@app.post("/records", status_code=status.HTTP_201_CREATED, tags=["Create Records"])
def create_record(payload: dict[str, Any] = Body(..., example={
    "id_class": 1,
    "timestamp": "2026-06-04T12:00:00",
    "quarter": 1,
    "id_game": 1
})):
    """Add a new entry to the Records table."""
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO "records" (id_class, timestamp, quarter, id_game)
                    VALUES (%s, %s, %s, %s) RETURNING "id";
                """, (payload.get("id_class"), payload.get("timestamp"), payload.get("quarter"), payload.get("id_game")))
                new_id = cur.fetchone()[0]
                conn.commit()
                return {"status": "created", "table": "records", "inserted_id": new_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create record: {str(exc)}")


@app.post("/games", status_code=status.HTTP_201_CREATED, tags=["Create Records"])
def create_game(payload: dict[str, Any] = Body(..., example={
    "datetime": "2026-06-04T18:30:00",
    "id_home_team": 2,
    "id_away_team": 3,
    "id_location": 1,
    "id_user": 1
})):
    """Add a new entry to the Games table, dynamically looking for the right column string mappings."""
    try:
        incoming_time = payload.get("datetime") or payload.get("timestamp")
        
        if isinstance(incoming_time, str):
            incoming_time = incoming_time.replace("T", " ")
            dt_obj = datetime.fromisoformat(incoming_time)
        else:
            dt_obj = datetime.utcnow()

        with _db_connection() as conn:
            with conn.cursor() as cur:
                query = sql.SQL("""
                    INSERT INTO {} ({}, {}, {}, {}, {})
                    VALUES (%s, %s, %s, %s, %s) RETURNING {};
                """).format(
                    sql.Identifier("games"),
                    sql.Identifier("timestamp"),
                    sql.Identifier("id_home_team"),
                    sql.Identifier("id_away_team"),
                    sql.Identifier("id_location"),
                    sql.Identifier("id_user"),
                    sql.Identifier("id")
                )
                
                cur.execute(query, (
                    dt_obj, 
                    payload.get("id_home_team"), 
                    payload.get("id_away_team"), 
                    payload.get("id_location"), 
                    payload.get("id_user")
                ))
                
                new_id = cur.fetchone()[0]
                conn.commit()
                return {"status": "created", "table": "games", "inserted_id": new_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create game: {str(exc)}")


@app.post("/action_types", status_code=status.HTTP_201_CREATED, tags=["Create Records"])
def create_action_type(payload: dict[str, Any] = Body(..., example={"class_name": "Foul"})):
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO "action_types" (class_name)
                    VALUES (%s) RETURNING "id";
                """, (payload.get("class_name"),))
                new_id = cur.fetchone()[0]
                conn.commit()
                return {"status": "created", "table": "action_types", "inserted_id": new_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create action type: {str(exc)}")


@app.post("/teams", status_code=status.HTTP_201_CREATED, tags=["Create Records"])
def create_team(payload: dict[str, Any] = Body(..., example={
    "team_name": "Bulls", 
    "primary_color": "#FF0000", 
    "secondary_color": "#000000"
})):
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO "teams" (team_name, primary_color, secondary_color)
                    VALUES (%s, %s, %s) RETURNING "id";
                """, (payload.get("team_name"), payload.get("primary_color"), payload.get("secondary_color")))
                new_id = cur.fetchone()[0]
                conn.commit()
                return {"status": "created", "table": "teams", "inserted_id": new_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create team: {str(exc)}")


@app.patch("/Teams/{team_name}", status_code=status.HTTP_200_OK, tags=["Update Records"])
def update_team_colors(team_name: str, payload: TeamUpdateColorsModel):
    update_data = payload.dict(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields provided.")
        
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                update_pairs = []
                query_values = []
                for field_name, value in update_data.items():
                    update_pairs.append(sql.SQL("{} = %s").format(sql.Identifier(field_name)))
                    query_values.append(value)
                
                query_values.append(team_name)
                query = sql.SQL('UPDATE "teams" SET {} WHERE team_name = %s RETURNING "id";').format(
                    sql.SQL(', ').join(update_pairs)
                )
                cur.execute(query, query_values)
                updated_row = cur.fetchone()
                conn.commit()
                
                if not updated_row:
                    raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found.")
                    
                return {"status": "updated", "team_name": team_name}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/locations", status_code=status.HTTP_201_CREATED, tags=["Create Records"])
def create_location(payload: dict[str, Any] = Body(..., example={"location_name": "Chicago Arena"})):
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO "locations" (location_name)
                    VALUES (%s) RETURNING "id";
                """, (payload.get("location_name"),))
                new_id = cur.fetchone()[0]
                conn.commit()
                return {"status": "created", "table": "locations", "inserted_id": new_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create location: {str(exc)}")


@app.post("/authenticated_users", status_code=status.HTTP_201_CREATED, tags=["Create Records"])
def create_authenticated_user(payload: dict[str, Any] = Body(..., example={
    "badge_uid": "A1B2C3D4", 
    "user_name": "john_doe"
})):
    try:
        with _db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO "authenticated_users" (badge_uid, user_name)
                    VALUES (%s, %s) RETURNING "id";
                """, (payload.get("badge_uid"), payload.get("user_name")))
                new_id = cur.fetchone()[0]
                conn.commit()
                return {"status": "created", "table": "authenticated_users", "inserted_id": new_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create user: {str(exc)}")