> This project now lives in https://github.com/rubianaseem/gtm-engineering

# SDR-to-AE Handoff Brief Agent

An agent that checks every booked meeting against a handoff checklist, sends weak handoffs back to the SDR with specific questions, and writes a one-page brief for the AE before the first call.

Built by Rubia Naseem, GTM Engineer (12+ yrs CRM/RevOps, HubSpot & Salesforce).

## The pain point

Outbound teams book more meetings than ever, but the context that made the meeting worth booking gets lost between the reply and the calendar invite. The AE opens the CRM, finds "good fit, booked demo", and spends the first call redoing discovery the buyer already did with the SDR.

> "so i spend the first chunk of the meeting rebuilding context instead of pushing discovery."
> [r/b2b_sales: "i do not need more meetings i need better handoff notes"](https://www.reddit.com/r/b2b_sales/comments/1smuqgg/ae_rant_i_do_not_need_more_meetings_i_need_better/)

> "If the SDR is booking volume but the AE is still walking into bad-fit or under-qualified meetings, the handoff is technically happening but it is not really working."
> [r/SalesOperations: "What's worked best for improving handoffs between SDRs and AEs?"](https://www.reddit.com/r/SalesOperations/comments/1s9t3kv/whats_worked_best_for_improving_handoffs_between/)

## What it does

- Reads a CSV of booked meetings (CRM export or Chili Piper/Calendly log) with the SDR's free-text notes, the outreach line and the prospect's reply.
- Pulls out the handoff facts from messy notes: why now, confirmed pain, stakeholders and who signs, current tools, what the SDR promised the call would cover, and objections or competitors.
- Scores each meeting out of 100 against a weighted seven-item checklist and flags risks: single-threaded, junior contact with no buyer, no AE owner, meeting within 24 hours with gaps, duplicate account, existing open deal, notes that say "not interested".
- Routes each meeting to one of five outcomes: ready for AE, send back to SDR, not ready, merge review, or requalify.
- Writes a Markdown brief per ready meeting with a first-call opener that quotes what the buyer already said, plus a review queue with the exact questions each SDR must answer, plus a CRM-ready CSV of handoff properties.
- Runs on rules with no API key. With an Anthropic key, Claude rewrites the brief summary, opener and open questions using only the extracted facts.

## Where each step runs

1. **GitHub** is where the code lives. You copy it to your laptop with `git clone`.
2. **Terminal** (Mac Terminal or the terminal inside Cursor) is where you run the script. It reads `sample_meetings.csv` or your own export.
3. **Claude is optional.** With no key it uses built-in rules and templates. With a key in `.env` it writes smarter briefs. Either way it still runs in the terminal.
4. **Your CRM and Slack** are where the output goes, by you. Import `out/crm_update.csv` into HubSpot or Salesforce as deal or meeting properties, paste briefs into the AE's Slack or the meeting record, and send the review queue to the SDR manager. The agent never writes to your CRM itself.

## Quick start

```bash
git clone https://github.com/rubianaseem/sdr-ae-handoff-brief-agent.git
cd sdr-ae-handoff-brief-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python handoff_agent.py
```

On your own data, use `python handoff_agent.py --input my_meetings.csv --as-of now`.

## Example output

```
Loaded 7 booked meetings. Mode: rules only (no API key)
  M-1001  Northwind Logistics      score 100  ready_for_ae
  M-1002  Brightpath Health        score   0  not_ready  [single-threaded; junior contact, no buyer identified; meeting in 2h with gaps]
  M-1003  ACME Corp                score  85  send_back_to_sdr  [no AE owner assigned]
  M-1005  lumen analytics          score  50  merge_review  [same account as M-1004; account already has an open deal; single-threaded]
  M-1006  Quill & Co               score  70  reject_or_requalify  [notes say not interested; single-threaded]

Ready for AE: 3. In review queue: 4.
```

And the opener from one brief:

```
"Priya, when you spoke with Tom you said reps update deal stages by hand every
Friday, forecast call takes 3 hours. Has anything changed since then? The plan
for today is to show how stage updates get automated from Gong activity."
```

Notice that Quill & Co scores 70 but still goes to requalify, because the notes say "not interested". A score alone should never overrule what the buyer said.

## More

- [SETUP.md](SETUP.md): install, API key, connecting HubSpot or Salesforce exports, extending with Cursor, Claude Code, Codex CLI or Grok, and troubleshooting.
- [docs/DETAILS.md](docs/DETAILS.md): cost note, stack-swap table, how to customise the checklist, and how this runs today versus what production would add.
- [docs/HANDOFF_PATTERN.md](docs/HANDOFF_PATTERN.md): the transferable GTM Engineering pattern behind it (extract, score, route, brief) and why each rule exists.
