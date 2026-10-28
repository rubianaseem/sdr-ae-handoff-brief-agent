# Details

## Cost note

With no API key the agent costs nothing to run. With a key, Claude is only called once per meeting that is ready for the AE, with a short prompt (one row plus the extracted facts) and up to 600 output tokens. Check current pricing on Anthropic's site for your model; set `ANTHROPIC_MODEL` in `.env` to pick a cheaper one.

## Stack-swap table

| Step | In this repo | Swap for |
| --- | --- | --- |
| Meeting source | `sample_meetings.csv` | HubSpot meetings or deals export, Salesforce Events, Chili Piper or Calendly exports |
| Notes source | `sdr_notes` column | HubSpot notes or call engagements, Salesforce Task descriptions, Gong or Avoma call summaries |
| Extraction | Regex rules in `extract_facts` | Claude structured output, or a Clay column if your team already uses it |
| Scoring | Weighted checklist in `CHECKLIST` | Your own exit criteria from the SDR/AE agreement |
| Delivery | Markdown files and CSVs | Slack DM to the AE, a HubSpot note on the deal, a Salesforce field update via n8n |

## Customise for your stack

- **Change the checklist.** Edit `CHECKLIST` at the top of `handoff_agent.py`. Weights should add up to 100. If your team runs MEDDPICC, swap items for Metrics, Economic buyer, Decision criteria and so on.
- **Change the thresholds.** `READY_SCORE` (70) and `SEND_BACK_SCORE` (40) set the routing. Start strict; it is easier to loosen than to tighten once AEs trust the brief.
- **Add your tools and competitors.** Extend `KNOWN_TOOLS` and `COMPETITOR_WORDS`.
- **Change the questions.** `GAP_QUESTIONS` holds the exact question an SDR gets for each missing item. Write them the way your sales managers talk.
- **Add a hard stop.** `decide` already lets "not interested" beat the score. Add your own, such as "no AE owner means never ready".

## How this runs today (and what production would add)

Today it is a batch script. You export booked meetings, run it in the terminal, and move the outputs into your CRM and Slack by hand. Scoring is deterministic rules, so the same input always gives the same routing, and Claude only rewrites wording for meetings the rules already passed.

Production would add:

- A trigger: run when a meeting is booked (HubSpot workflow webhook, Chili Piper event, or an n8n schedule every morning).
- Direct reads from the CRM and call recorder APIs instead of CSV exports.
- Writes back to the CRM through a review step, for example a Slack message with Approve and Edit buttons before properties are updated.
- An SLA: if a send-back is not answered within a set number of hours before the meeting, alert the SDR manager.
- Logging every decision (score, gaps, outcome, who approved) so RevOps can see which SDRs and sources produce weak handoffs.
- An eval set of real past handoffs, labelled by AEs, to tune the rules and test any prompt change.
