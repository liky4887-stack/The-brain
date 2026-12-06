"""Append-only, hash-chained decision and event log for the local web tool.

What it is: a record of what happened in this tool (data loaded, plan made,
replan run) and of decisions a person typed in (approve, reject, defer) with
a note. Each entry holds the SHA-256 of the previous entry, so editing or
deleting an entry in the middle is detected by `verify()`.

What it is NOT: authentication or a legal signature. The tool has no login,
so the `actor` field is a label the person typed. A hash chain shows that
history was changed after the fact; it cannot show who wrote an entry, and
it cannot detect the removal of the newest entries. Recording a decision
changes no plan: applying a change is a separate replan.

Persistence: in memory by default. Set BRAIN_AUDIT_LOG to a file path to
keep the log as JSON lines across restarts (the file is read on start and
verified; a broken chain is reported, never silently repaired).
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64
DECISIONS = ("approve", "reject", "defer")
EVENT_KINDS = ("data_loaded", "plan_made", "replan_run", "decision")
MAX_FIELD = {"finding": 500, "note": 1000, "actor": 80, "detail": 500}


def _digest(prev: str, body: dict) -> str:
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((prev + canon).encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path: str | Path | None = None) -> None:
        self._lock = threading.Lock()
        self._entries: list[dict] = []
        self.path = Path(path) if path else None
        if self.path is not None and self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._entries.append(json.loads(line))

    def record(self, kind: str, **fields: str) -> dict:
        if kind not in EVENT_KINDS:
            raise ValueError(f"unknown audit kind {kind!r}")
        for k, v in fields.items():
            if not isinstance(v, str):
                raise ValueError(f"audit field {k} must be text")
            if len(v) > MAX_FIELD.get(k, 200):
                raise ValueError(f"audit field {k} is longer than {MAX_FIELD.get(k, 200)}")
        with self._lock:
            prev = self._entries[-1]["hash"] if self._entries else GENESIS
            body = {"seq": len(self._entries) + 1,
                    "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "kind": kind, **fields}
            entry = {**body, "prev": prev, "hash": _digest(prev, body)}
            self._entries.append(entry)
            if self.path is not None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
            return dict(entry)

    def entries(self) -> list[dict]:
        with self._lock:
            return [dict(e) for e in self._entries]

    def verify(self) -> dict:
        """Recompute the chain. Returns {ok, count, first_bad_seq}."""
        prev = GENESIS
        for i, e in enumerate(self.entries(), start=1):
            body = {k: v for k, v in e.items() if k not in ("prev", "hash")}
            if e.get("prev") != prev or e.get("hash") != _digest(prev, body) or e.get("seq") != i:
                return {"ok": False, "count": i - 1, "first_bad_seq": i}
            prev = e["hash"]
        return {"ok": True, "count": len(self._entries), "first_bad_seq": None}

    def snapshot(self) -> dict:
        v = self.verify()
        return {"entries": self.entries(), "chain": v, "persisted": self.path is not None,
                "note": ("Hash chain detects edits to earlier entries. It does not identify "
                         "who wrote an entry (no login: the actor is a typed label) and it "
                         "cannot detect removal of the newest entries.")}
