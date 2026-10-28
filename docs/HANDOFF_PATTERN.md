# The pattern: extract, score, route, brief

This repo is about SDR-to-AE handoffs, but the shape is one you will reuse for most GTM agents that sit between two teams.

## 1. Extract facts from free text

People will never fill twenty required fields. They will write a few lines of notes. The agent's first job is to turn those lines into named facts (pain, why now, stakeholders, tools, promise, risks). Rules go first because they are cheap, predictable and easy to debug. A model is only worth adding once you can see where the rules miss.

Tip: a tiny convention (start lines with `Pain:` or `Promised:`) makes extraction far more reliable than any clever parsing. Agree it with the SDR team.

## 2. Score against an agreed checklist

The checklist is the SDR/AE agreement written as code. Each item has a weight, so a missing "why now" costs more than missing tool names. This turns an argument ("your handoffs are bad") into a number per meeting and a list of what is missing.

The seven items here follow what practitioners keep naming in community threads: trigger or why now, the reply and what it replied to, confirmed pain, stakeholders and who signs, current tools, the promised agenda, and known risks.

## 3. Let hard rules beat the score

Some facts should override any score. A buyer who said "not interested" is not ready however complete the notes are. A second meeting on an account that already has an open deal needs a merge decision first. Keep these as explicit checks in `decide`, not as negative weights, so the reason is visible.

## 4. Route to a person, with the exact ask

Every row ends somewhere specific: the AE gets a brief, the SDR gets questions, RevOps gets an action. "Fix your notes" gets ignored. "What did you tell them the AE call would cover?" gets answered.

## 5. Brief for the moment of use

The brief is written for the AE thirty seconds before the call. It leads with the buyer's own words and what was promised, because a misaligned first agenda is the fastest way to lose the trust the SDR built. Open questions tell the AE what discovery is still needed, so the call moves forward instead of starting over.

## Where else this pattern fits

- Marketing-to-sales MQL handoff (form data plus enrichment instead of SDR notes).
- AE-to-CSM handoff after close (contract terms, success criteria, stakeholders).
- Partner-sourced deal registration review.
