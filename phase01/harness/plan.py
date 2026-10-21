"""Keeps docs/AIDSM-SYC1_project_plan.md current: ticks a task, with a timestamp, when it starts or finishes.

    python -m harness.plan done S1.7 "LITE 47 s, STANDARD 12 min, FULL 41 min"
    python -m harness.plan start S2.1
    python -m harness.plan wait G2 "Stephane decides whether the secondary model runs"

Every task line in the plan ends with a hidden id, <!-- S2.1 -->. Only the status part of a line changes.
In smoke mode (AIDSM_SMOKE=1) nothing is written.
"""
import re
import sys

from .common import KIT, SMOKE, now

PLAN = KIT / "docs" / "AIDSM-SYC1_project_plan.md"
LINE = re.compile(r"^(?P<ind>\s*)- \[(?P<box>[ x])\] (?P<text>.*?)(?P<status> — (?:✅ done|⏳ started|⛔ waiting|❌ failed) .*?)?"
                  r"(?P<id> <!-- (?P<tid>[\w.\-]+) -->)\s*$")


def _stamp():
    return now()[:16].replace("T", " ")


def mark(task_id, state="done", note=None):
    """state: done | start | wait | fail. Returns True if the task line was found."""
    if SMOKE or not PLAN.exists():
        return False
    lines = PLAN.read_text(encoding="utf-8").splitlines()
    found = False
    for k, line in enumerate(lines):
        m = LINE.match(line)
        if not m or m.group("tid") != task_id:
            continue
        found = True
        extra = f": {note}" if note else ""
        label = {"done": f"✅ done {_stamp()}{extra}", "start": f"⏳ started {_stamp()}{extra}",
                 "wait": f"⛔ waiting since {_stamp()}{extra}", "fail": f"❌ failed {_stamp()}{extra}"}[state]
        box = "x" if state == "done" else " "
        lines[k] = f"{m.group('ind')}- [{box}] {m.group('text')} — {label}{m.group('id')}"
    if found:
        text = "\n".join(lines) + "\n"
        text = re.sub(r"^_Last updated: .*_$", f"_Last updated: {_stamp()} (Europe/Brussels)_", text, count=1,
                      flags=re.MULTILINE)
        PLAN.write_text(text, encoding="utf-8")
    return found


if __name__ == "__main__":
    state = {"done": "done", "start": "start", "wait": "wait", "fail": "fail"}[sys.argv[1]]
    ok = mark(sys.argv[2], state, " ".join(sys.argv[3:]) or None)
    print("updated" if ok else f"task {sys.argv[2]} not found")
