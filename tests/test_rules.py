"""Quick checks on the rules. Run: python -m pytest tests  (or python tests/test_rules.py)"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff_agent as h

AS_OF = datetime(2026, 10, 29, 8, 0)
ROWS = {r["meeting_id"]: r for r in h.load_meetings(Path(__file__).resolve().parents[1] / "sample_meetings.csv")}


def run_row(mid, seen=None):
    r = ROWS[mid]
    f = h.extract_facts(r)
    pts, gaps, flags, _ = h.score(r, f, seen or {}, AS_OF)
    return f, pts, gaps, flags, h.decide(pts, flags)


def test_full_handoff_is_ready():
    f, pts, gaps, flags, status = run_row("M-1001")
    assert status == "ready_for_ae" and pts == 100
    assert "salesforce" in f["current_tools"]


def test_empty_notes_not_ready_and_urgent():
    _, pts, _, flags, status = run_row("M-1002")
    assert status == "not_ready" and pts == 0
    assert any("with gaps" in x for x in flags)


def test_duplicate_domain_goes_to_merge_review():
    _, _, _, flags, status = run_row("M-1005", seen={"lumenanalytics.co": "M-1004"})
    assert status == "merge_review"


def test_negative_intent_overrides_score():
    _, pts, _, _, status = run_row("M-1006")
    assert pts >= h.SEND_BACK_SCORE and status == "reject_or_requalify"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
