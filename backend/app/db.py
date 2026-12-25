from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any, Sequence

# A schema of its own. Supabase puts the tables of the "public" schema on its public API.
POSTGRES_SCHEMA = "architec"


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


class PostgresDatabase:
    """The same interface as SqliteDatabase, for Postgres.

    Statements use "?" placeholders, and rows are read by column name. The first statement
    that is not a SELECT starts a transaction, which belongs to the current thread until commit().
    """

    def __init__(self, url: str) -> None:
        # Local development uses SQLite and does not need these packages.
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        self._local = threading.local()
        self._pool = ConnectionPool(
            url,
            # With no minimum, a hosted database can go to sleep when nobody uses the site.
            min_size=0,
            max_size=10,
            check=ConnectionPool.check_connection,
            # Transaction poolers, which many hosts supply, do not keep prepared statements.
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
            open=True,
        )

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        conn = getattr(self._local, "conn", None)
        if conn is None and sql.lstrip()[:6].upper() == "SELECT":
            with self._pool.connection() as conn:
                return self._run(conn, sql, params, first=True)

        first = conn is None
        if first:
            conn = self._local.conn = self._pool.getconn()
        try:
            return self._run(conn, sql, params, first=first)
        except Exception:
            self.rollback()
            raise

    def executescript(self, sql: str) -> None:
        with self._pool.connection() as conn:
            # Two servers can start at the same time during a release.
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (POSTGRES_SCHEMA,))
            conn.execute(f"CREATE SCHEMA IF NOT EXISTS {POSTGRES_SCHEMA}")
            self._run(conn, sql, (), first=True)

    def commit(self) -> None:
        conn = self._release()
        if conn is not None:
            try:
                conn.commit()
            finally:
                self._pool.putconn(conn)

    def rollback(self) -> None:
        conn = self._release()
        if conn is not None:
            try:
                conn.rollback()
            finally:
                self._pool.putconn(conn)

    def close(self) -> None:
        self.rollback()
        self._pool.close()

    def _release(self) -> Any:
        conn = getattr(self._local, "conn", None)
        self._local.conn = None
        return conn

    @staticmethod
    def _run(conn: Any, sql: str, params: Sequence[Any], *, first: bool) -> Any:
        if first:
            # For this transaction only, because a pooler can give the session to another client.
            conn.execute(f"SET LOCAL search_path TO {POSTGRES_SCHEMA}")
        if not params:
            return conn.execute(sql)
        return conn.execute(sql.replace("%", "%%").replace("?", "%s"), params)


Database = SqliteDatabase | PostgresDatabase


def connect(target: Path | str) -> Database:
    """Open a Postgres database for a postgres:// URL, or a SQLite database for a path."""
    if isinstance(target, str) and target.startswith(("postgres://", "postgresql://")):
        return PostgresDatabase(target)
    return SqliteDatabase(Path(target))


def init_db(conn: Database) -> None:
    # Both databases must accept this SQL.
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

        -- Without these, each request reads the rows of all audits.
        CREATE INDEX IF NOT EXISTS uploaded_document_audit ON uploaded_document (audit_id);
        CREATE INDEX IF NOT EXISTS utility_reading_raw_audit ON utility_reading_raw (audit_id);
        CREATE INDEX IF NOT EXISTS utility_reading_normalized_audit ON utility_reading_normalized (audit_id);
        CREATE INDEX IF NOT EXISTS weather_monthly_features_audit ON weather_monthly_features (audit_id);
        CREATE INDEX IF NOT EXISTS diagnostic_hypothesis_audit ON diagnostic_hypothesis (audit_id);
        CREATE INDEX IF NOT EXISTS ecm_recommendation_audit ON ecm_recommendation (audit_id);
        CREATE INDEX IF NOT EXISTS financial_projection_audit ON financial_projection (audit_id);
        CREATE INDEX IF NOT EXISTS visitor_event_visitor ON visitor_event (visitor, kind, created_at);
        CREATE INDEX IF NOT EXISTS visitor_event_time ON visitor_event (created_at);
        CREATE INDEX IF NOT EXISTS api_usage_time ON api_usage (created_at);
        """
    )
    if isinstance(conn, PostgresDatabase):
        return
    # SQLite databases from earlier versions have no access tokens. Their audits stay closed.
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(audit_run)")}
    if "access_token_hash" not in columns:
        conn.execute("ALTER TABLE audit_run ADD COLUMN access_token_hash TEXT")
    conn.commit()
