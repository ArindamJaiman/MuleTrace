from __future__ import annotations

import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Iterator, Optional

from .schemas import Account, ReviewStatus, ScenarioMeta, Transaction
from .simulator import BANKS, SCHEMA_VERSION, GeneratedScenario, GroundTruthEntry, build_all_scenarios

if os.environ.get("VERCEL"):
    # Vercel deployments have a read-only bundle and a writable, instance-local temp directory.
    DEFAULT_DB_PATH = Path(tempfile.gettempdir()) / f"muletrace-{SCHEMA_VERSION}.db"
else:
    DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "muletrace.db"


class DataStore:
    """Versioned SQLite store with isolated ground_truth and session-scoped analyst_notes."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._scenarios_cache: dict[str, ScenarioMeta] = {}
        self._accounts_cache: dict[str, dict[str, Account]] = {}
        self._tx_cache: dict[str, list[Transaction]] = {}
        self._init_db()
        self._ensure_seeded()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        try:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scenarios (
                    scenario_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    schema_version TEXT NOT NULL DEFAULT 'v2.0',
                    is_evaluation INTEGER NOT NULL,
                    is_benchmark INTEGER NOT NULL DEFAULT 0,
                    is_blind_challenge INTEGER NOT NULL DEFAULT 0,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    default_at TEXT NOT NULL,
                    account_count INTEGER NOT NULL,
                    transaction_count INTEGER NOT NULL,
                    hero_account_id TEXT,
                    hero_merchant_id TEXT,
                    hero_flash_merchant_id TEXT,
                    hero_tx_id TEXT,
                    hero_tx_at TEXT,
                    hero_scope_demo TEXT
                );

                CREATE TABLE IF NOT EXISTS accounts (
                    scenario_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    bank_id TEXT NOT NULL,
                    account_type TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    category TEXT,
                    PRIMARY KEY (scenario_id, account_id)
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    scenario_id TEXT NOT NULL,
                    transaction_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    receiver_id TEXT NOT NULL,
                    sender_bank TEXT NOT NULL,
                    receiver_bank TEXT NOT NULL,
                    amount_paise INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    memo TEXT,
                    PRIMARY KEY (scenario_id, transaction_id)
                );
                CREATE INDEX IF NOT EXISTS idx_tx_scenario_ts ON transactions(scenario_id, timestamp);

                CREATE TABLE IF NOT EXISTS ground_truth (
                    scenario_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    is_planted_mule INTEGER NOT NULL,
                    pattern_id TEXT NOT NULL,
                    activation_time TEXT,
                    PRIMARY KEY (scenario_id, account_id)
                );

                -- Session-isolated durable analyst review notes (never leaks across visitors)
                CREATE TABLE IF NOT EXISTS session_analyst_notes (
                    session_id TEXT NOT NULL,
                    scenario_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    note TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (session_id, scenario_id, account_id)
                );

                -- Session-isolated blind challenge choices
                CREATE TABLE IF NOT EXISTS session_challenge_choices (
                    session_id TEXT NOT NULL,
                    pair_id TEXT NOT NULL,
                    chosen_account_id TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (session_id, pair_id)
                );
                """
            )
            conn.commit()

    def _ensure_seeded(self) -> None:
        with self._lock, self._connect() as conn:
            ver_row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
            curr_ver = ver_row["value"] if ver_row else None
            cnt_row = conn.execute("SELECT COUNT(*) AS c FROM scenarios").fetchone()
            existing = int(cnt_row["c"]) if cnt_row else 0
        if curr_ver != SCHEMA_VERSION or existing < 6:
            self.rebuild_seed_data()
        else:
            self._warm_caches()

    def rebuild_seed_data(self) -> None:
        scenarios: list[GeneratedScenario] = build_all_scenarios()
        with self._lock, self._connect() as conn:
            # Drop old v1 schema tables safely if columns differ
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(scenarios)").fetchall()}
            if "schema_version" not in cols or "is_blind_challenge" not in cols or "hero_tx_at" not in cols:
                conn.executescript(
                    """
                    DROP TABLE IF EXISTS scenarios;
                    DROP TABLE IF EXISTS accounts;
                    DROP TABLE IF EXISTS transactions;
                    DROP TABLE IF EXISTS ground_truth;
                    """
                )
                self._init_db()
            conn.executescript(
                """
                DELETE FROM scenarios;
                DELETE FROM accounts;
                DELETE FROM transactions;
                DELETE FROM ground_truth;
                """
            )
            for sc in scenarios:
                conn.execute(
                    """
                    INSERT INTO scenarios (
                        scenario_id, name, description, seed, schema_version,
                        is_evaluation, is_benchmark, is_blind_challenge,
                        start_time, end_time, default_at, account_count, transaction_count,
                        hero_account_id, hero_merchant_id, hero_flash_merchant_id,
                        hero_tx_id, hero_tx_at, hero_scope_demo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sc.scenario_id, sc.name, sc.description, sc.seed, sc.schema_version,
                        int(sc.is_evaluation), int(sc.is_benchmark), int(sc.is_blind_challenge),
                        sc.start_time, sc.end_time, sc.default_at,
                        len(sc.accounts), len(sc.transactions),
                        sc.hero_account_id, sc.hero_merchant_id, sc.hero_flash_merchant_id,
                        sc.hero_tx_id, sc.hero_tx_at, sc.hero_scope_demo,
                    ),
                )
                conn.executemany(
                    "INSERT INTO accounts (scenario_id, account_id, bank_id, account_type, display_name, opened_at, category) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(a.scenario_id, a.account_id, a.bank_id, a.account_type, a.display_name, a.opened_at, a.category) for a in sc.accounts],
                )
                conn.executemany(
                    """
                    INSERT INTO transactions (
                        scenario_id, transaction_id, sender_id, receiver_id, sender_bank, receiver_bank,
                        amount_paise, timestamp, channel, memo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (t.scenario_id, t.transaction_id, t.sender_id, t.receiver_id, t.sender_bank, t.receiver_bank, t.amount_paise, t.timestamp, t.channel, t.memo)
                        for t in sc.transactions
                    ],
                )
                conn.executemany(
                    "INSERT INTO ground_truth (scenario_id, account_id, is_planted_mule, pattern_id, activation_time) VALUES (?, ?, ?, ?, ?)",
                    [(g.scenario_id, g.account_id, int(g.is_planted_mule), g.pattern_id, g.activation_time) for g in sc.ground_truth],
                )
            conn.execute(
                "INSERT INTO meta (key, value) VALUES ('schema_version', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (SCHEMA_VERSION,),
            )
            conn.commit()
        self._warm_caches()

    def _warm_caches(self) -> None:
        self._scenarios_cache.clear()
        self._accounts_cache.clear()
        self._tx_cache.clear()
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scenarios ORDER BY is_evaluation ASC, is_blind_challenge ASC, is_benchmark ASC, scenario_id ASC"
            ).fetchall()
            for r in rows:
                meta = ScenarioMeta(
                    scenario_id=r["scenario_id"],
                    name=r["name"],
                    description=r["description"],
                    seed=r["seed"],
                    schema_version=r["schema_version"],
                    is_evaluation=bool(r["is_evaluation"]),
                    is_benchmark=bool(r["is_benchmark"]),
                    is_blind_challenge=bool(r["is_blind_challenge"]),
                    start_time=r["start_time"],
                    end_time=r["end_time"],
                    default_at=r["default_at"],
                    account_count=r["account_count"],
                    transaction_count=r["transaction_count"],
                    banks=BANKS,
                    hero_account_id=r["hero_account_id"],
                    hero_merchant_id=r["hero_merchant_id"],
                    hero_flash_merchant_id=r["hero_flash_merchant_id"],
                    hero_tx_id=r["hero_tx_id"],
                    hero_tx_at=r["hero_tx_at"],
                    hero_scope_demo=r["hero_scope_demo"],
                )
                self._scenarios_cache[meta.scenario_id] = meta

    def list_scenarios(self) -> list[ScenarioMeta]:
        return list(self._scenarios_cache.values())

    def get_scenario(self, scenario_id: str) -> Optional[ScenarioMeta]:
        return self._scenarios_cache.get(scenario_id)

    def get_accounts(self, scenario_id: str) -> dict[str, Account]:
        if scenario_id not in self._accounts_cache:
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM accounts WHERE scenario_id = ? ORDER BY account_id ASC",
                    (scenario_id,),
                ).fetchall()
            self._accounts_cache[scenario_id] = {
                r["account_id"]: Account(
                    account_id=r["account_id"],
                    scenario_id=r["scenario_id"],
                    bank_id=r["bank_id"],
                    account_type=r["account_type"],
                    display_name=r["display_name"],
                    opened_at=r["opened_at"],
                    category=r["category"],
                )
                for r in rows
            }
        return self._accounts_cache[scenario_id]

    def get_transactions(self, scenario_id: str) -> list[Transaction]:
        if scenario_id not in self._tx_cache:
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM transactions WHERE scenario_id = ? ORDER BY timestamp ASC, transaction_id ASC",
                    (scenario_id,),
                ).fetchall()
            self._tx_cache[scenario_id] = [
                Transaction(
                    transaction_id=r["transaction_id"],
                    scenario_id=r["scenario_id"],
                    sender_id=r["sender_id"],
                    receiver_id=r["receiver_id"],
                    sender_bank=r["sender_bank"],
                    receiver_bank=r["receiver_bank"],
                    amount_paise=int(r["amount_paise"]),
                    timestamp=r["timestamp"],
                    channel=r["channel"],
                    memo=r["memo"],
                )
                for r in rows
            ]
        return self._tx_cache[scenario_id]

    def get_ground_truth_for_eval_only(self, scenario_id: str) -> dict[str, GroundTruthEntry]:
        """Must ONLY be called by evaluation/blind-reveal handlers — NEVER by features or scoring."""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ground_truth WHERE scenario_id = ? ORDER BY account_id ASC",
                (scenario_id,),
            ).fetchall()
        return {
            r["account_id"]: GroundTruthEntry(
                scenario_id=r["scenario_id"],
                account_id=r["account_id"],
                is_planted_mule=bool(r["is_planted_mule"]),
                pattern_id=r["pattern_id"],
                activation_time=r["activation_time"],
            )
            for r in rows
        }

    def get_notes(self, scenario_id: str, session_id: str = "default") -> dict[str, tuple[ReviewStatus, str, str]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT account_id, status, note, updated_at FROM session_analyst_notes WHERE session_id = ? AND scenario_id = ?",
                (session_id, scenario_id),
            ).fetchall()
        return {r["account_id"]: (r["status"], r["note"], r["updated_at"]) for r in rows}

    def upsert_note(self, scenario_id: str, account_id: str, status: ReviewStatus, note: str, session_id: str = "default") -> str:
        updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_analyst_notes (session_id, scenario_id, account_id, status, note, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id, scenario_id, account_id) DO UPDATE SET
                    status = excluded.status,
                    note = excluded.note,
                    updated_at = excluded.updated_at
                """,
                (session_id, scenario_id, account_id, status, note, updated_at),
            )
            conn.commit()
        return updated_at

    def reset_session_notes(self, scenario_id: str, session_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "DELETE FROM session_analyst_notes WHERE session_id = ? AND scenario_id = ?",
                (session_id, scenario_id),
            )
            conn.commit()

    def get_challenge_choices(self, session_id: str) -> dict[str, str]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT pair_id, chosen_account_id FROM session_challenge_choices WHERE session_id = ?",
                (session_id,),
            ).fetchall()
        return {r["pair_id"]: r["chosen_account_id"] for r in rows}

    def save_challenge_choice(self, session_id: str, pair_id: str, chosen_account_id: str) -> None:
        updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_challenge_choices (session_id, pair_id, chosen_account_id, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id, pair_id) DO UPDATE SET
                    chosen_account_id = excluded.chosen_account_id,
                    updated_at = excluded.updated_at
                """,
                (session_id, pair_id, chosen_account_id, updated_at),
            )
            conn.commit()

    def reset_challenge_choices(self, session_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM session_challenge_choices WHERE session_id = ?", (session_id,))
            conn.commit()
