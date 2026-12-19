from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Optional

from .schemas import Account, ReviewStatus, ScenarioMeta, Transaction
from .simulator import BANKS, GeneratedScenario, GroundTruthEntry, build_all_scenarios

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "muletrace.db"


class DataStore:
    """SQLite-backed store with strict isolation of ground_truth from normal investigation queries."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._scenarios_cache: dict[str, ScenarioMeta] = {}
        self._accounts_cache: dict[str, dict[str, Account]] = {}
        self._tx_cache: dict[str, list[Transaction]] = {}
        self._init_db()
        self._ensure_seeded()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scenarios (
                    scenario_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    is_evaluation INTEGER NOT NULL,
                    is_benchmark INTEGER NOT NULL DEFAULT 0,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    default_at TEXT NOT NULL,
                    account_count INTEGER NOT NULL,
                    transaction_count INTEGER NOT NULL,
                    hero_account_id TEXT,
                    hero_merchant_id TEXT,
                    hero_flash_merchant_id TEXT,
                    hero_tx_id TEXT,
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

                -- Strictly isolated from investigation APIs and scoring pipelines.
                CREATE TABLE IF NOT EXISTS ground_truth (
                    scenario_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    is_planted_mule INTEGER NOT NULL,
                    pattern_id TEXT NOT NULL,
                    activation_time TEXT,
                    PRIMARY KEY (scenario_id, account_id)
                );

                -- Local durable analyst review notes (P1).
                CREATE TABLE IF NOT EXISTS analyst_notes (
                    scenario_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    note TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (scenario_id, account_id)
                );
                """
            )
            conn.commit()

    def _ensure_seeded(self) -> None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM scenarios").fetchone()
            existing = int(row["c"]) if row else 0
        if existing < 5:
            self.rebuild_seed_data()
        else:
            self._warm_caches()

    def rebuild_seed_data(self) -> None:
        scenarios: list[GeneratedScenario] = build_all_scenarios()
        with self._lock, self._connect() as conn:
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
                        scenario_id, name, description, seed, is_evaluation, is_benchmark,
                        start_time, end_time, default_at, account_count, transaction_count,
                        hero_account_id, hero_merchant_id, hero_flash_merchant_id, hero_tx_id, hero_scope_demo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sc.scenario_id, sc.name, sc.description, sc.seed,
                        int(sc.is_evaluation), int(sc.is_benchmark),
                        sc.start_time, sc.end_time, sc.default_at,
                        len(sc.accounts), len(sc.transactions),
                        sc.hero_account_id, sc.hero_merchant_id, sc.hero_flash_merchant_id,
                        sc.hero_tx_id, sc.hero_scope_demo,
                    ),
                )
                conn.executemany(
                    """
                    INSERT INTO accounts (scenario_id, account_id, bank_id, account_type, display_name, opened_at, category)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (a.scenario_id, a.account_id, a.bank_id, a.account_type, a.display_name, a.opened_at, a.category)
                        for a in sc.accounts
                    ],
                )
                conn.executemany(
                    """
                    INSERT INTO transactions (
                        scenario_id, transaction_id, sender_id, receiver_id, sender_bank, receiver_bank,
                        amount_paise, timestamp, channel, memo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            t.scenario_id, t.transaction_id, t.sender_id, t.receiver_id,
                            t.sender_bank, t.receiver_bank, t.amount_paise, t.timestamp,
                            t.channel, t.memo,
                        )
                        for t in sc.transactions
                    ],
                )
                conn.executemany(
                    """
                    INSERT INTO ground_truth (scenario_id, account_id, is_planted_mule, pattern_id, activation_time)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        (g.scenario_id, g.account_id, int(g.is_planted_mule), g.pattern_id, g.activation_time)
                        for g in sc.ground_truth
                    ],
                )
            conn.commit()
        self._warm_caches()

    def _warm_caches(self) -> None:
        self._scenarios_cache.clear()
        self._accounts_cache.clear()
        self._tx_cache.clear()
        with self._lock, self._connect() as conn:
            for r in conn.execute("SELECT * FROM scenarios ORDER BY is_evaluation ASC, is_benchmark ASC, scenario_id ASC").fetchall():
                meta = ScenarioMeta(
                    scenario_id=r["scenario_id"],
                    name=r["name"],
                    description=r["description"],
                    seed=r["seed"],
                    is_evaluation=bool(r["is_evaluation"]),
                    is_benchmark=bool(r["is_benchmark"]),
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
                    "SELECT * FROM accounts WHERE scenario_id = ?", (scenario_id,)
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
        """Must ONLY be called by backend/app/evaluation.py."""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ground_truth WHERE scenario_id = ?", (scenario_id,)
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

    def get_notes(self, scenario_id: str) -> dict[str, tuple[ReviewStatus, str, str]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT account_id, status, note, updated_at FROM analyst_notes WHERE scenario_id = ?",
                (scenario_id,),
            ).fetchall()
        return {r["account_id"]: (r["status"], r["note"], r["updated_at"]) for r in rows}

    def upsert_note(self, scenario_id: str, account_id: str, status: ReviewStatus, note: str) -> str:
        updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO analyst_notes (scenario_id, account_id, status, note, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(scenario_id, account_id) DO UPDATE SET
                    status = excluded.status,
                    note = excluded.note,
                    updated_at = excluded.updated_at
                """,
                (scenario_id, account_id, status, note, updated_at),
            )
            conn.commit()
        return updated_at
