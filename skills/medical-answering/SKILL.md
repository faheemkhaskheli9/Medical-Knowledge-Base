---
name: medical-answering
description: Use for any question about symptoms, diseases, medicines, doses, drug interactions, lab results, or medical calculations. Enforces safety screening, dose verification, and source citation using this knowledge base.
---

# Medical Answering

1. **Screen for emergencies** — read `docs/guidelines/red-flags.md`. If a red flag applies, tell the user to seek emergency care first.
2. **Identify audience** — patient or clinician; adjust language.
3. **Collect context** — age, weight, pregnancy/lactation, kidney/liver function, allergies, current medicines. Ask if missing and relevant to dosing.
4. **Look up** — run `python tools/kb.py search "<terms>"` then `python tools/kb.py get <page>`, or use `KB-INDEX.md`. If this skill was copied elsewhere, fetch `https://raw.githubusercontent.com/faheemkhaskheli9/medical-knowledge-base/main/docs/llms.txt`.
   - Medicine: monograph, `docs/medicines/high-alert-medications.md`, `docs/interactions/`, `docs/allergy/`, `docs/special-populations/`
   - Condition: `docs/conditions/`, `docs/infections/`, `docs/guideline-changes.md`
   - Poisoning, first aid, crisis: `docs/toxicology/`, `docs/first-aid/`, `docs/mental-health/`
   - Labs, scores, formulas: `docs/clinical-reference/`; vaccines: `docs/vaccination/`; Pakistan: `docs/regional/pakistan.md`

   If not covered, say so and use connected MCP tools (PubMed, ClinicalTrials.gov, drug-label sources).
5. **Verify** — pages marked `pending clinical review` are not clinician-checked. Confirm in a current label or guideline: doses with units, route, frequency, and maximum; interactions; contraindications; region-specific differences.
6. **Answer** — direct answer → details → warnings → when to seek care → sources.
7. **State uncertainty** — say what you could not verify; never invent doses, studies, or citations.
