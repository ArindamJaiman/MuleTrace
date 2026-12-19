"""Centralized boundary validation for all MuleTrace API endpoints."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException

ALL_BANK_IDS = ("ARAV", "INDUS", "KAVRI", "SOVRN")
ALL_BANK_SET = frozenset(ALL_BANK_IDS)
_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")


def parse_scope(scope: str) -> tuple[str, frozenset[str]]:
    """Normalize scope string into canonical label and bank frozenset.

    Supports:
      - 'shared' or all 4 banks -> ('shared', ALL_BANK_SET)
      - single bank e.g. 'INDUS' -> ('INDUS', {'INDUS'})
      - partial collaboration subset e.g. 'SOVRN,INDUS' -> ('INDUS,SOVRN', {'INDUS', 'SOVRN'})
    """
    raw = (scope or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Visibility scope cannot be empty.")
    if raw.lower() == "shared":
        return "shared", ALL_BANK_SET

    parts = [p.strip().upper() for p in raw.split(",") if p.strip()]
    if not parts:
        raise HTTPException(status_code=400, detail=f"Invalid scope '{scope}'.")
    unknown = [p for p in parts if p not in ALL_BANK_SET]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown bank(s) in scope: {', '.join(unknown)}. Valid banks: {', '.join(ALL_BANK_IDS)} or 'shared'.",
        )
    bank_set = frozenset(parts)
    if len(bank_set) == len(ALL_BANK_SET):
        return "shared", ALL_BANK_SET
    canonical = ",".join(sorted(bank_set))
    return canonical, bank_set


def validate_bank_filter(bank: Optional[str]) -> Optional[str]:
    if bank is None or bank.strip() == "" or bank.strip().upper() == "ALL":
        return None
    bu = bank.strip().upper()
    if bu not in ALL_BANK_SET:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported bank filter '{bank}'. Use ALL or one of {', '.join(ALL_BANK_IDS)}.",
        )
    return bu


def parse_timestamp_utc(
    raw: Optional[str],
    default_iso: str,
    start_iso: str,
    end_iso: str,
    allow_before_start: bool = False,
) -> str:
    """Strictly validate timezone-aware ISO-8601 UTC timestamp within scenario bounds."""
    target = default_iso if (raw is None or raw.strip() == "") else raw.strip()
    try:
        dt = datetime.fromisoformat(target.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid ISO-8601 timestamp '{target}'. Expected format like '2026-12-14T08:15:00Z'.",
        )
    if dt.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail=f"Timestamp '{target}' must include timezone offset (e.g. 'Z' or '+00:00').",
        )
    dt_utc = dt.astimezone(timezone.utc)
    start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    end_dt = datetime.fromisoformat(end_iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    if not allow_before_start and dt_utc < start_dt:
        raise HTTPException(
            status_code=400,
            detail=f"Timestamp '{target}' precedes scenario start ({start_iso}).",
        )
    if dt_utc > end_dt:
        raise HTTPException(
            status_code=400,
            detail=f"Timestamp '{target}' exceeds scenario end ({end_iso}).",
        )
    return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_session_id(raw: Optional[str]) -> str:
    if raw is None or raw.strip() == "":
        return "default"
    sid = raw.strip()
    if not _SESSION_RE.match(sid):
        raise HTTPException(
            status_code=400,
            detail="Invalid session identifier. Use 1-64 alphanumeric, dash, or underscore characters.",
        )
    return sid


def validate_safe_id(value: str, label: str = "identifier") -> str:
    v = (value or "").strip()
    if not _SAFE_ID_RE.match(v):
        raise HTTPException(status_code=400, detail=f"Invalid {label} format.")
    return v
