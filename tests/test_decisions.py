"""/safecracker:decisions reads numbered decisions, and older 'Assumption N (pending...)' lines."""

import decisions
from conftest import ROOT, run_hook

PLAN = """# Plan

## Tasks
- [x] 1. Login
- [ ] 2. Cart

## Decisions
- D1 · accepted · 2026-12-20: Only the verified host is scanned.
  Owner (2026-12-20): "verified host only, never subdomains"
- D2 · replaced by D4 · 2026-12-21: Cap findings at 50.
- D3 · pending · 2026-12-29 · task 2: A JWT with no role isn't reported. Took the quieter option.
- D4 · blocking · 2026-12-30 · task 2: Cap findings at 100 or 500? Options: A) 100 B) 500
- D5 · rejected · 2026-12-30: Store scan results for 90 days.
  Owner (2026-12-30): "no, we keep nothing"
"""

LEGACY = """## Decisions/assumptions
- Assumption 59 (pending: no answer from the owner): stored bundle text maps non-ASCII bytes to \\x1a.
- Assumption 60: every cap marks the counts it affects as a floor. Approved by the owner.
- **Assumption 61** (pending: no answer from the owner): Supabase keys use an 80% rule.
  Owner (2026-12-29): "drop the 80% rule"
"""


def test_statuses_are_read():
    got = {d["number"]: d["status"] for d in decisions.parse(PLAN)}
    assert got == {1: "accepted", 2: "replaced by D4", 3: "pending", 4: "blocking", 5: "rejected"}


def test_older_assumption_lines_are_read_too():
    got = {d["number"]: d["status"] for d in decisions.parse(LEGACY)}
    assert got == {59: "pending", 60: "accepted", 61: "answered"}


def test_the_last_entry_for_a_number_wins():
    text = PLAN + "- D3 · accepted · 2026-12-31: A JWT with no role isn't reported.\n"
    assert {d["number"]: d["status"] for d in decisions.parse(text)}[3] == "accepted"


def test_the_report_puts_blocking_first_and_skips_closed_ones(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "PLAN.md").write_text(PLAN)
    out = decisions.report(tmp_path)
    assert out.startswith("2 open decision(s) in docs/PLAN.md, out of 5")
    assert out.index("## Blocking") < out.index("### D4") < out.index("## Pending") < out.index("### D3")
    assert "### D1" not in out and "### D5" not in out and "Options: A) 100 B) 500" in out
    assert decisions.open_counts(tmp_path) == (2, 1)


def test_no_plan_or_no_decisions(tmp_path):
    assert "no docs/PLAN.md yet" in decisions.report(tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "PLAN.md").write_text("# Plan\n\n- [ ] 1. Login\n")
    assert "no numbered decisions yet" in decisions.report(tmp_path)


def test_a_new_session_hears_about_open_decisions(repo):
    (repo / "docs").mkdir()
    (repo / "docs" / "PLAN.md").write_text(PLAN)
    out = run_hook("session_start.py", {"source": "clear"}, repo).stdout
    assert "Open decisions in docs/PLAN.md: 2 (1 blocking)" in out and "/safecracker:decisions" in out


def test_the_skill_keeps_the_owners_words_out_of_the_shell():
    text = (ROOT / "skills" / "decisions" / "SKILL.md").read_text()
    head, body = text.split("---", 2)[1:]
    assert "disable-model-invocation: true" in head and "context: fork" not in head  # the Planner records them
    command = next(line for line in body.splitlines() if line.startswith("!`"))
    assert "$ARGUMENTS" not in command
    assert "copied exactly" in body and "never paraphrase" in body
