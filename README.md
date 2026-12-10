# Gemma 4 Developer Agent — Competition Archive & Findings

Post-competition archive, empirical findings, and reusable agent blueprint from Google's **[Gemma 4 Developer Agent Competition](https://www.kaggle.com/competitions/gemma-4-developer-agent)** on Kaggle (`30` in-competition submissions: `29` scored, `1` exception; plus `1` post-competition prospective Late Validation `#31`).

---

## Start Here (Key Documents)

- **[Interactive Slide Deck — Swiss Editorial (HTML)](docs/gemma4_agent_case_study.html)** | **[Handwritten Field-Notebook Edition (HTML)](docs/gemma4_agent_case_study_handwritten.html)** — Zero-dependency, 16-slide browser presentations (Light/Dark toggle, inline term tooltips, searchable Glossary drawer, interactive file/prompt explorers, `G` slide grid, and `E` inline editing).
- **[Dual-Split Knowledge Digest](docs/knowledge_digest.md)** — Distilled playbook of what scored high on **BOTH Public & Private LB** in a single submission, what consistently failed, and the Golden Reusable Blueprint.
- **[Visual Config & Prompt Anatomy](docs/config_anatomy_visual.md)** — Visual Mermaid diagrams and line-by-line dissection of every config file (`agent.yaml`, `sampling.yaml`, `eval_config.yaml`, and all 5 zones of `prompts/system.md`) mapped to competition results.
- **[30-Submission Post-Competition Findings](docs/post_competition_findings.md)** — Complete empirical audit, category leaderboard, forensic root causes (ADK skills alphabetical cutoff, off-policy LoRA repetition collapse, Public-vs-Private shakeup), and full 30-row chronological log.
- **[Complete Submission Dataset (CSV)](outputs/kaggle_submissions_complete.csv)** — Machine-readable log of all 30 Kaggle submissions (`sub_num`, `ref_id`, `date_ist`, `public_score`, `private_score`, `combined_mean`, `priv_minus_pub`, `category`, `description`).

---

## Headline Results

| Metric | Submission | Public LB | Private LB | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **#1 Dual-Split & #1 Private (Unselected)** | **`#13`** (`58112638`) | **`0.17`** | **`0.20`** | Byte-identical to `#11` with **ONLY `temperature: 0.2 -> 0.1`** (`+0.090` Private lift over `T=0.2` mean) |
| **#2 Dual-Split** | **`#22`** (`58458707`) | **`0.15`** | **`0.17`** | Single-agent `0.20` core + `top_k: 50` + `v3` prompt (`28c/8m/40t`) |
| **#1 Public (User Pick #1)** | `#11` (`58047501`) | **`0.20`** | `0.12` | `T=0.2`, `8192/4096`, `include_thoughts: true`, `28c/8m/40t/240s` |
| **Official Final Score (Auto Pick #2)** | `#25` (`58634355`) | `0.18` | **`0.13`** | `T=1.0/k=64` solver + `T=0.1` `patch_reviewer` `AgentTool` |
| **Final In-Competition Sub** | `#30` (`59218406`) | `0.17` | `0.12` | Hardened `0.20` + conditional Pass@2 `fresh_debugger` `AgentTool` |
| **Late Validation (`#13+`)** | **`#31`** *(Late)* | **`0.17`** | **`0.13`** | `#13` (`T=0.1`) + `60s` timeout + `python3` fallback + prompt scrub (`0.147` H-Mean; `T=0.1` pair avg `0.170` Pub / `0.165` Priv) |

**Core Takeaway:** Across 29 scored submissions (`Pearson r = +0.214` between Public and Private among tuned runs), **100% (`4/4`)** of runs reaching `>= 0.17` Private (`#13`, `#22`, `#09`, `#19`) used a **single root `swe_agent` (`gemma-4-31b-it-qat-w4a16-ct`), all 9 native tools, `0` skills, `0` sub-agents, `0` LoRA, `28` calls / `8` min / `40` turns, `include_thoughts: true`, `max_output_tokens >= 8192`, and `temperature: 0.1–0.2`**.

---

## Repository Layout

```text
gemma-4-developer-agent/
├── README.md                                        # This archive & findings index
├── docs/
│   ├── gemma4_agent_case_study.html                 # 16-slide interactive HTML presentation (Swiss Editorial + Glossary)
│   ├── gemma4_agent_case_study_handwritten.html     # 16-slide interactive HTML presentation (Handwritten Field Notebook)
│   ├── knowledge_digest.md                          # Dual-split digest & golden reusable blueprint
│   ├── config_anatomy_visual.md                     # Visual config, prompt & runtime architecture diagrams
│   └── post_competition_findings.md                 # Full 30-submission audit & forensic root causes
├── outputs/
│   └── kaggle_submissions_complete.csv              # All 30 Kaggle submissions (Public + Private)
├── submission/                                      # Unpacked #1 dual-split champion (#13: 0.17 Pub / 0.20 Priv)
│   ├── agent.yaml                                   # Single root swe_agent + all 9 native tools
│   ├── configs/sampling.yaml                        # temperature: 0.1, 8192/4096, include_thoughts: true
│   ├── eval_config.yaml                             # 28 calls / 8 min / 40 turns / 240s timeout
│   └── prompts/system.md                            # 6.75 KB lexical-first + graph-fallback prompt
├── archive/                                         # Exact byte-verified milestone submission zips
│   ├── sub13_0.17pub_0.20priv_best_dual.zip         # #13 (58112638) — #1 Overall & #1 Private
│   ├── sub11_0.20pub_0.12priv_best_pub.zip          # #11 (58047501) — #1 Public (User Pick #1)
│   ├── sub25_0.18pub_0.13priv_auto_pick.zip         # #25 (58634355) — Official Final 0.13 (Auto Pick #2)
│   ├── sub30_0.17pub_0.12priv_finalist_c.zip        # #30 (59218406) — Final In-Competition Submission
│   └── sub31_late_0.17pub_0.13priv_golden13plus.zip # #31 (Late)     — Prospective Golden #13+ Validation (0.17 Pub / 0.13 Priv)
├── data/
│   └── HARNESS_README.md                            # Official swegemma harness specification (tasks.jsonl excluded via .gitignore)
├── notebooks/
│   └── kaggle_4xl4_paired_eval.ipynb                # Reference Kaggle 4x L4 paired evaluation notebook
├── scripts/
│   ├── package_submission.py                        # Declarative submission validator & zip packager
│   └── analyze_failure_logs.py                      # Failure-bucket trace analyzer
└── requirements.txt                                 # Minimal local dependency (pyyaml)
```

---

## Reusable Utilities

Validate the archived `submission/` config against `swegemma` rules (requires `pyyaml`):
```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/package_submission.py
```

Analyze failure buckets from a `swegemma` evaluation results directory:
```bash
python3 scripts/analyze_failure_logs.py --results-dir <results_dir> --tasks data/tasks.jsonl
```
