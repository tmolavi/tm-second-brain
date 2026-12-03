"""Tests for Evolving Memory: vault lint, autonomous consolidation, and cross-agent handoff."""

from __future__ import annotations

import json
from tm_second_brain.cli import main as cli_main
from tm_second_brain.core.models import ConfidenceLevel, LifecycleStatus, MemoryScope
from tm_second_brain.memory.evolution import consolidate_memories, lint_vault
from tm_second_brain.memory.markdown_store import MarkdownMemoryStore
from tm_second_brain.orchestration.session_journal import SessionJournal


def test_lint_vault_detects_broken_wikilinks_and_orphans(tmp_path):
    store = MarkdownMemoryStore(tmp_path)
    store.ensure_layout()

    target = store.remember(
        title="SQLite WAL Mode",
        body="Enable WAL mode for concurrent readers.",
        scope=MemoryScope.PROJECT,
        projects=["tm-second-brain"],
        confidence=ConfidenceLevel.VERIFIED,
    )
    store.remember(
        title="Retrieval Architecture",
        body=f"Uses [[{target.record.title}]] and [[NonExistentTarget]].",
        scope=MemoryScope.PROJECT,
        projects=["tm-second-brain"],
    )
    orphan = store.remember(
        title="Isolated Note",
        body="No links anywhere.",
        scope=MemoryScope.PROJECT,
        projects=["tm-second-brain"],
    )

    report = lint_vault(store)
    assert report["total_checked"] == 3
    assert report["healthy"] is False
    assert len(report["broken_links"]) == 1
    assert report["broken_links"][0]["target"] == "NonExistentTarget"
    orphan_ids = {o["memory_id"] for o in report["orphan_notes"]}
    assert orphan.record.id in orphan_ids
    assert target.record.id not in orphan_ids


def test_consolidate_memories_supersedes_duplicate_lower_confidence(tmp_path):
    store = MarkdownMemoryStore(tmp_path)
    store.ensure_layout()

    dup = store.remember(
        title="Use WAL mode for SQLite",
        body="Draft note about WAL mode.",
        scope=MemoryScope.PROJECT,
        projects=["tm-second-brain"],
        confidence=ConfidenceLevel.UNVERIFIED,
    )
    canonical = store.remember(
        title="Use WAL mode for SQLite!",
        body="Verified note about WAL mode.",
        scope=MemoryScope.PROJECT,
        projects=["tm-second-brain"],
        confidence=ConfidenceLevel.VERIFIED,
    )

    dry = consolidate_memories(store, similarity_threshold=0.8, dry_run=True)
    assert dry["consolidated_count"] == 1
    assert store.get(dup.record.id).status == LifecycleStatus.ACTIVE

    applied = consolidate_memories(store, similarity_threshold=0.8, dry_run=False)
    assert applied["consolidated_count"] == 1
    assert applied["merges"][0]["canonical_id"] == canonical.record.id
    assert applied["merges"][0]["superseded_id"] == dup.record.id

    reloaded = store.get(dup.record.id)
    assert reloaded is not None
    assert reloaded.status == LifecycleStatus.SUPERSEDED
    assert reloaded.superseded_by == canonical.record.id


def test_session_journal_handoff_and_cli(tmp_path, capsys):
    store = MarkdownMemoryStore(tmp_path)
    store.ensure_layout()

    journal = SessionJournal(tmp_path)
    rec = journal.record_handoff(
        from_agent="antigravity",
        to_agent="hermes",
        summary="Completed CI fixes across 6 repos.",
        next_steps=["Merge PRs", "Run nightly lint"],
        project="molavi-ecosystem",
    )
    assert rec["from_agent"] == "antigravity"
    assert rec["to_agent"] == "hermes"

    latest = journal.get_latest_handoff(to_agent="hermes")
    assert latest is not None
    assert latest["summary"] == "Completed CI fixes across 6 repos."

    rc = cli_main([
        "--vault", str(tmp_path),
        "handoff", "record",
        "--from-agent", "hermes",
        "--to-agent", "codex",
        "--summary", "Ready for next task",
        "--next", "Verify tests",
    ])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["from_agent"] == "hermes"
    assert out["to_agent"] == "codex"

    rc2 = cli_main(["--vault", str(tmp_path), "lint"])
    assert rc2 == 0
