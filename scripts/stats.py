"""Summarize .safecracker/runs.jsonl as a Markdown report.

Usage: python3 stats.py [--project DIR] [--out FILE] [--json]
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from safecracker_common import MODEL_STRENGTH, SAFECRACKER_DIR, RUNS_FILE

TOKEN_KEYS = ("input", "cache_write", "cache_read", "output")


def load_runs(path):
    runs = []
    if not path.is_file():
        return runs
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            runs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return runs


def add_tokens(a, b):
    return {k: a.get(k, 0) + (b or {}).get(k, 0) for k in TOKEN_KEYS}


def summarize(runs):
    tasks = defaultdict(lambda: {
        "reviews": {}, "gate_blocks": 0, "diff": None,
        "agents": {}, "first_ts": None, "last_ts": None, "writer_ids": [], "writer_models": []})
    coordinator, consultant, prs, peaks, owner_reviews = {}, {}, {}, {}, {}
    noise, still_open, labelled = Counter(), 0, 0
    models = {"writer": {}, "reviewer": {}}
    for r in runs:
        role = r.get("role")
        if role == "pr":
            prs[r.get("url") or len(prs)] = r  # the last record for a PR wins
            continue
        if role == "coordinator":
            coordinator[r.get("session_id")] = r.get("tokens") or {}
            if r.get("peak_context"):
                peaks[r.get("session_id")] = max(peaks.get(r.get("session_id"), 0), r["peak_context"])
            continue
        if role == "reviewer" and r.get("kind") == "owner-review":
            # /safecracker:review: the owner's own review, not a round of a task's review loop.
            owner_reviews[r.get("agent_id") or len(owner_reviews)] = r
            continue
        if role == "consultant":
            consultant[r.get("agent_id")] = r
            continue
        if role == "owner":
            if r.get("kind") == "noise":
                noise[r.get("category") or "unknown"] += 1
            continue
        if role == "reviewer" and r.get("items"):
            still_open += r.get("still_open", 0)
            labelled += len(r["items"])
        if role not in ("writer", "reviewer"):
            continue
        t = tasks[r.get("branch") or "(no branch)"]
        t["first_ts"] = t["first_ts"] or r.get("ts")
        t["last_ts"] = r.get("ts")
        # Transcript totals are cumulative per agent, so the last record wins.
        t["agents"][r.get("agent_id")] = (role, r.get("tokens") or {})
        if r.get("model"):
            models[role][r.get("agent_id")] = r["model"]
            if role == "writer" and r.get("kind") != "tests" and r.get("agent_id") not in t["writer_ids"]:
                t["writer_ids"].append(r.get("agent_id"))
                t["writer_models"].append(family(r["model"]))
        if role == "writer":
            t["gate_blocks"] += 1 if r.get("sent_back") else 0
            t["diff"] = r.get("diff") or t["diff"]
        else:
            # A hook can fire twice for one review; the last record for an agent wins.
            key = r.get("agent_id") or f"review-{len(t['reviews'])}"
            t["reviews"].pop(key, None)
            t["reviews"][key] = (r.get("verdict", "UNKNOWN"), r.get("findings") or [])

    tokens_by_role = {"coordinator": {}, "writer": {}, "reviewer": {}, "consultant": {}}
    for tok in coordinator.values():
        tokens_by_role["coordinator"] = add_tokens(tokens_by_role["coordinator"], tok)
    for r in consultant.values():
        tokens_by_role["consultant"] = add_tokens(tokens_by_role["consultant"], r.get("tokens"))
    for r in owner_reviews.values():
        tokens_by_role["reviewer"] = add_tokens(tokens_by_role["reviewer"], r.get("tokens"))
    consult_verdicts = Counter(r.get("verdict", "UNKNOWN") for r in consultant.values())

    rows, findings = [], Counter()
    for branch, t in tasks.items():
        task_tokens = {}
        for role, tok in t["agents"].values():
            tokens_by_role[role] = add_tokens(tokens_by_role[role], tok)
            task_tokens = add_tokens(task_tokens, tok)
        verdicts = [verdict for verdict, _ in t["reviews"].values()]
        task_findings = [cat for _, cats in t["reviews"].values() for cat in cats]
        findings.update(task_findings)
        diff = t["diff"] or {}
        rows.append({
            "branch": branch,
            "rounds": len(verdicts),
            "first_verdict": verdicts[0] if verdicts else None,
            "final_verdict": verdicts[-1] if verdicts else None,
            # Every review's verdict was read. Without that, rounds and approvals are guesses.
            "recorded": bool(verdicts) and "UNKNOWN" not in verdicts,
            "findings": len(task_findings),
            "gate_blocks": t["gate_blocks"],
            "insertions": diff.get("insertions", 0),
            "deletions": diff.get("deletions", 0),
            "tokens": task_tokens,
            "first_ts": t["first_ts"],
            # The model the task's writer started on, and whether it was moved up a model later.
            "writer_model": t["writer_models"][0] if t["writer_models"] else None,
            "escalated": len(set(t["writer_models"])) > 1,
        })
    rows.sort(key=lambda row: row["first_ts"] or "")

    reviewed = [r for r in rows if r["recorded"]]
    approved = [r for r in reviewed if r["final_verdict"] == "APPROVED"]
    by_writer = {}
    for r in reviewed:
        if not r["writer_model"]:
            continue
        b = by_writer.setdefault(r["writer_model"], {"tasks": 0, "first_pass": 0, "rounds": 0, "escalated": 0,
                                                     "tokens": 0})
        b["tasks"] += 1
        b["first_pass"] += r["first_verdict"] == "APPROVED"
        b["rounds"] += r["rounds"]
        b["escalated"] += r["escalated"]
        b["tokens"] += total_input(r["tokens"]) + r["tokens"].get("output", 0)
    return {
        "tasks": len(rows),
        "reviewed": len(reviewed),
        "reviews_not_recorded": sum(1 for r in rows if r["rounds"] and not r["recorded"]),
        "approved": len(approved),
        "first_pass_approved": sum(r["first_verdict"] == "APPROVED" for r in reviewed),
        "review_rounds": sum(r["rounds"] for r in reviewed),
        "findings_total": sum(findings.values()),
        "findings_by_category": dict(findings.most_common()),
        "noise_by_category": dict(noise.most_common()),
        "still_open": still_open,
        "findings_logged": labelled,
        "gate_blocks": sum(r["gate_blocks"] for r in rows),
        "tasks_caught_by_gate": sum(1 for r in rows if r["gate_blocks"]),
        "insertions": sum(r["insertions"] for r in rows),
        "deletions": sum(r["deletions"] for r in rows),
        "tokens_by_role": tokens_by_role,
        # How many runs of each agent used each model, so a change of model shows up.
        "models_by_role": {role: dict(Counter(m.values()).most_common()) for role, m in models.items() if m},
        "by_writer_model": by_writer,
        "coordinator_sessions": len(coordinator),
        "coordinator_peaks": sorted(peaks.values()),
        "owner_reviews": dict(Counter(r.get("verdict", "UNKNOWN") for r in owner_reviews.values()).most_common()),
        "consultant_runs": dict(consult_verdicts.most_common()),
        "prs_logged": len(prs),
        "prs_without_approved_review": [
            {"branch": p.get("branch"), "url": p.get("url"), "review": p.get("review")}
            for p in prs.values() if p.get("review") != "approved"
        ],
        "rows": rows,
    }


def family(model):
    """claude-opus-5-5 -> opus, so a task can be grouped by the kind of model that wrote it."""
    return next((a for a in MODEL_STRENGTH if a in (model or "")), model)


def fmt_tokens(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def pct(part, whole):
    return f"{round(100 * part / whole)}%" if whole else "n/a"


def total_input(tok):
    return sum(tok.get(k, 0) for k in ("input", "cache_write", "cache_read"))


def render(s):
    if not (s["tasks"] or s["consultant_runs"] or s.get("owner_reviews") or s.get("coordinator_peaks")):
        return "# safecracker stats\n\nNo runs logged yet. Stats appear after the first task.\n"
    not_recorded = s.get("reviews_not_recorded", 0)
    lines = [
        "# safecracker stats",
        "",
        f"- **Tasks:** {s['tasks']} ({s['reviewed']} reviewed, {s['approved']} approved)",
    ]
    if not_recorded:
        had = "task had" if not_recorded == 1 else "tasks had"
        lines.append(f"- **Reviews not recorded:** {not_recorded} {had} a review whose verdict safecracker "
                     "couldn't read, so they're left out of the approval and review-round figures")
    lines += [
        f"- **Approved on the first review:** {s['first_pass_approved']} of {s['reviewed']} "
        f"({pct(s['first_pass_approved'], s['reviewed'])})",
        "- **Review rounds per reviewed task:** "
        + (f"{s['review_rounds'] / s['reviewed']:.1f}" if s["reviewed"] else "n/a"),
        f"- **Must-fix findings from the reviewer:** {s['findings_total']}",
        f"- **Times the test gate sent the writer back:** {s['gate_blocks']} "
        f"(in {s['tasks_caught_by_gate']} of {s['tasks']} tasks)",
        f"- **Lines changed:** +{s['insertions']} / -{s['deletions']}",
    ]
    unreviewed = s.get("prs_without_approved_review") or []
    if unreviewed:
        reasons = {"none": "no review", "unrecorded": "verdict not recorded", "changes-required": "changes requested",
                   "changed-after-review": "changed after review"}
        lines.append(f"- **PRs opened without an approved review:** {len(unreviewed)} of {s['prs_logged']} ("
                     + ", ".join(f"`{p['branch']}`: {reasons.get(p['review'], p['review'])}" for p in unreviewed) + ")")
    if s.get("models_by_role"):
        lines.append("- **Models:** " + "; ".join(
            f"{role} " + ", ".join(f"{model} ({n} run{'s' if n != 1 else ''})" for model, n in used.items())
            for role, used in s["models_by_role"].items()))
    if s["consultant_runs"]:
        lines.append(f"- **Consultant runs:** {sum(s['consultant_runs'].values())} ("
                     + ", ".join(f"{v.lower()}: {n}" for v, n in s["consultant_runs"].items()) + ")")
    lines.append("")
    if s["findings_by_category"]:
        noise = s.get("noise_by_category") or {}
        if noise:
            lines += ["## Reviewer findings by category", "",
                      "Noise is what you marked with /safecracker:noise. Useful is the rest: the share of "
                      "findings you didn't mark, so it's an upper bound until you've gone through them.", "",
                      "| Category | Count | Marked as noise | Useful |", "|---|---:|---:|---:|"]
            for cat, n in s["findings_by_category"].items():
                marked = noise.get(cat, 0)
                lines.append(f"| {cat} | {n} | {marked} | {pct(n - marked, n)} |")
            total, marked = sum(s["findings_by_category"].values()), sum(noise.values())
            lines.append(f"| **all** | {total} | {marked} | {pct(total - marked, total)} |")
        else:
            lines += ["## Reviewer findings by category", "", "| Category | Count |", "|---|---:|"]
            lines += [f"| {cat} | {n} |" for cat, n in s["findings_by_category"].items()]
        if s.get("findings_logged"):
            lines += ["", f"{s['still_open']} of the {s['findings_logged']} findings logged since 0.9.0 were "
                      "raised again after a fix round (\"still open\")."]
        lines.append("")
    lines += ["## Tokens by agent", "", "| Agent | Input (incl. cache) | Cache reads | Output |",
              "|---|---:|---:|---:|"]
    for role, tok in s["tokens_by_role"].items():
        lines.append(f"| {role} | {fmt_tokens(total_input(tok))} | "
                     f"{fmt_tokens(tok.get('cache_read', 0))} | {fmt_tokens(tok.get('output', 0))} |")
    coordinator = s["tokens_by_role"].get("coordinator") or {}
    if coordinator and s["tasks"]:
        lines += ["", f"The coordinator used {fmt_tokens(total_input(coordinator) // s['tasks'])} input tokens per task "
                  f"across {s.get('coordinator_sessions', 0)} session(s), most of it re-reading the session's own "
                  "history. Clearing it with /clear after each merge keeps that down."]
    peaks = s.get("coordinator_peaks") or []
    if peaks:
        lines += ["", f"Coordinator sessions grew to {fmt_tokens(peaks[-1])} tokens at most "
                  f"(the median session's largest request: {fmt_tokens(peaks[len(peaks) // 2])}). The compact_window "
                  "setting caps it."]
    owner = s.get("owner_reviews") or {}
    if owner:
        lines += ["", f"/safecracker:review ran {sum(owner.values())} time(s): "
                  + ", ".join(f"{n} {v}" for v, n in owner.items()) + ". These aren't counted in the task numbers."]
    by_writer = s.get("by_writer_model") or {}
    if by_writer:
        lines += ["", "## By writer model", "",
                  "Reviewed tasks, by the model the writer started on. Escalated means it moved up a model.", "",
                  "| Writer | Tasks | Approved on the first review | Review rounds per task | Escalated | "
                  "Tokens per task |", "|---|---:|---:|---:|---:|---:|"]
        for model in sorted(by_writer, key=lambda m: MODEL_STRENGTH.index(m) if m in MODEL_STRENGTH else 99):
            b = by_writer[model]
            lines.append(f"| {model} | {b['tasks']} | {b['first_pass']} ({pct(b['first_pass'], b['tasks'])}) | "
                         f"{b['rounds'] / b['tasks']:.1f} | {b['escalated']} | {fmt_tokens(b['tokens'] // b['tasks'])} |")
    lines += ["", "## Tasks", "",
              "| Branch | Writer | Review rounds | First review | Final | Findings | Gate send-backs | Lines | "
              "Tokens (in / out) |",
              "|---|---|---:|---|---|---:|---:|---|---|"]
    for r in s["rows"]:
        writer = (r.get("writer_model") or "-") + (" ↑" if r.get("escalated") else "")
        lines.append(
            f"| `{r['branch']}` | {writer} | {r['rounds']} | {r['first_verdict'] or '-'} | "
            f"{r['final_verdict'] or '-'} | {r['findings']} | {r['gate_blocks']} | "
            f"+{r['insertions']} / -{r['deletions']} | "
            f"{fmt_tokens(total_input(r['tokens']))} / {fmt_tokens(r['tokens'].get('output', 0))} |"
        )
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".")
    parser.add_argument("--out")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarize(load_runs(Path(args.project) / SAFECRACKER_DIR / RUNS_FILE))
    text = json.dumps(summary, indent=2) if args.json else render(summary)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
