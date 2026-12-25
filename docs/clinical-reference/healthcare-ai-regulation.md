---
title: Healthcare AI Regulation (EU and US)
last_reviewed: 2026-12-25
reviewed_by: not applicable
sources:
  - Regulation (EU) 2026/1744 (AI Omnibus), Official Journal 24 July 2026
  - European Commission, "AI Omnibus enters into force" and AI Act questions and answers
  - FDA Clinical Decision Support Software, final guidance, 29 January 2026
  - FDA Predetermined Change Control Plan for AI-Enabled Device Software Functions, final guidance, 18 August 2025
  - FDA AI-Enabled Device Software Functions Lifecycle Management, draft guidance, January 2025
region: EU and US
---

# Healthcare AI Regulation (EU and US)

Orientation for teams that build or use AI in care. **This is not legal advice.** Dates and guidance change: open the linked source before you rely on one. Other countries, including the UK and Pakistan, are not covered.

## EU: AI Act timing
The "AI Omnibus" (Regulation (EU) 2026/1744) entered into force on **27 July 2026** and moved the high-risk dates.

| System | High-risk duties apply from |
|--------|------------------------------|
| Stand-alone high-risk uses | **2 December 2027** |
| AI in regulated products, including medical devices | **2 August 2028** (previously 2 August 2027) |

- Medical device law (MDR and IVDR) still applies now. A delay to the AI Act dates does not delay those duties.
- A separate proposal to change MDR and IVDR was still in negotiation when this page was checked.
- Sources: [Commission news](https://digital-strategy.ec.europa.eu/en/news/ai-omnibus-enters-force) and [AI Act questions](https://digital-strategy.ec.europa.eu/en/faqs/navigating-ai-act).

## US: is it a medical device?
Clinical decision support software falls outside the device definition only if it meets **all four** criteria in section 520(o)(1)(E) of the Federal Food, Drug, and Cosmetic Act. In short, it must:

1. Not acquire, process or analyse a medical image, a signal from an in vitro diagnostic device, or a pattern or signal from a signal acquisition system.
2. Display, analyse or print medical information about a patient, or other medical information.
3. Support or provide recommendations to a **health care professional**.
4. Let that professional **independently review the basis** of the recommendation, so that they do not rely mainly on it.

- Software that gives recommendations to **patients or caregivers** does not meet criterion 3.
- The 2026 guidance describes enforcement discretion for software that gives a **single** recommendation because only one is clinically appropriate, if it otherwise meets the criteria.
- The version dated **29 January 2026** replaces the one dated 6 January 2026. Source: [FDA guidance](https://www.fda.gov/media/109618/download).

## US: AI-enabled devices
| Topic | Status when checked |
|-------|---------------------|
| Predetermined change control plan: agree planned model changes with the FDA in advance | [Final, 18 August 2025](https://www.fda.gov/media/166704/download) (first issued December 2024) |
| Lifecycle management and submission content for AI-enabled devices | [Draft, January 2025](https://www.fda.gov/media/184856): not final, not for implementation |

## Before clinical use
- Write down the intended use, the user, the population and the country: these decide which rules apply.
- Show the source and date behind each recommendation, and let the clinician check them.
- Test for omissions, unsafe advice and wrong jurisdiction, not only for correct answers. See the project's [evaluation set](https://github.com/faheemkhaskheli9/medical-knowledge-base/tree/main/evals).
- Monitor after release, record model and prompt changes, and plan how to stop the system.
- Get advice from a regulatory professional. Content marked `pending clinical review` in this knowledge base has not been checked by a clinician.
