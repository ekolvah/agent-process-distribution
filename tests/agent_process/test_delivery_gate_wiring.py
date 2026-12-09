"""The hook wiring of `.claude/settings.json`.

The turn-boundary `Stop` gate was removed (change v2-4a-review-protection, design D2), so
no `Stop` event is wired.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
_CLAUDE_SETTINGS = _REPO / ".claude" / "settings.json"


def _settings() -> Any:
    return json.loads(_CLAUDE_SETTINGS.read_text(encoding="utf-8"))


def test_claude_wires_no_stop_hook() -> None:
    assert "Stop" not in _settings()["hooks"]
