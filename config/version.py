"""Configuration version management: history storage, switching, rollback."""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

_DB_PATH = Path(__file__).parent.parent / "data" / "config_versions.db"


def _get_db() -> sqlite3.Connection:
    """Get database connection, creating tables if needed."""
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS config_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version TEXT NOT NULL,
            patch INTEGER NOT NULL,
            config_yaml TEXT NOT NULL,
            actor TEXT,
            created_at TEXT NOT NULL,
            comment TEXT
        )
    """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_version ON config_versions(version, patch)"
    )
    conn.commit()
    return conn


def save_version(
    config: dict[str, Any],
    version: str | None = None,
    patch: int | None = None,
    actor: str | None = None,
    comment: str | None = None,
) -> tuple[str, int]:
    """Save a new config version and return (version, patch).

    If version/patch not provided, auto-increment from latest.
    """
    conn = _get_db()

    # Resolve version/patch
    if version is None or patch is None:
        row = conn.execute(
            "SELECT version, patch FROM config_versions ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row:
            last_ver, last_patch = row
            if version is None:
                version = last_ver
            if patch is None:
                patch = last_patch + 1
        else:
            if version is None:
                version = "1.0"
            if patch is None:
                patch = 1

    # Serialize config
    config_yaml = yaml.safe_dump(config, allow_unicode=True)

    # Insert
    now = datetime.utcnow().isoformat()
    conn.execute(
        "INSERT INTO config_versions "
        "(version, patch, config_yaml, actor, created_at, comment) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (version, patch, config_yaml, actor, now, comment),
    )
    conn.commit()
    conn.close()

    # Audit log
    try:
        from ..audit.writer import AuditWriter

        aw = AuditWriter()
        aw.write(
            event_type="config_version_saved",
            actor=actor or "system",
            action="save_config_version",
            result="success",
            extra={
                "version": version,
                "patch": patch,
                "comment": comment,
            },
        )
    except Exception:
        pass  # Audit failure not fatal

    return version, patch


def load_version(version: str, patch: int) -> dict[str, Any] | None:
    """Load a specific config version. Returns None if not found."""
    conn = _get_db()
    row = conn.execute(
        "SELECT config_yaml FROM config_versions WHERE version=? AND patch=?",
        (version, patch),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return yaml.safe_load(row[0])


def list_versions() -> list[dict[str, Any]]:
    """List all config versions."""
    conn = _get_db()
    rows = conn.execute(
        "SELECT version, patch, actor, created_at, comment FROM config_versions "
        "ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return [
        {
            "version": r[0],
            "patch": r[1],
            "actor": r[2],
            "created_at": r[3],
            "comment": r[4],
        }
        for r in rows
    ]


def switch_version(
    version: str, patch: int, actor: str | None = None
) -> dict[str, Any] | None:
    """Switch to a specific version and return its config."""
    config = load_version(version, patch)
    if config is None:
        return None

    try:
        from ..audit.writer import AuditWriter

        aw = AuditWriter()
        aw.write(
            event_type="config_version_switched",
            actor=actor or "system",
            action="switch_config_version",
            result="success",
            extra={
                "version": version,
                "patch": patch,
            },
        )
    except Exception:
        pass

    return config


def rollback(actor: str | None = None) -> dict[str, Any] | None:
    """Rollback to previous version. Returns the rolled-back config or None."""
    conn = _get_db()
    rows = conn.execute(
        "SELECT id, version, patch, config_yaml FROM config_versions "
        "ORDER BY id DESC LIMIT 2"
    ).fetchall()
    conn.close()

    if len(rows) < 2:
        return None  # No previous version

    # Delete current (latest)
    latest_id = rows[0][0]
    prev_config: dict[str, Any] = yaml.safe_load(rows[1][3])

    conn = _get_db()
    conn.execute("DELETE FROM config_versions WHERE id=?", (latest_id,))
    conn.commit()
    conn.close()

    prev_version, prev_patch = rows[1][1], rows[1][2]

    try:
        from ..audit.writer import AuditWriter

        aw = AuditWriter()
        aw.write(
            event_type="config_version_rollback",
            actor=actor or "system",
            action="rollback_config_version",
            result="success",
            extra={
                "rolled_back_to_version": prev_version,
                "rolled_back_to_patch": prev_patch,
            },
        )
    except Exception:
        pass

    return prev_config