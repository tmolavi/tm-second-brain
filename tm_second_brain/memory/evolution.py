"""Evolving Memory maintenance: vault linting and autonomous memory consolidation."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..core.models import ConfidenceLevel, LifecycleStatus, MemoryRecord
from .markdown_store import MarkdownMemoryStore, extract_wikilinks


def _parse_iso_utc(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _tokenize_title(title: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", title.lower()) if len(t) > 1}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def lint_vault(store: MarkdownMemoryStore, *, stale_days: int = 30) -> dict[str, Any]:
    """Audit the vault for broken wikilinks, orphan notes, and stale unverified notes."""
    records = [
        r for r in store._load_all_records()
        if r.status in (LifecycleStatus.ACTIVE, LifecycleStatus.DRAFT)
    ]

    known_targets: set[str] = set()
    for r in records:
        known_targets.add(r.id.lower())
        known_targets.add(r.title.lower())
        if r.relative_path:
            known_targets.add(Path(r.relative_path).stem.lower())

    broken_links: list[dict[str, str]] = []
    incoming_counts: dict[str, int] = {r.id: 0 for r in records}
    outgoing_counts: dict[str, int] = {}

    for r in records:
        links = sorted(set(r.links) | set(extract_wikilinks(r.body)))
        outgoing_counts[r.id] = len(links)
        for target in links:
            norm = target.strip().lower()
            if norm in known_targets:
                for cand in records:
                    if norm in {
                        cand.id.lower(),
                        cand.title.lower(),
                        Path(cand.relative_path).stem.lower() if cand.relative_path else "",
                    }:
                        incoming_counts[cand.id] = incoming_counts.get(cand.id, 0) + 1
            else:
                broken_links.append({"memory_id": r.id, "title": r.title, "target": target})

    orphans = [
        {"memory_id": r.id, "title": r.title}
        for r in records
        if outgoing_counts.get(r.id, 0) == 0 and incoming_counts.get(r.id, 0) == 0
    ]

    cutoff = datetime.now(timezone.utc) - timedelta(days=stale_days)
    stale_notes: list[dict[str, str]] = []
    for r in records:
        if r.confidence in (ConfidenceLevel.INFERRED, ConfidenceLevel.UNVERIFIED):
            updated = _parse_iso_utc(r.provenance.updated_at or r.provenance.created_at)
            if updated and updated < cutoff:
                stale_notes.append({
                    "memory_id": r.id,
                    "title": r.title,
                    "confidence": r.confidence.value,
                    "updated_at": r.provenance.updated_at,
                })

    return {
        "total_checked": len(records),
        "broken_links": broken_links,
        "orphan_notes": orphans,
        "stale_notes": stale_notes,
        "healthy": len(broken_links) == 0,
    }


def consolidate_memories(
    store: MarkdownMemoryStore,
    *,
    similarity_threshold: float = 0.8,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Detect near-duplicate active memories in the same scope and supersede older duplicates."""
    records = [
        r for r in store._load_all_records()
        if r.status == LifecycleStatus.ACTIVE
    ]

    confidence_rank = {
        ConfidenceLevel.VERIFIED: 3,
        ConfidenceLevel.INFERRED: 2,
        ConfidenceLevel.UNVERIFIED: 1,
    }

    # Sort best-first: highest confidence, then newest updated_at
    ordered = sorted(
        records,
        key=lambda r: (
            confidence_rank.get(r.confidence, 0),
            r.provenance.updated_at or r.provenance.created_at,
        ),
        reverse=True,
    )

    superseded_ids: set[str] = set()
    merges: list[dict[str, str]] = []

    for i, canonical in enumerate(ordered):
        if canonical.id in superseded_ids:
            continue
        tok_a = _tokenize_title(canonical.title)
        for dup in ordered[i + 1 :]:
            if dup.id in superseded_ids or dup.scope != canonical.scope:
                continue
            if set(dup.projects) != set(canonical.projects):
                continue
            sim = _jaccard(tok_a, _tokenize_title(dup.title))
            if sim >= similarity_threshold:
                superseded_ids.add(dup.id)
                merges.append({
                    "canonical_id": canonical.id,
                    "canonical_title": canonical.title,
                    "superseded_id": dup.id,
                    "superseded_title": dup.title,
                    "similarity": f"{sim:.2f}",
                })
                if not dry_run:
                    dup.status = LifecycleStatus.SUPERSEDED
                    dup.superseded_by = canonical.id
                    store._write_record(dup)

    return {
        "dry_run": dry_run,
        "checked": len(ordered),
        "consolidated_count": len(merges),
        "merges": merges,
    }
