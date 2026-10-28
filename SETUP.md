# Setup

## 1. Install

You need Python 3.9 or newer. Check with `python3 --version`.

```bash
git clone https://github.com/rubianaseem/sdr-ae-handoff-brief-agent.git
cd sdr-ae-handoff-brief-agent
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Run on the sample data

```bash
python handoff_agent.py
```

The sample uses a fixed "now" of 2026-10-29 08:00 so the 24-hour warning fires on the same row every time. It writes:

| File | What it is | Who uses it |
| --- | --- | --- |
| `out/briefs/<meeting_id>.md` | One-page brief with facts, opener, open questions, watch-outs | The AE, before the call |
| `out/review_queue.csv` | Meetings that are not ready, with questions for the SDR and an ops action | SDR manager or RevOps |
| `out/crm_update.csv` | Handoff status, score, gaps and extracted facts per meeting | Import into HubSpot or Salesforce |

Run the rule checks with `python tests/test_rules.py`.

## 3. Optional: add an Anthropic API key

```bash
cp .env.example .env
# then edit .env and set ANTHROPIC_API_KEY=sk-ant-...
python handoff_agent.py
```

The first line of output changes to `Mode: Claude + rules`. Rules still do the scoring and routing; Claude only rewrites the summary, opener and open questions for meetings that are ready. If a call fails, that meeting falls back to the template and the run carries on.

## 4. Use your own data

The script expects these columns (extra columns are ignored, missing ones are treated as blank):

`meeting_id, company, domain, contact_name, contact_title, sdr, ae_owner, meeting_at, source, trigger_signal, outreach_line, prospect_reply, sdr_notes, other_stakeholders, existing_open_deal`

`meeting_at` is `YYYY-MM-DD HH:MM`. `existing_open_deal` is `yes` or `no`.

**HubSpot.** Build a meetings or deals view filtered to "meeting booked in the next 7 days". Export it, and rename columns to match the list above. The SDR notes usually live in the most recent note or call engagement; the outreach line and reply live in the sequence email thread. If your SDRs fill a "Handoff notes" property, map that to `sdr_notes`. Set `existing_open_deal` from a report of open deals on the same company.

**Salesforce.** Export Events (or your scheduling tool's object) joined to the Lead or Contact, with the SDR's last Task description as `sdr_notes`. Lead conversion often drops early activity off the Opportunity, so export from the Lead side if you can.

**Chili Piper or Calendly.** Their booking export gives you the meeting time, owner and contact. Join it to the CRM export on email.

Then run:

```bash
python handoff_agent.py --input my_meetings.csv --out out_today --as-of now
```

Labelled notes extract best. Ask SDRs to start lines with `Pain:`, `Promised:` and `Next step:`; the agent still finds tools, timing, signers and objections in unlabelled text.

## 5. Extend it with an AI coding tool

Open the folder in Cursor, Claude Code, Codex CLI or Grok and ask for one change at a time. Prompts that work:

- "Add a `competitor` column to the CRM file listing any competitor names found in the notes."
- "Read meetings straight from the HubSpot meetings API using a private app token in `.env`, keeping the CSV path as a fallback."
- "Post each ready brief to the AE in Slack using an incoming webhook, and the review queue to `#sdr-handoffs`."
- "Add a `--sdr` filter so a manager can run it for one rep."

After each change, rerun `python tests/test_rules.py` and the sample run.

## 6. Troubleshooting

| Problem | Fix |
| --- | --- |
| `KeyError` or every row scores 0 | Column names do not match. Print the header of your CSV and rename. |
| Every meeting says "meeting time is in the past" | You used the sample `--as-of`. Pass `--as-of now` for real data. |
| Pain is "not captured" but the notes mention it | The notes have no `Pain:` label. Add the label or extend `extract_facts`. |
| Two meetings are flagged as the same account | They share a domain once `www.` and `https://` are stripped. That is deliberate; check the merge review. |
| `Mode: rules only` with a key set | `.env` is not in the folder you run from, or `python-dotenv` is not installed. |
| Claude output looks off | Check the run log for `[claude] fell back`. The template is used in that case. |
