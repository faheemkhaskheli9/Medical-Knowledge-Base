# Medical Knowledge Base

A curated, source-cited medical reference designed to be loaded as context by AI assistants, so their answers about health, diseases, and medicines are accurate, safe, and verifiable.

> **Disclaimer:** This repository is for informational and educational use. It is not a substitute for professional medical advice, diagnosis, or treatment. Doses and recommendations vary by country, formulary, and patient; always verify against current official labeling and local guidelines.

## Medical reference and healthcare AI resources

Explore source-cited educational material on pharmacology, medication monographs, drug interactions, medical conditions, clinical guidelines, laboratory reference ranges, clinical terminology and medical knowledge retrieval for healthcare AI agents. The material is pending clinical review and should be verified against current authoritative clinical sources.

Related: [Life Sciences Knowledge Base](https://github.com/faheemkhaskheli9/Life-Sciences-Knowledge-Base) for genetics and biology, and [AI Knowledge Base](https://github.com/faheemkhaskheli9/AI-Knowledge-Base) for model evaluation, retrieval-augmented generation and AI engineering.

## ChatGPT integration

For consistent use in ChatGPT, see **[CHATGPT.md](CHATGPT.md)** for setup and Project instructions, and **[KB-INDEX.md](KB-INDEX.md)** for a topic-to-file retrieval map. These files improve discoverability but do not cause automatic background synchronization or guarantee retrieval when ChatGPT lacks repository access.

## Use it with an AI agent

| Agent can… | Use |
|---|---|
| Run an MCP server | `python tools/kb.py mcp` — [setup](docs/integrations/agent-access.md) |
| Run shell commands | `python tools/kb.py search "metformin eGFR"`, then `python tools/kb.py get metformin` |
| Only fetch URLs | [`docs/llms.txt`](docs/llms.txt) or [`docs/kb-index.json`](docs/kb-index.json) |
| Load skills | [`skills/medical-answering/`](skills/medical-answering/SKILL.md) |

No packages or API keys are needed. Agents should read [`AGENTS.md`](AGENTS.md) first: it sets the safety, verification and citation rules.

## Status

- 124 drug monographs and 67 condition pages, plus reference pages.
- Clinical pages are marked `pending clinical review`: **no licensed clinician has checked them yet**. Verify doses and thresholds in a current label or guideline.
- Recent changes: [guideline change log](docs/guideline-changes.md).

## Structure

| Path | Contents |
|------|----------|
| [`AGENTS.md`](AGENTS.md) | Core rules: answer protocol, safety, citation, uncertainty |
| [`guidelines/`](docs/guidelines/) | Answering protocol, emergency red flags, communication rules |
| [`medicines/`](docs/medicines/) | Drug monograph template, monographs, high-alert medications |
| [`interactions/`](docs/interactions/), [`allergy/`](docs/allergy/), [`pharmacogenomics/`](docs/pharmacogenomics/), [`toxicology/`](docs/toxicology/) | Interactions, drug allergy, gene–drug pairs, poisoning and antidotes |
| [`special-populations/`](docs/special-populations/) | Pregnancy/lactation, pediatrics, older adults, renal and hepatic impairment |
| [`clinical-reference/`](docs/clinical-reference/) | Lab reference ranges, clinical formulas, unit conversions, unsafe abbreviations |
| [`integrations/`](docs/integrations/) | Medical MCP servers, plugins, skills, and public APIs |
| [`mkdocs.yml`](mkdocs.yml), [`overrides/`](overrides/) | Website configuration and theme |
| [`skills/`](skills/) | Reusable agent skill for medical question answering |
| [`docs/conditions/`](docs/conditions/) | Condition pages (diagnosis, red flags, management) |
| [`tools/kb.py`](tools/kb.py) | Search, read and check the pages; MCP server for AI agents |
| [`docs/kb-index.json`](docs/kb-index.json), [`docs/llms.txt`](docs/llms.txt) | Generated machine-readable indexes |
| [`claims/`](claims/) | Single claims with source and review state; exports only clinician-reviewed ones (none yet) |
| [`evals/`](evals/) | Q&A test set, and an offline scorer, to measure answer accuracy |
| [`sources.md`](docs/sources.md) | Trusted sources and evidence hierarchy |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Content standards, review rules, file template |

## Roadmap — what else to include

- [x] **Diseases/conditions** — one file per condition: definition, diagnostic criteria, first-line treatment, red flags, guideline source. 67 done — see `docs/conditions/`.
- [ ] **More conditions** — e.g. treatment of other cancers (breast, bowel, lung and prostate overviews done).
- [ ] **Clinician review** — sign-off for every page marked `pending clinical review`.
- [ ] **More monographs** — continue with the top 200 prescribed drugs (gaps include other antiretrovirals and biologics, JAK inhibitors, dopamine agonists, cancer medicines).
- [x] **Antimicrobial stewardship** — empiric therapy by infection site, local resistance caveats.
- [x] **Vaccination schedules** — WHO/CDC/national schedules, catch-up rules, contraindications.
- [x] **Toxicology & antidotes** — overdose management, antidote table, poison center contacts.
- [x] **Allergy & cross-reactivity** — penicillin/cephalosporin, sulfonamide, contrast media.
- [x] **Pharmacogenomics** — CPIC gene–drug pairs (CYP2C19–clopidogrel, HLA-B*57:01–abacavir, TPMT/NUDT15–thiopurines).
- [x] **Brand ↔ generic mapping by country** — avoids confusing look-alike / sound-alike names.
- [x] **Look-alike/sound-alike (LASA) drug list** — ISMP list.
- [x] **Clinical scores** — CHA₂DS₂-VASc, HAS-BLED, Wells, CURB-65, qSOFA, GCS, NEWS2.
- [x] **ICD-10 / SNOMED / LOINC / ATC quick maps** — coding references.
- [x] **First aid & emergency** — CPR/BLS steps, choking, burns, bleeding.
- [x] **Mental health** — crisis lines by country, safe-messaging guidelines.
- [x] **Nutrition & supplements** — herb–drug interactions (St John's wort, grapefruit).
- [x] **Regional context** — local guidelines/formularies (e.g. DRAP for Pakistan, NICE/BNF for UK, FDA for US).
- [x] **Evaluation set** — Q&A test cases with expected answers to check assistant accuracy over time.
- [x] **Changelog of guideline updates** — track when a recommendation changes.

## Web view

The `docs/` folder is published as a searchable website with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/).

```bash
pip install -r requirements-docs.txt
mkdocs serve        # preview at http://127.0.0.1:8000
mkdocs build        # static site in site/
```

Publishing: enable **Settings → Pages → Source: GitHub Actions**; [`.github/workflows/docs.yml`](.github/workflows/docs.yml) deploys on every push to `main`.

Browse the [public knowledge base directory](https://github.com/faheemkhaskheli9/KnowledgeBase) for other disciplines.
