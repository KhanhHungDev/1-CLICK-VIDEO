"""SQLite database manager stored inside app/data/studio.db."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import DB_PATH, DEFAULT_SETTINGS, ensure_directories
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    register_secret_for_redaction,
)


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    """Thread-safe SQLite wrapper for all studio state."""

    def __init__(self, db_path: Path | None = None) -> None:
        ensure_directories()
        self.db_path = db_path or DB_PATH
        self._lock = threading.RLock()
        self._init_schema()
        self._seed_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    is_secret INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    style_id TEXT NOT NULL DEFAULT 'b6_meme_story',
                    aspect_ratio TEXT NOT NULL DEFAULT '9:16',
                    resolution TEXT NOT NULL DEFAULT '1080p',
                    target_duration TEXT NOT NULL DEFAULT '60s',
                    tts_provider TEXT NOT NULL DEFAULT 'vieneu',
                    tts_voice TEXT NOT NULL DEFAULT 'Hải Đăng',
                    tts_speed REAL NOT NULL DEFAULT 1.05,
                    gemini_text_model TEXT NOT NULL DEFAULT 'gemini-2.5-flash',
                    voice_locked INTEGER NOT NULL DEFAULT 0,
                    ref_character_path TEXT DEFAULT '',
                    ref_product_path TEXT DEFAULT '',
                    ref_background_path TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'draft',
                    output_mp4_path TEXT DEFAULT '',
                    output_srt_path TEXT DEFAULT '',
                    thumbnail_path TEXT DEFAULT '',
                    publish_title TEXT DEFAULT '',
                    publish_description TEXT DEFAULT '',
                    error_message TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scenes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    scene_index INTEGER NOT NULL,
                    narration TEXT NOT NULL DEFAULT '',
                    visual_prompt TEXT NOT NULL DEFAULT '',
                    sfx_hint TEXT NOT NULL DEFAULT '',
                    is_hook INTEGER NOT NULL DEFAULT 0,
                    image_path TEXT DEFAULT '',
                    video_clip_path TEXT DEFAULT '',
                    audio_path TEXT DEFAULT '',
                    audio_text_hash TEXT DEFAULT '',
                    audio_duration REAL DEFAULT 0.0,
                    srt_path TEXT DEFAULT '',
                    sample_mp4_path TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    error_message TEXT DEFAULT '',
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS queue_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER,
                    prompt TEXT NOT NULL,
                    config_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'queued',
                    stop_for_review INTEGER NOT NULL DEFAULT 0,
                    progress_done INTEGER NOT NULL DEFAULT 0,
                    progress_total INTEGER NOT NULL DEFAULT 0,
                    error_message TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS assets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL, -- video | image | voice | bgm
                    name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS voice_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    provider TEXT NOT NULL DEFAULT 'vieneu',
                    voice_id TEXT NOT NULL,
                    ref_audio_path TEXT DEFAULT '',
                    ref_text TEXT DEFAULT '',
                    speed REAL NOT NULL DEFAULT 1.15,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS channel_analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_url TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    transcript TEXT DEFAULT '',
                    ai_ideas_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );
                """
            )

    def _seed_defaults(self) -> None:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, ?)",
                    (key, str(value), now),
                )

    # ── Settings & DPAPI Secrets ───────────────────────────────────────────
    def set_setting(self, key: str, value: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, is_secret, updated_at)
                VALUES (?, ?, 0, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, is_secret = 0, updated_at = excluded.updated_at
                """,
                (key, str(value), _now_iso()),
            )

    def get_setting(self, key: str, default: str = "") -> str:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ? AND is_secret = 0", (key,)
            ).fetchone()
            return row["value"] if row else default

    def get_all_settings(self) -> dict[str, str]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT key, value FROM settings WHERE is_secret = 0"
            ).fetchall()
            return {r["key"]: r["value"] for r in rows}

    def set_secret(self, key: str, plaintext: str) -> None:
        encrypted = encrypt_secret(plaintext, description=f"1ClickVideo:{key}") if plaintext else ""
        if plaintext:
            register_secret_for_redaction(plaintext)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, is_secret, updated_at)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, is_secret = 1, updated_at = excluded.updated_at
                """,
                (key, encrypted, _now_iso()),
            )

    def get_secret(self, key: str) -> str:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ? AND is_secret = 1", (key,)
            ).fetchone()
            if not row or not row["value"]:
                return ""
            plain = decrypt_secret(row["value"])
            if plain:
                register_secret_for_redaction(plain)
            return plain

    def has_secret(self, key: str) -> bool:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ? AND is_secret = 1", (key,)
            ).fetchone()
            return bool(row and row["value"])

    # ── Projects ───────────────────────────────────────────────────────────
    def create_project(
        self,
        title: str,
        prompt: str,
        style_id: str = "b6_meme_story",
        aspect_ratio: str = "9:16",
        resolution: str = "1080p",
        target_duration: str = "60s",
        tts_provider: str | None = None,
        tts_voice: str | None = None,
        tts_speed: float | None = None,
        gemini_text_model: str | None = None,
        ref_character_path: str = "",
        ref_product_path: str = "",
        ref_background_path: str = "",
    ) -> int:
        now = _now_iso()
        tts_provider = tts_provider or self.get_setting("tts_provider", "vieneu")
        tts_voice = tts_voice or self.get_setting("tts_voice", "Binh")
        tts_speed = tts_speed if tts_speed is not None else float(self.get_setting("tts_speed", "1.15"))
        gemini_text_model = gemini_text_model or self.get_setting("gemini_text_model", "gemini-2.5-flash")

        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO projects (
                    title, prompt, style_id, aspect_ratio, resolution, target_duration,
                    tts_provider, tts_voice, tts_speed, gemini_text_model,
                    ref_character_path, ref_product_path, ref_background_path,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
                """,
                (
                    title, prompt, style_id, aspect_ratio, resolution, target_duration,
                    tts_provider, tts_voice, tts_speed, gemini_text_model,
                    ref_character_path, ref_product_path, ref_background_path,
                    now, now,
                ),
            )
            return int(cur.lastrowid)

    def get_project(self, project_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return dict(row) if row else None

    def list_projects(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM projects ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def update_project(self, project_id: int, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = _now_iso()
        columns = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [project_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE projects SET {columns} WHERE id = ?", values)

    # ── Scenes ─────────────────────────────────────────────────────────────
    def replace_scenes(self, project_id: int, scenes: list[dict[str, Any]]) -> list[int]:
        now = _now_iso()
        ids: list[int] = []
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))
            for idx, sc in enumerate(scenes, start=1):
                cur = conn.execute(
                    """
                    INSERT INTO scenes (
                        project_id, scene_index, narration, visual_prompt, sfx_hint,
                        is_hook, status, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                    """,
                    (
                        project_id,
                        sc.get("scene_index", idx),
                        sc.get("narration", ""),
                        sc.get("visual_prompt", ""),
                        sc.get("sfx_hint", ""),
                        1 if sc.get("is_hook", idx == 1) else 0,
                        now,
                    ),
                )
                ids.append(int(cur.lastrowid))
        return ids

    def list_scenes(self, project_id: int) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
                (project_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_scene(self, scene_id: int, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = _now_iso()
        columns = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [scene_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE scenes SET {columns} WHERE id = ?", values)

    # ── Queue Jobs ─────────────────────────────────────────────────────────
    def add_queue_job(
        self,
        prompt: str,
        config: dict[str, Any],
        stop_for_review: bool = False,
        project_id: int | None = None,
    ) -> int:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO queue_jobs (
                    project_id, prompt, config_json, status, stop_for_review, created_at, updated_at
                ) VALUES (?, ?, ?, 'queued', ?, ?, ?)
                """,
                (
                    project_id,
                    prompt,
                    json.dumps(config, ensure_ascii=False),
                    1 if stop_for_review else 0,
                    now,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def list_queue_jobs(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM queue_jobs ORDER BY id ASC").fetchall()
            result = []
            for r in rows:
                item = dict(r)
                try:
                    item["config"] = json.loads(item["config_json"])
                except Exception:
                    item["config"] = {}
                result.append(item)
            return result

    def update_queue_job(self, job_id: int, **fields: Any) -> None:
        if not fields:
            return
        if "config" in fields:
            fields["config_json"] = json.dumps(fields.pop("config"), ensure_ascii=False)
        fields["updated_at"] = _now_iso()
        columns = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [job_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE queue_jobs SET {columns} WHERE id = ?", values)

    def delete_queue_job(self, job_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM queue_jobs WHERE id = ?", (job_id,))

    # ── Assets & Voice Profiles ────────────────────────────────────────────
    def add_asset(self, kind: str, name: str, file_path: str, metadata: dict[str, Any] | None = None) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO assets (kind, name, file_path, metadata_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (kind, name, file_path, json.dumps(metadata or {}, ensure_ascii=False), _now_iso()),
            )
            return int(cur.lastrowid)

    def list_assets(self, kind: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if kind:
                rows = conn.execute(
                    "SELECT * FROM assets WHERE kind = ? ORDER BY id DESC", (kind,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM assets ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def add_voice_profile(
        self,
        name: str,
        provider: str,
        voice_id: str,
        ref_audio_path: str = "",
        ref_text: str = "",
        speed: float = 1.15,
    ) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO voice_profiles (name, provider, voice_id, ref_audio_path, ref_text, speed, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name, provider, voice_id, ref_audio_path, ref_text, speed, _now_iso()),
            )
            return int(cur.lastrowid)

    def list_voice_profiles(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM voice_profiles ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def save_channel_analysis(
        self,
        source_url: str,
        title: str,
        metadata: dict[str, Any],
        transcript: str,
        ai_ideas: list[dict[str, Any]],
    ) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO channel_analyses (source_url, title, metadata_json, transcript, ai_ideas_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    source_url,
                    title,
                    json.dumps(metadata, ensure_ascii=False),
                    transcript,
                    json.dumps(ai_ideas, ensure_ascii=False),
                    _now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def list_channel_analyses(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM channel_analyses ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]
