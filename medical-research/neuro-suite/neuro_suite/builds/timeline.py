"""Build 2 (Eliza, 0,1): Privacy-First Headache/Migraine & Med Timeline + 1-Page PDF.

Strictly zero-cloud local SQLite diary and Letter-size clinician visit-prep PDF
generator. Never imports any networking or HTTP libraries.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sqlite3
import sys
import textwrap
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import matplotlib as mpl
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    utc_now_iso,
)
from neuro_suite.core.validation import (
    ValidationError,
    validate_float_range,
    validate_int_range,
    validate_iso_timestamp,
    validate_nonempty_str,
)

BUILD_ID: str = "2"
SISTER: str = "Eliza"
COORDS: tuple[int, int] = (0, 1)
SUBCOMMAND: str = "timeline"

SCHEMA_VERSION = "1"

_ACUTE_MED_NAMES: frozenset[str] = frozenset(
    {
        "sumatriptan",
        "rimegepant",
        "rizatriptan",
        "ubrogepant",
        "zolmitriptan",
        "eletriptan",
        "naratriptan",
        "almotriptan",
        "frovatriptan",
        "lasmiditan",
        "ibuprofen",
        "naproxen",
        "acetaminophen",
        "ketorolac",
        "prochlorperazine",
        "metoclopramide",
        "zavegepant",
    }
)

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    (
        "phone number",
        re.compile(
            r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)[-.\s]?\d{3}[-.\s]?\d{4}|\d{3}[-.\s]\d{3}[-.\s]\d{4})(?!\d)"
        ),
    ),
    (
        "tagged personal identifier",
        re.compile(
            r"\b(?:dob|date\s+of\s+birth|mrn|patient\s+name|ssn|social\s+security)\s*[:=]\s*\S+",
            re.IGNORECASE,
        ),
    ),
)

_LABEL_RE = re.compile(r"^[A-Za-z0-9_.\- ]+$")


def _reject_pii(text: str, field_name: str) -> None:
    for pii_kind, pattern in _PII_PATTERNS:
        if pattern.search(text):
            raise ValidationError(
                f"{field_name} appears to contain prohibited personal PII ({pii_kind}). "
                "Use a non-PII study/case identifier only."
            )


def _clean_and_check_text(
    value: Any,
    field_name: str,
    *,
    allow_empty: bool = True,
    max_length: int = 500,
) -> str:
    if value is None:
        if allow_empty:
            return ""
        raise ValidationError(f"{field_name} must not be empty.")
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be a string, got {type(value).__name__}.")
    try:
        assert_no_em_dashes(value, context=field_name)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    cleaned = clean_str(value)
    if not allow_empty and not cleaned:
        raise ValidationError(f"{field_name} must not be empty.")
    if len(cleaned) > max_length:
        raise ValidationError(
            f"{field_name} exceeds maximum length of {max_length} characters (got {len(cleaned)})."
        )
    _reject_pii(cleaned, field_name)
    return cleaned


def _parse_iso_to_date(raw_ts: Any, field_name: str = "timestamp") -> tuple[str, str]:
    normalized = validate_iso_timestamp(raw_ts, name=field_name, allow_date_only=True)
    iso_for_parse = normalized
    if iso_for_parse.endswith("Z"):
        iso_for_parse = iso_for_parse[:-1] + "+00:00"
    if "T" in iso_for_parse or " " in iso_for_parse:
        dt = datetime.fromisoformat(iso_for_parse)
        event_date = dt.date().isoformat()
    else:
        event_date = date.fromisoformat(iso_for_parse).isoformat()
    return normalized, event_date


def _parse_triggers(raw_triggers: Any) -> list[str]:
    if raw_triggers is None or raw_triggers == "":
        return []
    if isinstance(raw_triggers, str):
        parts = [p.strip() for p in raw_triggers.split(",")]
    elif isinstance(raw_triggers, list):
        parts = []
        for item in raw_triggers:
            if not isinstance(item, str):
                raise ValidationError(
                    f"Each trigger must be a string, got {type(item).__name__}."
                )
            parts.append(item.strip())
    else:
        raise ValidationError(
            f"triggers must be a comma-separated string or list of strings, got {type(raw_triggers).__name__}."
        )
    cleaned_list: list[str] = []
    seen: set[str] = set()
    for part in parts:
        cleaned = _clean_and_check_text(part, "triggers", allow_empty=True, max_length=80)
        if cleaned:
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                cleaned_list.append(cleaned)
    return cleaned_list


def _validate_label(label: Any) -> str:
    s = validate_nonempty_str(label, name="label", max_length=64)
    cleaned = _clean_and_check_text(s, "label", allow_empty=False, max_length=64)
    if not _LABEL_RE.match(cleaned):
        raise ValidationError(
            "label may contain only letters, digits, spaces, '.', '_', and '-'."
        )
    return cleaned


def _validate_db_path(db: str | Path) -> Path:
    if isinstance(db, str):
        db = validate_nonempty_str(db, name="db")
    path = Path(db)
    if path.exists() and path.is_dir():
        raise ValidationError(f"Database path is a directory, not a file: {path}")
    return path


@contextlib.contextmanager
def _db_connection(db_path: Path, *, must_exist: bool) -> Iterator[sqlite3.Connection]:
    if db_path.exists() and db_path.is_dir():
        raise ValidationError(f"Database path is a directory: {db_path}")
    if must_exist and not db_path.is_file():
        raise ValidationError(
            f"Timeline database not found at {db_path}. "
            f"Run 'neuro-suite timeline init --db {db_path}' first."
        )
    if not must_exist:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise RuntimeError(f"Failed to prepare database directory {db_path.parent}: {exc}") from exc

    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        if must_exist:
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            required = {"headache_events", "medication_events", "timeline_meta"}
            if not required.issubset(tables):
                raise ValidationError(
                    f"Database {db_path} is not initialized for neuro-suite timeline. "
                    f"Run 'neuro-suite timeline init --db {db_path}' first."
                )
        yield conn
    except ValidationError:
        raise
    except sqlite3.Error as exc:
        raise RuntimeError(f"SQLite database error at {db_path}: {exc}") from exc
    finally:
        if conn is not None:
            conn.close()


def init_db(db_path: str | Path) -> dict[str, Any]:
    """Initialize local zero-cloud SQLite timeline database (idempotent)."""
    path = _validate_db_path(db_path)
    with _db_connection(path, must_exist=False) as conn:
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS timeline_meta (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS headache_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        event_date TEXT NOT NULL,
                        severity REAL NOT NULL CHECK (severity >= 0.0 AND severity <= 10.0),
                        aura INTEGER NOT NULL DEFAULT 0 CHECK (aura IN (0, 1)),
                        triggers_json TEXT NOT NULL DEFAULT '[]',
                        notes TEXT NOT NULL DEFAULT '',
                        created_utc TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS medication_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        event_date TEXT NOT NULL,
                        drug TEXT NOT NULL,
                        dose TEXT NOT NULL,
                        taper_day INTEGER NULL CHECK (taper_day IS NULL OR taper_day >= 1),
                        notes TEXT NOT NULL DEFAULT '',
                        created_utc TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_headache_date ON headache_events(event_date, timestamp)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_med_date ON medication_events(event_date, timestamp)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_med_drug ON medication_events(drug)"
                )
                conn.execute(
                    "INSERT OR IGNORE INTO timeline_meta(key, value) VALUES (?, ?)",
                    ("schema_version", SCHEMA_VERSION),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO timeline_meta(key, value) VALUES (?, ?)",
                    ("initialized_utc", utc_now_iso()),
                )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to initialize SQLite schema: {exc}") from exc
    return {
        "action": "init",
        "db_path": str(path),
        "schema_version": SCHEMA_VERSION,
        "zero_cloud": True,
    }


def _prepare_headache_record(
    *,
    timestamp: Any,
    severity: Any,
    aura: Any = False,
    triggers: Any = "",
    notes: Any = "",
) -> tuple[str, str, float, int, str, str, str]:
    norm_ts, event_date = _parse_iso_to_date(timestamp, "timestamp")
    sev = float(validate_float_range(severity, 0.0, 10.0, name="severity"))
    if not isinstance(aura, bool):
        raise ValidationError(f"aura must be a boolean, got {type(aura).__name__}.")
    trigger_list = _parse_triggers(triggers)
    cleaned_notes = _clean_and_check_text(notes, "notes", allow_empty=True, max_length=500)
    return (
        norm_ts,
        event_date,
        sev,
        1 if aura else 0,
        json.dumps(trigger_list, ensure_ascii=False),
        cleaned_notes,
        utc_now_iso(),
    )


def _prepare_med_record(
    *,
    timestamp: Any,
    drug: Any,
    dose: Any,
    taper_day: Any = None,
    notes: Any = "",
) -> tuple[str, str, str, str, int | None, str, str]:
    norm_ts, event_date = _parse_iso_to_date(timestamp, "timestamp")
    drug_str = validate_nonempty_str(drug, name="drug", max_length=120)
    cleaned_drug = _clean_and_check_text(drug_str, "drug", allow_empty=False, max_length=120)
    dose_str = validate_nonempty_str(dose, name="dose", max_length=120)
    cleaned_dose = _clean_and_check_text(dose_str, "dose", allow_empty=False, max_length=120)
    parsed_taper: int | None = None
    if taper_day is not None:
        parsed_taper = validate_int_range(taper_day, 1, 3650, name="taper_day")
    cleaned_notes = _clean_and_check_text(notes, "notes", allow_empty=True, max_length=500)
    return (
        norm_ts,
        event_date,
        cleaned_drug,
        cleaned_dose,
        parsed_taper,
        cleaned_notes,
        utc_now_iso(),
    )


def log_headache(
    db_path: str | Path,
    *,
    timestamp: Any,
    severity: Any,
    aura: bool = False,
    triggers: Any = "",
    notes: Any = "",
) -> dict[str, Any]:
    """Log one validated headache/migraine event into the local timeline SQLite DB."""
    path = _validate_db_path(db_path)
    record = _prepare_headache_record(
        timestamp=timestamp,
        severity=severity,
        aura=aura,
        triggers=triggers,
        notes=notes,
    )
    with _db_connection(path, must_exist=True) as conn:
        try:
            with conn:
                cur = conn.execute(
                    """
                    INSERT INTO headache_events
                        (timestamp, event_date, severity, aura, triggers_json, notes, created_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    record,
                )
                row_id = cur.lastrowid
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to insert headache event: {exc}") from exc
    return {
        "action": "log-headache",
        "id": row_id,
        "timestamp": record[0],
        "event_date": record[1],
        "severity": record[2],
        "aura": bool(record[3]),
        "triggers": json.loads(record[4]),
    }


def log_med(
    db_path: str | Path,
    *,
    timestamp: Any,
    drug: Any,
    dose: Any,
    taper_day: Any = None,
    notes: Any = "",
) -> dict[str, Any]:
    """Log one validated medication event into the local timeline SQLite DB."""
    path = _validate_db_path(db_path)
    record = _prepare_med_record(
        timestamp=timestamp,
        drug=drug,
        dose=dose,
        taper_day=taper_day,
        notes=notes,
    )
    with _db_connection(path, must_exist=True) as conn:
        try:
            with conn:
                cur = conn.execute(
                    """
                    INSERT INTO medication_events
                        (timestamp, event_date, drug, dose, taper_day, notes, created_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    record,
                )
                row_id = cur.lastrowid
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to insert medication event: {exc}") from exc
    return {
        "action": "log-med",
        "id": row_id,
        "timestamp": record[0],
        "event_date": record[1],
        "drug": record[2],
        "dose": record[3],
        "taper_day": record[4],
    }


def import_json_file(db_path: str | Path, input_path: str | Path) -> dict[str, Any]:
    """Atomically validate and import headache/medication events from a local JSON file."""
    db_file = _validate_db_path(db_path)
    if isinstance(input_path, str):
        input_path = validate_nonempty_str(input_path, name="input")
    src = Path(input_path)
    if not src.is_file():
        raise ValidationError(f"Import JSON file not found: {src}")

    try:
        raw_text = src.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Failed to read import JSON file {src}: {exc}") from exc

    assert_no_em_dashes(raw_text, context=str(src))
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Malformed JSON in {src}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValidationError("Import JSON root must be an object.")

    case_id = data.get("case_id")
    if case_id is not None:
        _validate_label(case_id)

    if "headache_events" not in data and "medication_events" not in data:
        raise ValidationError(
            "Import JSON must contain 'headache_events' and/or 'medication_events'."
        )

    raw_headaches = data.get("headache_events", [])
    raw_meds = data.get("medication_events", [])
    if not isinstance(raw_headaches, list) or not isinstance(raw_meds, list):
        raise ValidationError("'headache_events' and 'medication_events' must be JSON lists.")

    prepared_headaches: list[tuple[str, str, float, int, str, str, str]] = []
    for idx, item in enumerate(raw_headaches):
        if not isinstance(item, dict):
            raise ValidationError(f"headache_events[{idx}] must be a JSON object.")
        if "timestamp" not in item or "severity" not in item:
            raise ValidationError(
                f"headache_events[{idx}] requires 'timestamp' and 'severity'."
            )
        aura_val = item.get("aura", False)
        if not isinstance(aura_val, bool):
            raise ValidationError(
                f"headache_events[{idx}].aura must be a boolean, got {type(aura_val).__name__}."
            )
        prepared_headaches.append(
            _prepare_headache_record(
                timestamp=item["timestamp"],
                severity=item["severity"],
                aura=aura_val,
                triggers=item.get("triggers", []),
                notes=item.get("notes", ""),
            )
        )

    prepared_meds: list[tuple[str, str, str, str, int | None, str, str]] = []
    for idx, item in enumerate(raw_meds):
        if not isinstance(item, dict):
            raise ValidationError(f"medication_events[{idx}] must be a JSON object.")
        if "timestamp" not in item or "drug" not in item or "dose" not in item:
            raise ValidationError(
                f"medication_events[{idx}] requires 'timestamp', 'drug', and 'dose'."
            )
        prepared_meds.append(
            _prepare_med_record(
                timestamp=item["timestamp"],
                drug=item["drug"],
                dose=item["dose"],
                taper_day=item.get("taper_day"),
                notes=item.get("notes", ""),
            )
        )

    with _db_connection(db_file, must_exist=True) as conn:
        try:
            with conn:
                if case_id is not None:
                    conn.execute(
                        "INSERT OR REPLACE INTO timeline_meta(key, value) VALUES (?, ?)",
                        ("case_id", str(case_id)),
                    )
                conn.executemany(
                    """
                    INSERT INTO headache_events
                        (timestamp, event_date, severity, aura, triggers_json, notes, created_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    prepared_headaches,
                )
                conn.executemany(
                    """
                    INSERT INTO medication_events
                        (timestamp, event_date, drug, dose, taper_day, notes, created_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    prepared_meds,
                )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Atomic JSON import failed: {exc}") from exc

    return {
        "action": "import-json",
        "db_path": str(db_file),
        "input_path": str(src),
        "imported_headache_events": len(prepared_headaches),
        "imported_medication_events": len(prepared_meds),
    }


def _is_acute_med(drug: str, notes: str) -> bool:
    drug_l = drug.strip().lower()
    if drug_l in _ACUTE_MED_NAMES:
        return True
    notes_l = notes.lower()
    if ("acute" in notes_l or "rescue" in notes_l) and not any(
        k in notes_l for k in ("prophylaxis", "maintenance", "taper")
    ):
        return True
    return False


def _load_window_rows(
    db_path: Path,
    days: int | None,
) -> tuple[str | None, str | None, int, list[sqlite3.Row], list[sqlite3.Row]]:
    with _db_connection(db_path, must_exist=True) as conn:
        try:
            h_rows = conn.execute(
                """
                SELECT id, timestamp, event_date, severity, aura, triggers_json, notes
                FROM headache_events
                ORDER BY event_date ASC, timestamp ASC, id ASC
                """
            ).fetchall()
            m_rows = conn.execute(
                """
                SELECT id, timestamp, event_date, drug, dose, taper_day, notes
                FROM medication_events
                ORDER BY event_date ASC, timestamp ASC, id ASC
                """
            ).fetchall()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Failed to query timeline events: {exc}") from exc

    all_dates = [r["event_date"] for r in h_rows] + [r["event_date"] for r in m_rows]
    if not all_dates:
        return None, None, 0, [], []

    min_date_str = min(all_dates)
    max_date_str = max(all_dates)
    max_d = date.fromisoformat(max_date_str)
    if days is not None:
        start_d = max_d - timedelta(days=days - 1)
        start_str = start_d.isoformat()
    else:
        start_d = date.fromisoformat(min_date_str)
        start_str = min_date_str
    end_str = max_date_str
    span_days = (max_d - start_d).days + 1

    filtered_h = [r for r in h_rows if start_str <= r["event_date"] <= end_str]
    filtered_m = [r for r in m_rows if start_str <= r["event_date"] <= end_str]
    return start_str, end_str, span_days, filtered_h, filtered_m


def summarize_timeline(db_path: str | Path, *, days: int | None = None) -> dict[str, Any]:
    """Compute event-anchored summary statistics from local timeline SQLite DB."""
    path = _validate_db_path(db_path)
    parsed_days: int | None = None
    if days is not None:
        parsed_days = validate_int_range(days, 1, 3650, name="days")

    start_str, end_str, span_days, h_rows, m_rows = _load_window_rows(path, parsed_days)

    attack_dates = sorted({r["event_date"] for r in h_rows})
    severe_dates = sorted({r["event_date"] for r in h_rows if float(r["severity"]) >= 7.0})
    severities = [float(r["severity"]) for r in h_rows]
    aura_rows = [r for r in h_rows if int(r["aura"]) == 1]
    aura_dates = sorted({r["event_date"] for r in aura_rows})

    trigger_counts: Counter[str] = Counter()
    for row in h_rows:
        try:
            tlist = json.loads(row["triggers_json"])
        except json.JSONDecodeError:
            tlist = []
        for trig in tlist:
            if isinstance(trig, str) and trig.strip():
                trigger_counts[trig.strip()] += 1

    top_triggers = [
        {"trigger": trig, "count": count}
        for trig, count in sorted(trigger_counts.items(), key=lambda x: (-x[1], x[0]))
    ]

    headache_metrics = {
        "total_entries": len(h_rows),
        "attack_days": len(attack_dates),
        "severe_days": len(severe_dates),
        "peak_severity": round(max(severities), 2) if severities else None,
        "mean_severity": round(sum(severities) / len(severities), 2) if severities else None,
        "aura_count": len(aura_rows),
        "aura_days": len(aura_dates),
        "top_triggers": top_triggers,
    }

    med_dates = {r["event_date"] for r in m_rows}
    acute_dates = {
        r["event_date"] for r in m_rows if _is_acute_med(r["drug"], r["notes"])
    }

    grouped_drugs: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for r in m_rows:
        grouped_drugs[r["drug"]].append(r)

    by_drug: list[dict[str, Any]] = []
    for drug_name in sorted(grouped_drugs.keys(), key=str.lower):
        rows = grouped_drugs[drug_name]
        doses: list[str] = []
        for r in rows:
            if r["dose"] not in doses:
                doses.append(r["dose"])
        distinct_days = sorted({r["event_date"] for r in rows})
        taper_days = sorted({int(r["taper_day"]) for r in rows if r["taper_day"] is not None})
        is_acute = any(_is_acute_med(r["drug"], r["notes"]) for r in rows)
        by_drug.append(
            {
                "drug": drug_name,
                "entries": len(rows),
                "distinct_days": len(distinct_days),
                "doses": doses,
                "first_date": distinct_days[0],
                "last_date": distinct_days[-1],
                "taper_days": taper_days,
                "role": "acute_rescue" if is_acute else ("steroid_taper" if taper_days else "maintenance"),
            }
        )

    taper_schedule = [
        {
            "event_date": r["event_date"],
            "timestamp": r["timestamp"],
            "drug": r["drug"],
            "dose": r["dose"],
            "taper_day": int(r["taper_day"]),
        }
        for r in m_rows
        if r["taper_day"] is not None
    ]

    medication_metrics = {
        "total_entries": len(m_rows),
        "total_med_days": len(med_dates),
        "acute_med_days": len(acute_dates),
        "by_drug": by_drug,
        "steroid_taper_schedule": taper_schedule,
    }

    payload = {
        "db_path": str(path),
        "zero_cloud": True,
        "headache_count": headache_metrics["total_entries"],
        "peak_severity": headache_metrics["peak_severity"],
        "mean_severity": headache_metrics["mean_severity"],
        "aura_count": headache_metrics["aura_count"],
        "med_event_count": medication_metrics["total_entries"],
        "active_medications": [dict(item) for item in by_drug],
        "date_window": {
            "start": start_str,
            "end": end_str,
            "requested_days": parsed_days,
            "span_days": span_days,
        },
        "headache_metrics": headache_metrics,
        "medication_metrics": medication_metrics,
    }
    return build_json_envelope(source="neuro_suite.builds.timeline", payload=payload)


def _format_taper_summary(taper_schedule: list[dict[str, Any]]) -> list[str]:
    if not taper_schedule:
        return ["No steroid taper entries recorded in selected window."]
    phases: list[dict[str, Any]] = []
    for item in taper_schedule:
        key = (item["drug"], item["dose"])
        if phases and phases[-1]["key"] == key:
            phases[-1]["end_day"] = item["taper_day"]
            phases[-1]["end_date"] = item["event_date"]
        else:
            phases.append(
                {
                    "key": key,
                    "drug": item["drug"],
                    "dose": item["dose"],
                    "start_day": item["taper_day"],
                    "end_day": item["taper_day"],
                    "start_date": item["event_date"],
                    "end_date": item["event_date"],
                }
            )
    lines: list[str] = []
    for ph in phases[:4]:
        lines.append(
            clean_str(
                f"{ph['drug']} {ph['dose']}: Day {ph['start_day']}-{ph['end_day']} "
                f"({ph['start_date'][5:]} to {ph['end_date'][5:]})"
            )
        )
    if len(phases) > 4:
        lines.append(f"... ({len(phases) - 4} additional taper phase(s))")
    return lines


def export_pdf(
    db_path: str | Path,
    out_pdf: str | Path,
    *,
    days: int | None = None,
    label: str = "DEMO_CASE_01",
) -> dict[str, Any]:
    """Generate a strictly 1-page Letter (8.5x11 in) clinician visit-prep PDF."""
    db_file = _validate_db_path(db_path)
    if isinstance(out_pdf, str):
        out_pdf = validate_nonempty_str(out_pdf, name="out_pdf")
    pdf_path = Path(out_pdf)
    if pdf_path.exists() and pdf_path.is_dir():
        raise ValidationError(f"Output PDF path is a directory: {pdf_path}")

    clean_label = _validate_label(label)
    summary = summarize_timeline(db_file, days=days)
    parsed_days = summary["date_window"]["requested_days"]
    start_str, end_str, _, h_rows, m_rows = _load_window_rows(db_file, parsed_days)

    try:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(f"Failed to create PDF output directory {pdf_path.parent}: {exc}") from exc

    h_metrics = summary["headache_metrics"]
    m_metrics = summary["medication_metrics"]
    date_window = summary["date_window"]
    window_label = (
        f"{date_window['start']} to {date_window['end']} ({date_window['span_days']} days)"
        if date_window["start"] and date_window["end"]
        else "No recorded events"
    )

    try:
        with mpl.rc_context(
            {
                "pdf.fonttype": 42,
                "ps.fonttype": 42,
                "font.family": "DejaVu Sans",
                "axes.unicode_minus": False,
                "text.parse_math": False,
            }
        ):
            fig = Figure(figsize=(8.5, 11.0), facecolor="#FFFFFF")

            # 1. Header Banner (top region y=0.89..0.97)
            header_box = FancyBboxPatch(
                (0.05, 0.90),
                0.90,
                0.068,
                boxstyle="round,pad=0.008,rounding_size=0.01",
                facecolor="#F8FAFC",
                edgecolor="#CBD5E1",
                linewidth=1.0,
                transform=fig.transFigure,
            )
            fig.patches.append(header_box)

            fig.text(
                0.065,
                0.950,
                clean_str(f"Headache/Migraine & Medication Timeline | Case: {clean_label}"),
                fontsize=12.5,
                fontweight="bold",
                color="#0F172A",
            )
            fig.text(
                0.065,
                0.931,
                clean_str(
                    f"Window: {window_label}   |   Generated UTC: {summary['retrieved_utc']}   |   Zero-Cloud Local Export"
                ),
                fontsize=8.2,
                color="#334155",
            )
            fig.text(
                0.065,
                0.909,
                clean_str(
                    "NON-CLINICAL VISIT PREP SUMMARY: advisory_only=True | clinical_action_authorized=False | NOT medical advice."
                ),
                fontsize=7.8,
                fontweight="bold",
                color="#92400E",
                bbox={
                    "boxstyle": "round,pad=0.22",
                    "facecolor": "#FEF3C7",
                    "edgecolor": "#F59E0B",
                    "linewidth": 0.8,
                },
            )

            # 2. 5 Summary Metric Cards (y=0.79..0.87)
            peak_val = h_metrics["peak_severity"]
            mean_val = h_metrics["mean_severity"]
            sev_str = (
                f"{peak_val:.1f} / {mean_val:.1f}"
                if peak_val is not None and mean_val is not None
                else "N/A"
            )
            cards = [
                ("Attack Days", str(h_metrics["attack_days"]), f"Severe (>=7): {h_metrics['severe_days']}", "#EFF6FF", "#2563EB"),
                ("Headache Entries", str(h_metrics["total_entries"]), f"Span: {date_window['span_days']}d", "#F0FDF4", "#16A34A"),
                ("Peak / Mean Sev", sev_str, "Scale 0-10", "#FEF2F2", "#DC2626"),
                ("Aura Episodes", str(h_metrics["aura_count"]), f"Aura Days: {h_metrics['aura_days']}", "#FAF5FF", "#7C3AED"),
                ("Acute Med Days", str(m_metrics["acute_med_days"]), f"Total Med Days: {m_metrics['total_med_days']}", "#FFFBEB", "#D97706"),
            ]
            card_w = 0.168
            gap = 0.015
            start_x = 0.05
            for idx, (title, main_val, sub_val, bg, accent) in enumerate(cards):
                cx = start_x + idx * (card_w + gap)
                patch = FancyBboxPatch(
                    (cx, 0.795),
                    card_w,
                    0.075,
                    boxstyle="round,pad=0.004,rounding_size=0.008",
                    facecolor=bg,
                    edgecolor=accent,
                    linewidth=1.0,
                    transform=fig.transFigure,
                )
                fig.patches.append(patch)
                fig.text(cx + card_w / 2, 0.854, title, ha="center", fontsize=7.8, fontweight="bold", color="#334155")
                fig.text(cx + card_w / 2, 0.825, main_val, ha="center", fontsize=12.0, fontweight="bold", color="#0F172A")
                fig.text(cx + card_w / 2, 0.803, sub_val, ha="center", fontsize=7.0, color="#475569")

            # 3. Timeline Plot (y=0.45..0.75)
            ax = fig.add_axes((0.085, 0.455, 0.865, 0.295))
            ax.set_facecolor("#FFFFFF")
            ax.set_title(
                "Daily Headache Severity, Visual Aura & Medication Milestones",
                fontsize=10.0,
                fontweight="bold",
                color="#0F172A",
                pad=8,
            )

            if start_str and end_str:
                start_d = date.fromisoformat(start_str)
                end_d = date.fromisoformat(end_str)
                n_days = (end_d - start_d).days + 1
                all_dates = [start_d + timedelta(days=i) for i in range(n_days)]
                date_to_idx = {d.isoformat(): i for i, d in enumerate(all_dates)}

                daily_max_sev: dict[int, float] = {}
                daily_aura: dict[int, bool] = {}
                for r in h_rows:
                    di = date_to_idx.get(r["event_date"])
                    if di is None:
                        continue
                    s = float(r["severity"])
                    if di not in daily_max_sev or s > daily_max_sev[di]:
                        daily_max_sev[di] = s
                    if int(r["aura"]) == 1:
                        daily_aura[di] = True

                xs = sorted(daily_max_sev.keys())
                ys = [daily_max_sev[i] for i in xs]
                bar_colors = [
                    "#DC2626" if y >= 7.0 else ("#F59E0B" if y >= 4.0 else "#22C55E")
                    for y in ys
                ]
                if xs:
                    ax.bar(xs, ys, width=0.68, color=bar_colors, edgecolor="#1E293B", linewidth=0.5, alpha=0.88, zorder=3)

                aura_xs = sorted(daily_aura.keys())
                aura_ys = [min(10.1, daily_max_sev.get(i, 0.5) + 0.45) for i in aura_xs]
                if aura_xs:
                    ax.scatter(aura_xs, aura_ys, marker="^", s=46, color="#7C3AED", zorder=5, label="Aura")

                # Acute rescue markers at y=10.8 and steroid taper steps at y=11.5
                acute_by_day: dict[int, list[str]] = defaultdict(list)
                acute_legend_names: dict[str, list[str]] = defaultdict(list)
                acute_legend_seen: dict[str, set[str]] = defaultdict(set)
                taper_by_day: dict[int, tuple[str, int]] = {}
                for r in m_rows:
                    di = date_to_idx.get(r["event_date"])
                    if di is None:
                        continue
                    if _is_acute_med(r["drug"], r["notes"]):
                        drug_clean = clean_str(r["drug"])
                        code = drug_clean[:1].upper() if drug_clean else "?"
                        if code not in acute_by_day[di]:
                            acute_by_day[di].append(code)
                        display_name = (
                            drug_clean[:1].upper() + drug_clean[1:]
                            if drug_clean
                            else "Unknown"
                        )
                        name_key = display_name.lower()
                        if name_key not in acute_legend_seen[code]:
                            acute_legend_seen[code].add(name_key)
                            acute_legend_names[code].append(display_name)
                    if r["taper_day"] is not None:
                        taper_by_day[di] = (r["dose"], int(r["taper_day"]))

                for di, codes in sorted(acute_by_day.items()):
                    tag = "/".join(codes)
                    ax.text(
                        di,
                        10.75,
                        tag,
                        ha="center",
                        va="center",
                        fontsize=7.2,
                        fontweight="bold",
                        color="#991B1B",
                        bbox={"boxstyle": "round,pad=0.14", "facecolor": "#FEE2E2", "edgecolor": "#EF4444", "linewidth": 0.6},
                        zorder=6,
                    )

                prev_dose: str | None = None
                taper_days_sorted = sorted(taper_by_day.keys())
                for idx_pos, di in enumerate(taper_days_sorted):
                    dose_txt, tday = taper_by_day[di]
                    is_last = idx_pos == len(taper_days_sorted) - 1
                    if dose_txt != prev_dose or is_last:
                        ax.text(
                            di,
                            11.55,
                            clean_str(f"D{tday}:{dose_txt.replace(' ', '')}"),
                            ha="center",
                            va="center",
                            fontsize=6.5,
                            color="#1E3A8A",
                            bbox={"boxstyle": "round,pad=0.12", "facecolor": "#DBEAFE", "edgecolor": "#3B82F6", "linewidth": 0.5},
                            zorder=6,
                        )
                        prev_dose = dose_txt

                ax.axhline(7.0, color="#DC2626", linestyle="--", linewidth=0.7, alpha=0.5, zorder=1)
                ax.axhline(4.0, color="#F59E0B", linestyle=":", linewidth=0.7, alpha=0.5, zorder=1)
                ax.set_xlim(-0.8, max(0.8, n_days - 0.2))
                ax.set_ylim(0, 12.3)
                ax.set_yticks([0, 2, 4, 6, 8, 10])
                ax.set_ylabel("Severity (0-10)", fontsize=8.5, color="#334155")

                step = max(1, n_days // 9)
                tick_indices = list(range(0, n_days, step))
                if (n_days - 1) not in tick_indices and (n_days - 1 - tick_indices[-1]) >= max(1, step // 2):
                    tick_indices.append(n_days - 1)
                ax.set_xticks(tick_indices)
                ax.set_xticklabels([all_dates[i].strftime("%m-%d") for i in tick_indices], fontsize=7.5, color="#334155")
                ax.tick_params(axis="y", labelsize=8.0)
                ax.grid(axis="y", alpha=0.22, linewidth=0.5)
                ax.spines["top"].set_visible(False)
                ax.spines["right"].set_visible(False)

                if acute_legend_names:
                    legend_pairs: list[str] = []
                    for code_key in sorted(acute_legend_names.keys()):
                        names = acute_legend_names[code_key]
                        joined = "/".join(names[:2])
                        if len(names) > 2:
                            joined += "/..."
                        if len(joined) > 22:
                            joined = joined[:20] + ".."
                        legend_pairs.append(f"{code_key}={joined}")
                    if len(legend_pairs) > 3:
                        pairs_txt = ", ".join(legend_pairs[:3]) + f", +{len(legend_pairs) - 3} more"
                    else:
                        pairs_txt = ", ".join(legend_pairs)
                    acute_legend_txt = f"Red Tag: Acute Rescue Med ({pairs_txt})"
                else:
                    acute_legend_txt = "Red Tag: Acute Rescue Med"

                fig.text(
                    0.50,
                    0.411,
                    "Severity: Green <4 | Amber 4-6.9 | Red >=7   |   Purple Triangle: Visual Aura\n"
                    f"{acute_legend_txt}   |   Blue Tag: Steroid Taper Step",
                    ha="center",
                    va="center",
                    fontsize=6.8,
                    color="#475569",
                    linespacing=1.25,
                )
            else:
                ax.set_xlim(0, 1)
                ax.set_ylim(0, 10)
                ax.text(
                    0.5,
                    5.0,
                    "No headache or medication events recorded in selected window.",
                    ha="center",
                    va="center",
                    fontsize=10.0,
                    color="#64748B",
                )
                ax.set_xticks([])
                ax.set_ylabel("Severity (0-10)", fontsize=8.5)

            # 4. Medication Summary Table (y=0.22..0.39)
            fig.text(0.055, 0.388, "Medication Summary", fontsize=9.5, fontweight="bold", color="#0F172A")
            ax_tbl = fig.add_axes((0.055, 0.225, 0.89, 0.155))
            ax_tbl.axis("off")

            col_labels = ["Drug", "Dose(s)", "Entries", "Days", "Role / Taper", "Date Range"]
            table_rows: list[list[str]] = []
            for item in m_metrics["by_drug"][:7]:
                doses_joined = clean_str(", ".join(item["doses"]))[:26]
                taper_days = item["taper_days"]
                if taper_days:
                    role_txt = f"taper D{taper_days[0]}-{taper_days[-1]}"
                else:
                    role_txt = item["role"].replace("_", " ")
                date_rng = f"{item['first_date'][5:]} to {item['last_date'][5:]}"
                table_rows.append(
                    [
                        clean_str(item["drug"])[:22],
                        doses_joined,
                        str(item["entries"]),
                        str(item["distinct_days"]),
                        role_txt,
                        date_rng,
                    ]
                )
            if not table_rows:
                table_rows.append(["None recorded", "-", "0", "0", "-", "-"])

            tbl = ax_tbl.table(
                cellText=table_rows,
                colLabels=col_labels,
                loc="upper center",
                cellLoc="left",
                colWidths=[0.20, 0.22, 0.09, 0.08, 0.19, 0.22],
            )
            tbl.auto_set_font_size(False)
            tbl.set_fontsize(7.6)
            tbl.scale(1.0, 1.28)
            for (row_i, col_i), cell in tbl.get_celld().items():
                cell.set_edgecolor("#CBD5E1")
                cell.set_linewidth(0.6)
                if row_i == 0:
                    cell.set_facecolor("#E2E8F0")
                    cell.set_text_props(weight="bold", color="#0F172A")
                else:
                    cell.set_facecolor("#FFFFFF" if row_i % 2 == 1 else "#F8FAFC")
                    cell.set_text_props(color="#1E293B")

            # 5. Bottom Two-Column Info Boxes (y=0.09..0.21)
            left_box = FancyBboxPatch(
                (0.055, 0.092),
                0.425,
                0.115,
                boxstyle="round,pad=0.005,rounding_size=0.008",
                facecolor="#F8FAFC",
                edgecolor="#CBD5E1",
                linewidth=0.8,
                transform=fig.transFigure,
            )
            right_box = FancyBboxPatch(
                (0.505, 0.092),
                0.440,
                0.115,
                boxstyle="round,pad=0.005,rounding_size=0.008",
                facecolor="#F8FAFC",
                edgecolor="#CBD5E1",
                linewidth=0.8,
                transform=fig.transFigure,
            )
            fig.patches.extend([left_box, right_box])

            fig.text(0.068, 0.193, "Top Recorded Triggers & Steroid Taper", fontsize=8.4, fontweight="bold", color="#0F172A")
            if h_metrics["top_triggers"]:
                trig_str = ", ".join(
                    f"{t['trigger']} ({t['count']})" for t in h_metrics["top_triggers"][:4]
                )
            else:
                trig_str = "No triggers recorded."
            wrapped_trigs = textwrap.fill(clean_str(f"Triggers: {trig_str}"), width=48)
            taper_lines = _format_taper_summary(m_metrics["steroid_taper_schedule"])
            left_body = wrapped_trigs + "\n" + "\n".join(taper_lines[:3])
            fig.text(0.068, 0.178, left_body, va="top", fontsize=6.9, color="#334155", linespacing=1.28)

            fig.text(0.518, 0.193, "Visit-Prep Discussion Topics (Non-Clinical)", fontsize=8.4, fontweight="bold", color="#0F172A")
            topics = (
                "- Compare headache timing vs dexamethasone taper step-downs.\n"
                "- Review aura episodes vs focal vs migraine-like features.\n"
                "- Discuss acute rescue frequency and seizure-threshold safety\n"
                "  alongside maintenance antiseizure medications."
            )
            fig.text(0.518, 0.178, topics, va="top", fontsize=6.9, color="#334155", linespacing=1.28)

            # 6. Footer Disclaimer (y=0.02..0.075)
            footer_raw = clean_str(
                f"{NON_CLINICAL_DISCLAIMER} | "
                "advisory_only=True | clinical_action_authorized=False | sentience_claimed=False"
            )
            footer_text = textwrap.fill(footer_raw, width=124)
            assert_no_em_dashes(footer_text, context="PDF footer")
            fig.text(
                0.055,
                0.044,
                footer_text,
                va="center",
                fontsize=6.6,
                color="#475569",
                bbox={
                    "boxstyle": "round,pad=0.35",
                    "facecolor": "#F1F5F9",
                    "edgecolor": "#CBD5E1",
                    "linewidth": 0.6,
                },
            )

            with PdfPages(pdf_path) as pdf:
                pdf.savefig(fig)
    except (ValidationError, ValueError):
        raise
    except Exception as exc:
        raise RuntimeError(f"Failed to generate clinician PDF at {pdf_path}: {exc}") from exc

    return {
        "action": "export-pdf",
        "db_path": str(db_file),
        "out_pdf": str(pdf_path),
        "label": clean_label,
        "pages": 1,
        "summary": summary,
    }


def register_parser(subparsers: argparse._SubParsersAction[Any]) -> argparse.ArgumentParser:
    """Register the `timeline` subcommand and its nested zero-cloud actions."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        SUBCOMMAND,
        help="Privacy-first local headache/migraine & medication timeline + 1-page PDF (zero-cloud).",
    )
    parser.set_defaults(_handler=run_cli, _timeline_parser=parser)
    actions = parser.add_subparsers(dest="timeline_action", metavar="<action>")

    p_init = actions.add_parser("init", help="Initialize local SQLite timeline database.")
    p_init.add_argument("--db", required=True, help="Path to local SQLite database.")

    p_head = actions.add_parser("log-headache", help="Log a headache/migraine event.")
    p_head.add_argument("--db", required=True, help="Path to local SQLite database.")
    p_head.add_argument("--timestamp", required=True, help="ISO-8601 date or timestamp.")
    p_head.add_argument("--severity", required=True, help="Pain severity 0..10.")
    p_head.add_argument("--aura", action="store_true", help="Flag visual/sensory aura presence.")
    p_head.add_argument("--triggers", default="", help="Comma-separated non-PII triggers.")
    p_head.add_argument("--notes", default="", help="Concise non-PII notes.")

    p_med = actions.add_parser("log-med", help="Log a medication event.")
    p_med.add_argument("--db", required=True, help="Path to local SQLite database.")
    p_med.add_argument("--timestamp", required=True, help="ISO-8601 date or timestamp.")
    p_med.add_argument("--drug", required=True, help="Medication name.")
    p_med.add_argument("--dose", required=True, help="Dose text (e.g. '4 mg').")
    p_med.add_argument("--taper-day", dest="taper_day", default=None, help="Optional steroid taper day (>= 1).")
    p_med.add_argument("--notes", default="", help="Concise non-PII notes.")

    p_imp = actions.add_parser("import-json", help="Atomically import non-PII JSON events.")
    p_imp.add_argument("--db", required=True, help="Path to local SQLite database.")
    p_imp.add_argument("--input", required=True, help="Path to local JSON event file.")

    p_sum = actions.add_parser("summary", help="Emit JSON summary metrics for timeline.")
    p_sum.add_argument("--db", required=True, help="Path to local SQLite database.")
    p_sum.add_argument("--days", default=None, help="Event-anchored trailing window in days (>= 1).")
    p_sum.add_argument("--out-json", dest="out_json", default=None, help="Optional output JSON path.")

    p_pdf = actions.add_parser("export-pdf", help="Export 1-page Letter clinician visit-prep PDF.")
    p_pdf.add_argument("--db", required=True, help="Path to local SQLite database.")
    p_pdf.add_argument("--out-pdf", dest="out_pdf", required=True, help="Output PDF file path.")
    p_pdf.add_argument("--days", default=None, help="Event-anchored trailing window in days (>= 1).")
    p_pdf.add_argument("--label", default="DEMO_CASE_01", help="Non-PII case/study identifier.")

    return parser


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 2 (`timeline`) CLI action."""
    action = getattr(args, "timeline_action", None)
    if not action:
        tl_parser = getattr(args, "_timeline_parser", None)
        if tl_parser is not None:
            tl_parser.print_help(sys.stderr)
        else:
            sys.stderr.write("Validation error: timeline requires a sub-action (init, log-headache, log-med, import-json, summary, export-pdf).\n")
        return 2

    if action == "init":
        res = init_db(args.db)
        env = build_json_envelope(source="neuro_suite.builds.timeline", payload=res)
        sys.stdout.write(dumps_json(env) + "\n")
        return 0

    if action == "log-headache":
        res = log_headache(
            args.db,
            timestamp=args.timestamp,
            severity=args.severity,
            aura=bool(args.aura),
            triggers=args.triggers,
            notes=args.notes,
        )
        env = build_json_envelope(source="neuro_suite.builds.timeline", payload=res)
        sys.stdout.write(dumps_json(env) + "\n")
        return 0

    if action == "log-med":
        res = log_med(
            args.db,
            timestamp=args.timestamp,
            drug=args.drug,
            dose=args.dose,
            taper_day=args.taper_day,
            notes=args.notes,
        )
        env = build_json_envelope(source="neuro_suite.builds.timeline", payload=res)
        sys.stdout.write(dumps_json(env) + "\n")
        return 0

    if action == "import-json":
        res = import_json_file(args.db, args.input)
        env = build_json_envelope(source="neuro_suite.builds.timeline", payload=res)
        sys.stdout.write(dumps_json(env) + "\n")
        return 0

    if action == "summary":
        out_json_path: Path | None = None
        if args.out_json is not None:
            out_json_str = validate_nonempty_str(args.out_json, name="out_json")
            out_json_path = Path(out_json_str)
            if out_json_path.exists() and out_json_path.is_dir():
                raise ValidationError(f"Output JSON path is a directory: {out_json_path}")
        summary = summarize_timeline(args.db, days=args.days)
        rendered = dumps_json(summary)
        if out_json_path is not None:
            try:
                out_json_path.parent.mkdir(parents=True, exist_ok=True)
                out_json_path.write_text(rendered + "\n", encoding="utf-8")
            except OSError as exc:
                raise RuntimeError(f"Failed to write summary JSON {out_json_path}: {exc}") from exc
        sys.stdout.write(rendered + "\n")
        return 0

    if action == "export-pdf":
        res = export_pdf(
            args.db,
            args.out_pdf,
            days=args.days,
            label=args.label,
        )
        env = build_json_envelope(
            source="neuro_suite.builds.timeline",
            payload={
                "action": "export-pdf",
                "db_path": res["db_path"],
                "out_pdf": res["out_pdf"],
                "label": res["label"],
                "pages": res["pages"],
                "date_window": res["summary"]["date_window"],
                "headache_metrics": res["summary"]["headache_metrics"],
                "medication_metrics": res["summary"]["medication_metrics"],
            },
        )
        sys.stdout.write(dumps_json(env) + "\n")
        return 0

    raise ValidationError(f"Unknown timeline sub-action: {action!r}")


__all__ = [
    "BUILD_ID",
    "SISTER",
    "COORDS",
    "SUBCOMMAND",
    "init_db",
    "log_headache",
    "log_med",
    "import_json_file",
    "summarize_timeline",
    "export_pdf",
    "register_parser",
    "run_cli",
]
