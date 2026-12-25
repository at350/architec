from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any, Sequence


class SqliteDatabase:
    """One SQLite connection for each thread.

    Threads that share a connection also share its transaction and its statements, so
    a status request during an audit could make the audit fail.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._local = threading.local()
        self._connections: list[sqlite3.Connection] = []

    def _connection(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            # close() can run in a different thread.
            conn = sqlite3.connect(self._path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._local.conn = conn
            self._connections.append(conn)
        return conn

    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        try:
            return self._connection().execute(sql, params)
        except sqlite3.Error:
            # An open transaction keeps the database locked for the other threads.
            self.rollback()
            raise

    def executescript(self, sql: str) -> None:
        self._connection().executescript(sql)

    def commit(self) -> None:
        self._connection().commit()

    def rollback(self) -> None:
        self._connection().rollback()

    def close(self) -> None:
        for conn in self._connections:
            conn.close()


def connect(database_path: Path) -> SqliteDatabase:
    return SqliteDatabase(database_path)


def init_db(conn: SqliteDatabase) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS building_profile (
          building_id TEXT PRIMARY KEY,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_run (
          audit_id TEXT PRIMARY KEY,
          building_id TEXT NOT NULL,
          status TEXT NOT NULL,
          stage TEXT NOT NULL,
          progress INTEGER NOT NULL,
          warnings_json TEXT NOT NULL,
          error_text TEXT,
          metadata_json TEXT NOT NULL,
          access_token_hash TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS api_usage (
          usage_id TEXT PRIMARY KEY,
          model TEXT NOT NULL,
          input_tokens INTEGER NOT NULL,
          output_tokens INTEGER NOT NULL,
          cost_usd DOUBLE PRECISION NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS uploaded_document (
          document_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          filename TEXT NOT NULL,
          mime_type TEXT NOT NULL,
          storage_path TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS utility_reading_raw (
          reading_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS utility_reading_normalized (
          reading_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS weather_monthly_features (
          weather_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS peer_cluster_assignment (
          audit_id TEXT PRIMARY KEY,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS analytics_output (
          audit_id TEXT PRIMARY KEY,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS diagnostic_hypothesis (
          hypothesis_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ecm_recommendation (
          recommendation_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS financial_projection (
          projection_id TEXT PRIMARY KEY,
          audit_id TEXT NOT NULL,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS visitor_event (
          event_id TEXT PRIMARY KEY,
          kind TEXT NOT NULL,
          visitor TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_report (
          audit_id TEXT PRIMARY KEY,
          payload_json TEXT NOT NULL,
          created_at TEXT NOT NULL
        );
        """
    )
    # Databases from earlier versions have no access tokens. Their audits stay closed.
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(audit_run)")}
    if "access_token_hash" not in columns:
        conn.execute("ALTER TABLE audit_run ADD COLUMN access_token_hash TEXT")
    conn.commit()
