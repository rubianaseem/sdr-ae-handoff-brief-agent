"""SDR-to-AE handoff brief agent.

Reads booked meetings, pulls the handoff facts out of messy SDR notes,
scores each meeting against a handoff checklist, sends weak handoffs back
to the SDR with specific questions, and writes a one-page brief for every
meeting that is ready for the AE.

Runs with no API key (rules + templates). If ANTHROPIC_API_KEY is set,
Claude rewrites the brief summary and the first-call opener.
"""

import argparse
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---------------------------------------------------------------- config
# The handoff checklist. Each item has a weight; weights add up to 100.
CHECKLIST = {
    "why_now": 20,           # trigger or timing event
    "confirmed_pain": 20,    # pain in the buyer's words
    "reply_context": 10,     # what they replied to and what they said
    "stakeholders": 15,      # who else is involved / who signs
    "current_tools": 10,     # the stack around the problem
    "promised_agenda": 15,   # what the SDR told them the AE call covers
    "risks_known": 10,       # objections, competitors, contracts surfaced
}
READY_SCORE = 70        # at or above: brief goes to the AE
SEND_BACK_SCORE = 40    # between this and READY: back to the SDR with questions
SHORT_NOTICE_HOURS = 24 # a gap this close to the meeting is urgent

KNOWN_TOOLS = ["salesforce", "hubspot", "gong", "outreach", "salesloft",
               "chili piper", "leandata", "zoominfo", "apollo", "clay",
               "spreadsheets", "excel", "marketo", "pipedrive"]
COMPETITOR_WORDS = ["competitor", "evaluating", "also looking at", "vs "]
OBJECTION_PATTERNS = {
    "price": r"\b(price|pricing|expensive|too much|cost)\b",
    "existing contract": r"\b(just signed|contract|renewal|locked in)\b",
    "timing": r"\b(next year|not now|not right now|later|after q\d)\b",
    "implementation fear": r"\b(implementation|rollout|migration risk|another \d+-month)\b",
}
NEGATIVE_INTENT = r"\b(not interested|no budget|no need|unsubscribe)\b"
SENIOR_TITLES = r"\b(vp|vice president|head|director|chief|c[ero]o|founder|owner)\b"
JUNIOR_TITLES = r"\b(coordinator|intern|assistant|associate)\b"


# ---------------------------------------------------------------- ingest
def norm_domain(d: str) -> str:
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://", "", d)
    d = re.sub(r"^www\.", "", d)
    return d.split("/")[0]


def load_meetings(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in list(r.items()):
            r[k] = (v or "").strip()
        r["domain_norm"] = norm_domain(r.get("domain", ""))
        try:
            r["meeting_dt"] = datetime.strptime(r["meeting_at"], "%Y-%m-%d %H:%M")
        except (KeyError, ValueError):
            r["meeting_dt"] = None
    return rows


# ---------------------------------------------------------------- extract
def split_sentences(notes: str):
    """SDR notes are free text. Split them into sentences we can classify."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", notes)
    return [p.strip().rstrip(".") for p in parts if p.strip()]


def labelled(sentences, labels):
    """Return the text of the first sentence that starts with 'Label:'."""
    for s in sentences:
        m = re.match(rf"\s*({'|'.join(labels)})\s*:\s*(.+)", s, re.I)
        if m:
            return m.group(2).strip()
    return ""


TIMING_WORDS = r"\b(by|before|deadline|end of|go live|this quarter|q[1-4]|planning)\b"


def extract_facts(r):
    notes = r.get("sdr_notes", "")
    low = notes.lower()
    sentences = split_sentences(notes)
    facts = {}

    facts["confirmed_pain"] = labelled(sentences, ["pain"])
    timing = [re.sub(r"^\w+\s*:\s*", "", s) for s in sentences
              if re.search(TIMING_WORDS, s, re.I)
              and not re.match(r"\s*(pain|promised|next step)\s*:", s, re.I)]
    facts["why_now"] = "; ".join(x for x in [r.get("trigger_signal", "")] + timing if x)

    facts["reply_context"] = ""
    if r.get("outreach_line") and r.get("prospect_reply"):
        facts["reply_context"] = f'Replied "{r["prospect_reply"]}" to: "{r["outreach_line"]}"'
    elif r.get("prospect_reply"):
        facts["reply_context"] = f'Said: "{r["prospect_reply"]}" (no outreach line logged)'

    people = [p.strip() for p in r.get("other_stakeholders", "").split(",") if p.strip()]
    for s in sentences:
        m = re.search(r"^(.+?)\s+(signs|owns budget|approves)\b(.*)$", s, re.I)
        if m:
            people.append(f"{m.group(1)} {m.group(2)}{m.group(3)}".strip())
    facts["stakeholders"] = people

    facts["current_tools"] = [t for t in KNOWN_TOOLS if t in low]
    facts["promised_agenda"] = labelled(sentences, ["promised", "agenda"])
    facts["next_step"] = labelled(sentences, ["next step"])

    objections = [name for name, pat in OBJECTION_PATTERNS.items() if re.search(pat, low)]
    if any(w in low for w in COMPETITOR_WORDS):
        objections.append("competitor in play")
    facts["risks"] = objections
    return facts


# ---------------------------------------------------------------- score
def score(r, facts, seen_domains, as_of):
    points, gaps, flags = 0, [], []
    present = {
        "why_now": bool(facts["why_now"]),
        "confirmed_pain": len(facts["confirmed_pain"]) > 15,
        "reply_context": bool(facts["reply_context"]),
        "stakeholders": bool(facts["stakeholders"]),
        "current_tools": bool(facts["current_tools"]),
        "promised_agenda": bool(facts["promised_agenda"]),
        "risks_known": bool(facts["risks"]),
    }
    for item, ok in present.items():
        if ok:
            points += CHECKLIST[item]
        else:
            gaps.append(item)

    notes_low = r.get("sdr_notes", "").lower()
    if re.search(NEGATIVE_INTENT, notes_low):
        flags.append("notes say not interested")
    if not r.get("ae_owner"):
        flags.append("no AE owner assigned")
    if r["domain_norm"] in seen_domains:
        flags.append(f"same account as {seen_domains[r['domain_norm']]}")
    if r.get("existing_open_deal", "").lower() == "yes":
        flags.append("account already has an open deal")
    if not facts["stakeholders"]:
        flags.append("single-threaded")
    title = r.get("contact_title", "").lower()
    if re.search(JUNIOR_TITLES, title) and not re.search(SENIOR_TITLES, title):
        flags.append("junior contact, no buyer identified")
    hours_left = None
    if r["meeting_dt"]:
        hours_left = (r["meeting_dt"] - as_of).total_seconds() / 3600
        if hours_left < 0:
            flags.append("meeting time is in the past")
        elif hours_left < SHORT_NOTICE_HOURS and gaps:
            flags.append(f"meeting in {hours_left:.0f}h with gaps")
    else:
        flags.append("meeting time missing or unreadable")
    return points, gaps, flags, hours_left


def decide(points, flags):
    if "notes say not interested" in flags:
        return "reject_or_requalify"
    if any(f.startswith("same account") or f == "account already has an open deal" for f in flags):
        return "merge_review"
    if points >= READY_SCORE and "no AE owner assigned" not in flags:
        return "ready_for_ae"
    if points >= SEND_BACK_SCORE:
        return "send_back_to_sdr"
    return "not_ready"


GAP_QUESTIONS = {
    "why_now": "What triggered this meeting now? A hire, a deadline, a lost deal, a planning cycle?",
    "confirmed_pain": "What problem did they describe, in their words? One sentence.",
    "reply_context": "Which line in the outreach did they reply to, and what exactly did they say?",
    "stakeholders": "Who else is involved, and who signs off on budget?",
    "current_tools": "What tools do they use today around this problem?",
    "promised_agenda": "What did you tell them the AE call would cover?",
    "risks_known": "Any pushback so far: price, timing, an existing contract, a competitor?",
}


def revops_action(status, flags):
    """What the ops owner (not the SDR) should do with this row."""
    if status == "reject_or_requalify":
        return "Ask the SDR to confirm intent; move back to nurture if it is a no"
    if status == "merge_review":
        return "Merge into the existing account/deal and give one AE the meeting"
    if "no AE owner assigned" in flags:
        return "Assign an AE owner before the meeting"
    if status == "not_ready":
        return "Hold the meeting slot; SDR fills the gaps or reschedules"
    return "SDR answers the questions, then rerun"


# ---------------------------------------------------------------- write
def template_brief(r, facts, points, flags):
    pain = facts["confirmed_pain"] or "not captured"
    lower_first = lambda t: t[0].lower() + t[1:] if t else t
    agenda = facts["promised_agenda"]
    opener = (f"\"{r['contact_name'].split()[0]}, when you spoke with {r['sdr'].split()[0]} you said "
              f"{lower_first(pain) if pain != 'not captured' else 'this was a priority'}. "
              f"Has anything changed since then?"
              + (f" The plan for today is to {lower_first(agenda)}." if agenda else "") + "\"")
    open_qs = []
    if not any(w in s.lower() for s in facts["stakeholders"] for w in ("sign", "budget", "approves")):
        open_qs.append("Who signs off, and what is their process?")
    if "competitor in play" in facts["risks"]:
        open_qs.append("What would make them pick one option over the other?")
    if not facts["next_step"]:
        open_qs.append("What next step should this call earn (pilot, scoping call, stakeholder intro)?")
    open_qs.append("What does success look like 90 days after they fix this?")
    return {
        "summary": f"{r['company']} ({r['contact_title']}) wants help with: {pain}",
        "opener": opener,
        "open_questions": open_qs,
    }


def claude_brief(r, facts, points, flags):
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        prompt = (
            "You write SDR-to-AE handoff briefs. Use ONLY the facts given; never invent "
            "numbers, names or quotes. Return JSON with keys summary (one sentence), "
            "opener (what the AE says in the first 30 seconds, referencing what the buyer "
            "already said), open_questions (list of 3-4 questions the AE still needs answered).\n\n"
            f"Meeting row: {json.dumps({k: v for k, v in r.items() if k != 'meeting_dt'})}\n"
            f"Extracted facts: {json.dumps(facts)}\nFlags: {flags}"
        )
        msg = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        text = msg.content[0].text
        data = json.loads(text[text.find("{"): text.rfind("}") + 1])
        if {"summary", "opener", "open_questions"} <= data.keys():
            return data
    except Exception as e:  # fall back quietly to the template
        print(f"  [claude] fell back to template for {r['meeting_id']}: {e}")
    return None


def render_markdown(r, facts, points, flags, brief, hours_left):
    lines = [
        f"# Handoff brief: {r['company']}",
        "",
        f"Meeting: {r['meeting_at']} | Contact: {r['contact_name']}, {r['contact_title']} | "
        f"SDR: {r['sdr']} | AE: {r['ae_owner'] or 'unassigned'} | Handoff score: {points}/100",
        "",
        f"**Summary.** {brief['summary']}",
        "",
        "## What the SDR already learned",
        f"- Why now: {facts['why_now'] or 'not captured'}",
        f"- Confirmed pain: {facts['confirmed_pain'] or 'not captured'}",
        f"- Reply context: {facts['reply_context'] or 'not captured'}",
        f"- Stakeholders: {', '.join(facts['stakeholders']) or 'only the contact'}",
        f"- Current tools: {', '.join(facts['current_tools']) or 'not captured'}",
        f"- Promised agenda: {facts['promised_agenda'] or 'not captured'}",
        f"- Risks: {', '.join(facts['risks']) or 'none surfaced'}",
        "",
        "## Open with",
        brief["opener"],
        "",
        "## Still to find out",
    ]
    lines += [f"- {q}" for q in brief["open_questions"]]
    if flags:
        lines += ["", "## Watch-outs"] + [f"- {f}" for f in flags]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- main
def run(input_path, out_dir, as_of):
    rows = load_meetings(input_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "briefs").mkdir(exist_ok=True)
    use_claude = bool(os.getenv("ANTHROPIC_API_KEY"))
    print(f"Loaded {len(rows)} booked meetings. Mode: {'Claude + rules' if use_claude else 'rules only (no API key)'}")

    seen, review, crm = {}, [], []
    for r in rows:
        facts = extract_facts(r)
        points, gaps, flags, hours_left = score(r, facts, seen, as_of)
        seen.setdefault(r["domain_norm"], r["meeting_id"])
        status = decide(points, flags)

        if status == "ready_for_ae":
            brief = claude_brief(r, facts, points, flags) or template_brief(r, facts, points, flags)
            path = out_dir / "briefs" / f"{r['meeting_id']}.md"
            path.write_text(render_markdown(r, facts, points, flags, brief, hours_left), encoding="utf-8")
        else:
            urgency = "urgent" if hours_left is not None and 0 <= hours_left < SHORT_NOTICE_HOURS else "normal"
            review.append({
                "meeting_id": r["meeting_id"], "company": r["company"], "sdr": r["sdr"],
                "status": status, "score": points, "urgency": urgency,
                "flags": "; ".join(flags),
                "questions_for_sdr": " | ".join(GAP_QUESTIONS[g] for g in gaps),
                "revops_action": revops_action(status, flags),
            })

        crm.append({
            "meeting_id": r["meeting_id"], "domain": r["domain_norm"],
            "handoff_status": status, "handoff_score": points,
            "handoff_gaps": ";".join(gaps),
            "why_now": facts["why_now"], "confirmed_pain": facts["confirmed_pain"],
            "stakeholders": ";".join(facts["stakeholders"]),
            "current_tools": ";".join(facts["current_tools"]),
            "risks": ";".join(facts["risks"]),
        })
        print(f"  {r['meeting_id']:7} {r['company'][:24]:24} score {points:3}  {status}"
              + (f"  [{'; '.join(flags)}]" if flags else ""))

    for name, data in [("review_queue.csv", review), ("crm_update.csv", crm)]:
        if data:
            with (out_dir / name).open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
                w.writeheader()
                w.writerows(data)

    ready = sum(1 for c in crm if c["handoff_status"] == "ready_for_ae")
    print(f"\nReady for AE: {ready}. In review queue: {len(review)}.")
    print(f"Briefs: {out_dir/'briefs'}  Review queue: {out_dir/'review_queue.csv'}  CRM file: {out_dir/'crm_update.csv'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="SDR-to-AE handoff brief agent")
    ap.add_argument("--input", default="sample_meetings.csv")
    ap.add_argument("--out", default="out")
    ap.add_argument("--as-of", default="2026-10-29 08:00",
                    help="'now' for the meeting-timing checks, YYYY-MM-DD HH:MM (use 'now' for real runs)")
    a = ap.parse_args()
    as_of = datetime.now() if a.as_of == "now" else datetime.strptime(a.as_of, "%Y-%m-%d %H:%M")
    run(Path(a.input), Path(a.out), as_of)
