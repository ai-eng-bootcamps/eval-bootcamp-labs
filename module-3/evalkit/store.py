"""The fixture store: recorded real-model completions, resolved by explicit key.

Fixture files are JSONL, one file per pack. The first record of a pack is its
provenance ({"record": "provenance", "model": ..., "captured": ...,
"scenario_pack": ..., "note": ...}); every following record is a completion
keyed by (model, prompt_version, app_version, conversation_id, turn,
run_index).

Keys are explicit - never derived by hashing prompt content - so a whitespace
edit to a prompt cannot silently change which recording is served, and a
missing key fails loudly instead of matching the wrong recording.
"""

from __future__ import annotations

import json
from pathlib import Path

KEY_FIELDS = ("model", "prompt_version", "app_version", "conversation_id", "turn", "run_index")


class FixtureStore:
    """Loads every *.jsonl pack in a directory and resolves completions by key."""

    def __init__(self, fixtures_dir: str | Path = "data/fixtures"):
        self.fixtures_dir = Path(fixtures_dir)
        self.records: dict[tuple, dict] = {}
        self.provenance: dict[str, dict] = {}
        for path in sorted(self.fixtures_dir.glob("*.jsonl")):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    if rec.get("record") == "provenance":
                        self.provenance[path.name] = rec
                    elif rec.get("record") == "completion":
                        self.records[self._key(rec["key"])] = rec

    @staticmethod
    def _key(d: dict) -> tuple:
        return tuple(d[k] for k in KEY_FIELDS)

    def get(self, **key) -> dict:
        """Return the completion record for one exact key; KeyError if absent."""
        k = self._key(key)
        try:
            return self.records[k]
        except KeyError:
            raise KeyError(
                f"no recorded completion for key {dict(zip(KEY_FIELDS, k))} "
                f"in {self.fixtures_dir}/"
            ) from None

    def runs(self, model: str, conversation_id: str, prompt_version: str = "v1",
             app_version: str = "v1", turn: int = 1) -> list[dict]:
        """All recorded runs for one conversation, ordered by run_index."""
        out = [
            rec for key, rec in self.records.items()
            if key[:5] == (model, prompt_version, app_version, conversation_id, turn)
        ]
        return sorted(out, key=lambda rec: rec["key"]["run_index"])

    def models(self) -> list[str]:
        """The distinct key-level model names present in the loaded packs."""
        return sorted({key[0] for key in self.records})
