"""
Hybrid fuzzy search engine for Indian company records (company.csv).
Combines domain-specific text normalization, RapidFuzz token-aware scoring,
and Damerau-Levenshtein distance for CIN typo matching.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz
from rapidfuzz.distance import DamerauLevenshtein


MAX_QUERY_LENGTH = 120
MATCH_THRESHOLD = 70.0
SUGGESTION_THRESHOLD = 48.0

STOP_TOKENS = {"pvt", "ltd", "private", "limited", "india"}

STATUS_PRIORITY = {
    "active": 0,
    "amalgamated": 1,
    "under liquidation": 2,
    "strike off": 3,
}


def normalize_name(text: str | None) -> str:
    """Lowercase, strip punctuation, normalize legal suffixes, and collapse spaces."""
    if not text:
        return ""
    cleaned = text.lower()[:MAX_QUERY_LENGTH]
    cleaned = cleaned.replace("&", " and ")
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\bprivate\b", "pvt", cleaned)
    cleaned = re.sub(r"\blimited\b", "ltd", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_core_name(normalized: str) -> str:
    """Remove boilerplate legal tokens so brand and sector terms drive scoring."""
    tokens = [tok for tok in normalized.split() if tok not in STOP_TOKENS]
    return " ".join(tokens) if tokens else normalized


def normalize_cin(text: str | None) -> str:
    """Strip whitespace/punctuation and uppercase for CIN comparison."""
    if not text:
        return ""
    return re.sub(r"[^A-Z0-9]", "", text.upper())[:30]


def format_inr_capital(amount: int) -> str:
    """Format paid-up capital in Indian numbering (Cr / L)."""
    if amount >= 10_000_000:
        return f"₹{amount / 10_000_000:.2f} Cr"
    if amount >= 100_000:
        return f"₹{amount / 100_000:.2f} L"
    return f"₹{amount:,}"


def _token_typo_score(query_tokens: list[str], target_tokens: tuple[str, ...]) -> float:
    """
    Score each unique query token against its best-matching target token.
    Dampens multi-word queries when one word matches well and another is unrelated.
    """
    if not query_tokens or not target_tokens:
        return 0.0

    unique_q = list(dict.fromkeys(query_tokens))
    per_token: list[float] = []
    for qt in unique_q:
        best = 0.0
        for tt in target_tokens:
            if tt.startswith(qt) and len(qt) >= 3:
                best = max(best, 94.0)
            else:
                best = max(best, float(fuzz.ratio(qt, tt)))
        per_token.append(best)

    avg_score = sum(per_token) / len(per_token)
    if len(per_token) >= 2 and min(per_token) < 55.0:
        return avg_score * 0.72
    return avg_score


@dataclass(frozen=True)
class CompanyRecord:
    company_number: str
    name: str
    old_name: str
    state: str
    incorporated: str
    status: str
    paid_up_capital_inr: int
    paid_up_capital_formatted: str
    norm_name: str
    core_name: str
    core_name_tokens: tuple[str, ...]
    norm_old_name: str
    core_old_name: str
    core_old_tokens: tuple[str, ...]
    norm_cin: str
    state_lower: str
    status_lower: str
    status_rank: int

    def to_dict(
        self,
        score: float | None = None,
        match_field: str | None = None,
        match_reason: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "company_number": self.company_number,
            "name": self.name,
            "old_name": self.old_name or None,
            "state": self.state,
            "incorporated": self.incorporated,
            "status": self.status,
            "paid_up_capital_inr": self.paid_up_capital_inr,
            "paid_up_capital_formatted": self.paid_up_capital_formatted,
        }
        if score is not None:
            payload["score"] = round(score, 1)
        if match_field is not None:
            payload["match_field"] = match_field
        if match_reason is not None:
            payload["match_reason"] = match_reason
        return payload


class CompanySearchEngine:
    """In-memory hybrid fuzzy search engine over the company CSV."""

    def __init__(self, csv_path: str | Path | None = None) -> None:
        self.csv_path = self._resolve_csv_path(csv_path)
        self.records: list[CompanyRecord] = []
        self.states: list[str] = []
        self.statuses: list[str] = []
        self._load_csv()

    @staticmethod
    def _resolve_csv_path(csv_path: str | Path | None) -> Path:
        if csv_path is not None:
            path = Path(csv_path)
            if path.exists():
                return path
            raise FileNotFoundError(f"CSV file not found at: {path}")

        project_root = Path(__file__).resolve().parent.parent
        for candidate in ("company.csv", "companies.csv"):
            path = project_root / candidate
            if path.exists():
                return path
        raise FileNotFoundError(
            f"Could not find company.csv or companies.csv in {project_root}"
        )

    def _load_csv(self) -> None:
        states_set: set[str] = set()
        statuses_set: set[str] = set()

        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                cin = (row.get("company_number") or "").strip()
                name = (row.get("name") or "").strip()
                old_name = (row.get("old_name") or "").strip()
                state = (row.get("state") or "").strip()
                incorporated = (row.get("incorporated") or "").strip()
                status = (row.get("status") or "").strip()
                capital = int(float(row.get("paid_up_capital_inr") or 0))

                norm_name = normalize_name(name)
                core_name = extract_core_name(norm_name)
                norm_old = normalize_name(old_name)
                core_old = extract_core_name(norm_old) if norm_old else ""

                record = CompanyRecord(
                    company_number=cin,
                    name=name,
                    old_name=old_name,
                    state=state,
                    incorporated=incorporated,
                    status=status,
                    paid_up_capital_inr=capital,
                    paid_up_capital_formatted=format_inr_capital(capital),
                    norm_name=norm_name,
                    core_name=core_name,
                    core_name_tokens=tuple(core_name.split()),
                    norm_old_name=norm_old,
                    core_old_name=core_old,
                    core_old_tokens=tuple(core_old.split()) if core_old else (),
                    norm_cin=normalize_cin(cin),
                    state_lower=state.lower(),
                    status_lower=status.lower(),
                    status_rank=STATUS_PRIORITY.get(status.lower(), 99),
                )
                self.records.append(record)
                if state:
                    states_set.add(state)
                if status:
                    statuses_set.add(status)

        self.states = sorted(states_set)
        self.statuses = sorted(
            statuses_set, key=lambda s: (STATUS_PRIORITY.get(s.lower(), 99), s)
        )

    def _score_text_field(
        self,
        q_norm: str,
        q_core: str,
        q_core_tokens: list[str],
        t_norm: str,
        t_core: str,
        t_core_tokens: tuple[str, ...],
        is_old_name: bool = False,
    ) -> tuple[float, str]:
        if not t_norm:
            return 0.0, ""

        penalty = 2.0 if is_old_name else 0.0
        label = "former name" if is_old_name else "name"

        if q_norm == t_norm:
            return 100.0 - penalty, f"Exact {label} match"

        if q_core and q_core == t_core:
            return 98.5 - penalty, f"Exact {label} match"

        if q_core and (t_core.startswith(q_core) or t_norm.startswith(q_norm)):
            return 94.0 - penalty, f"Prefix {label} match"

        if q_core and len(q_core) >= 3 and q_core in t_core:
            return 89.0 - penalty, f"Matched in {label}"

        token_typo = _token_typo_score(q_core_tokens, t_core_tokens)
        token_sort = float(fuzz.token_sort_ratio(q_core, t_core))
        full_ratio = float(fuzz.ratio(q_core, t_core))

        score = max(token_typo * 0.94, token_sort * 0.92, full_ratio * 0.92)
        adjusted = max(0.0, score - penalty)
        if adjusted >= MATCH_THRESHOLD:
            reason = (
                f"Matched {label} (spelling tolerant)"
                if adjusted < 88.0
                else f"Strong {label} match"
            )
            return adjusted, reason

        return adjusted, ""

    def _score_cin(self, q_cin: str, target_cin: str) -> tuple[float, str]:
        if not q_cin or len(q_cin) < 4:
            return 0.0, ""
        if not any(ch.isdigit() for ch in q_cin):
            return 0.0, ""

        if q_cin == target_cin:
            return 100.0, "Exact CIN match"

        if q_cin in target_cin:
            coverage = len(q_cin) / len(target_cin)
            return 92.0 + coverage * 6.0, "Partial CIN match"

        if len(q_cin) >= 8:
            dist = int(DamerauLevenshtein.distance(q_cin, target_cin))
            if dist == 1:
                return 93.0, "CIN match (1 typo)"
            if dist == 2:
                return 85.0, "CIN match (2 typos)"
            if dist == 3 and len(q_cin) >= 15:
                return 76.0, "Similar CIN"

        if 5 <= len(q_cin) <= 7 and q_cin.isdigit():
            dist_tail = int(DamerauLevenshtein.distance(q_cin, target_cin[-6:]))
            if dist_tail == 1:
                return 84.0, "Partial CIN match (1 typo)"

        return 0.0, ""

    def _score_record(
        self,
        record: CompanyRecord,
        q_norm: str,
        q_core: str,
        q_core_tokens: list[str],
        q_cin: str,
    ) -> tuple[float, str, str]:
        best_score = 0.0
        best_field = ""
        best_reason = ""

        cin_score, cin_reason = self._score_cin(q_cin, record.norm_cin)
        if cin_score > best_score:
            best_score, best_field, best_reason = cin_score, "company_number", cin_reason

        name_score, name_reason = self._score_text_field(
            q_norm,
            q_core,
            q_core_tokens,
            record.norm_name,
            record.core_name,
            record.core_name_tokens,
            is_old_name=False,
        )
        if name_score > best_score:
            best_score, best_field, best_reason = name_score, "name", name_reason

        if record.norm_old_name:
            old_score, old_reason = self._score_text_field(
                q_norm,
                q_core,
                q_core_tokens,
                record.norm_old_name,
                record.core_old_name,
                record.core_old_tokens,
                is_old_name=True,
            )
            if old_score > best_score:
                best_score, best_field, best_reason = old_score, "old_name", old_reason

        return best_score, best_field, best_reason

    def search(
        self,
        query: str = "",
        state: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        raw_query = (query or "").strip()
        was_truncated = len(raw_query) > MAX_QUERY_LENGTH
        effective_query = raw_query[:MAX_QUERY_LENGTH]

        state_filter = (state or "").strip().lower()
        status_filter = (status or "").strip().lower()
        has_filters = bool(state_filter or status_filter)
        safe_limit = max(1, min(limit, 100))

        if not effective_query:
            filtered = [
                r
                for r in self.records
                if (not state_filter or r.state_lower == state_filter)
                and (not status_filter or r.status_lower == status_filter)
            ]
            filtered.sort(key=lambda r: (r.status_rank, r.name))
            return {
                "query": effective_query,
                "mode": "browse",
                "was_truncated": False,
                "total_matches": len(filtered),
                "results": [r.to_dict() for r in filtered[:safe_limit]],
                "unfiltered_match_count": len(filtered),
                "unfiltered_states": [],
                "unfiltered_statuses": [],
                "suggestions": [],
                "applied_filters": {
                    "state": state or None,
                    "status": status or None,
                },
            }

        q_norm = normalize_name(effective_query)
        q_core = extract_core_name(q_norm)
        q_core_tokens = q_core.split()
        q_cin = normalize_cin(effective_query)

        matched_filtered: list[tuple[float, CompanyRecord, str, str]] = []
        matched_unfiltered: list[tuple[float, CompanyRecord, str, str]] = []
        near_misses: list[tuple[float, CompanyRecord]] = []

        for record in self.records:
            score, field, reason = self._score_record(
                record, q_norm, q_core, q_core_tokens, q_cin
            )
            passes_filter = (
                (not state_filter or record.state_lower == state_filter)
                and (not status_filter or record.status_lower == status_filter)
            )

            if score >= MATCH_THRESHOLD:
                matched_unfiltered.append((score, record, field, reason))
                if passes_filter:
                    matched_filtered.append((score, record, field, reason))
            elif score >= SUGGESTION_THRESHOLD and passes_filter:
                near_misses.append((score, record))

        matched_filtered.sort(key=lambda item: (-item[0], item[1].status_rank, item[1].name))

        unfiltered_states: list[str] = []
        unfiltered_statuses: list[str] = []
        suggestions: list[str] = []

        if not matched_filtered:
            if has_filters and matched_unfiltered:
                unfiltered_states = sorted({item[1].state for item in matched_unfiltered})
                unfiltered_statuses = sorted({item[1].status for item in matched_unfiltered})
            elif near_misses:
                near_misses.sort(key=lambda item: (-item[0], item[1].status_rank, item[1].name))
                seen_names: set[str] = set()
                for _, rec in near_misses:
                    if rec.name not in seen_names:
                        seen_names.add(rec.name)
                        suggestions.append(rec.name)
                    if len(suggestions) >= 3:
                        break

        return {
            "query": effective_query,
            "mode": "search",
            "was_truncated": was_truncated,
            "total_matches": len(matched_filtered),
            "results": [
                rec.to_dict(score=sc, match_field=fld, match_reason=rsn)
                for sc, rec, fld, rsn in matched_filtered[:safe_limit]
            ],
            "unfiltered_match_count": len(matched_unfiltered),
            "unfiltered_states": unfiltered_states,
            "unfiltered_statuses": unfiltered_statuses,
            "suggestions": suggestions,
            "applied_filters": {
                "state": state or None,
                "status": status or None,
            },
        }