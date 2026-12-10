# Gemma 4 SWE Agent — Dual-Split Knowledge Digest (Public + Private LB)

A distilled, evidence-backed engineering digest built from all **30 Kaggle submissions (`29` scored)** — ranked strictly by **dual-split performance** (high score on **BOTH** Public and Private LB in a **single** submission, measured by **Floor** `min(Public, Private)` = your weaker split, and **Harmonic Mean** `2×P×R / (P+R)` = balanced average that penalizes one-sided spikes; shorthand like `28c/8m/40t` means `28` tool calls / `8` min / `40` turns, `tb` = `thinking_budget`, `r` = Pearson correlation from `-1` to `+1`).

> **Source Data:** [kaggle_submissions_complete.csv](../outputs/kaggle_submissions_complete.csv) | **Full Report:** [post_competition_findings.md](post_competition_findings.md) | **#1 Dual-Split Config (`#13`):** [submission/](../submission/) ([archived zip](../archive/sub13_0.17pub_0.20priv_best_dual.zip))

---

## 1. Dual-Split Champions (High on BOTH Public & Private in One Submission)

Out of 29 scored submissions, **only two** scored `>= 0.15` on **both** Public and Private simultaneously, and **only four** achieved `Private >= 0.17` while keeping `Public >= 0.13`:

| Rank | Sub | Public | Private | Floor `min(P,R)` | Harmonic Mean | Arithmetic Mean | Why It Held Up on Both Splits |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1 🏆** | **`#13`** (`58112638`) | **`0.17`** | **`0.20`** | **`0.17`** | **`0.184`** | **`0.185`** | **Byte-identical to `#11` (`submission_0_20.zip`) with ONLY a 1-character change: `temperature: 0.2 -> 0.1`** (`8192/4096`, `include_thoughts: true`, `28c/8m/40t/240s`, `0` skills, `0` LoRA) |
| **2 🥈** | **`#22`** (`58458707`) | **`0.15`** | **`0.17`** | **`0.15`** | **`0.159`** | **`0.160`** | Single-agent `0.20` core + `top_k: 50` + `v3` prompt (`exact-name matching`, `repro-first`, `get_status <120s` guard, `allow_multiple`, `28c/8m/40t`) |
| **3** | **`#25`** (`58634355`) | `0.18` | `0.13` | `0.13` | `0.151` | `0.155` | `T=1.0/k=64` solver + `T=0.1` `patch_reviewer` `AgentTool` (`8192/4096`, `28c/8m/40t`) |
| **4 (tie)** | **`#09`** (`57984552`) | `0.13` | **`0.17`** | `0.13` | `0.147` | `0.150` | Isolated **`eval_config.yaml` upgrade** from `#08` (`24c/5m/35t -> 28c/8m/40t` + **`timeout_seconds: 60`**, keeping `tb=2048/max_out=8192`): jumped `+0.05` Priv by blocking hung commands |
| **4 (tie)** | **`#19`** (`58334746`) | `0.13` | **`0.17`** | `0.13` | `0.147` | `0.150` | **`max_output_tokens: 12288`** (`tb=4096`, stopped mid-JSON edit truncation) + `python3` fallback + 1-line routine thoughts (`28c/8m/40t`) |
| **4 (tie)** | **`#18`** (`58293322`) | `0.17` | `0.13` | `0.13` | `0.147` | `0.150` | 1-line `Target\|Finding\|Next`, `8192/4096`, 2-miss grep pivot to `tests/`/`HEAD~1`, function-level slicing (`28c/8m/40t`) |
| **4 (tie)** | **`#26`** (`58717417`) | `0.17` | `0.13` | `0.13` | `0.147` | `0.150` | `slot1_v4`: `5120/3072`, `T=0.4/k=64`, `35c/6m/44t/120s`, 1-fail parser valve, `6.69 KB` prompt |
| **4 (tie)** | **`#31`** *(Late)* | `0.17` | `0.13` | `0.13` | `0.147` | `0.150` | **Prospective `#13+` validation:** `#13` (`T=0.1`) + `#09` `60s` timeout + `#19` `python3` fallback + `/tmp/repro.py` & `docs_src`/`OpenAPI` scrub (`6,726 B`) |

**Compare with Public-only spikes that shook down on Private:**
- `#11` (`58047501`): `0.20` Pub / `0.12` Priv -> Floor `0.12`, Harmonic Mean `0.150` (byte-identical to `#13` except `temperature: 0.2`).
- `#17` (`58258482`, byte-identical `#11`): `0.17` Pub / `0.10` Priv -> Floor `0.10`, Harmonic Mean `0.126`.
- `#30` (`59218406`, Finalist C): `0.17` Pub / `0.12` Priv -> Floor `0.12`, Harmonic Mean `0.141`.

---

## 2. The 7 Things That Actually Worked (Dual-Split Proven)

### 1. Interleaved Thinking Retention (`include_thoughts: true`) — Largest Single Lever (`+0.085` Mean)
- **Proof (`#13` vs `#24`, both `T=0.1, tb=4096, 40t`):** `include_thoughts: true` scored **`0.17` Pub / `0.20` Priv (`hmean 0.184`)** vs `include_thoughts: false` at **`0.10` Pub / `0.10` Priv (`hmean 0.100`)**.
- **Why:** Retaining `Part(thought=True)` across active tool turns keeps target file/line state and debugging hypotheses intact without re-reading files.

### 2. Low Temperature (`temperature: 0.1`) on the Unadapted Base Model — Pure 1-Character Proof (`+0.090` Private Gain)
- **Exact Byte-Level Diff Verified (`submission_(4).zip` vs `submission_0_20.zip`):** `agent.yaml` (`474 B`), `eval_config.yaml` (`94 B`), `prompts/system.md` (`6,753 B`), and every other line of `configs/sampling.yaml` were **100% byte-for-byte identical** — the **ONLY** difference in the entire archive was:
  ```diff
  -temperature: 0.2
  +temperature: 0.1
  ```
- **Result (`#13` & `#31` Late vs `#11` & `#17`):**
  - Two byte-identical `T=0.2` runs (`#11` `0.20/0.12`, `#17` `0.17/0.10`) averaged **`0.185` Pub / `0.110` Priv (`0.148` mean, floor `0.10–0.12`)**.
  - Pure 1-char flip `T=0.2 -> 0.1` (`#13`) jumped to **`0.17` Pub / `0.20` Priv (`0.185` mean, floor `0.17`)** (`+0.090` Private over `T=0.2` avg).
  - Our prospective Late Validation `#31` (`#13` `T=0.1` + `60s` timeout + `python3` fallback + prompt scrub) scored **`0.17` Pub / `0.13` Priv (`0.150` mean, floor `0.13`)** — bringing the `T=0.1` pair average to **`0.170` Pub / `0.165` Priv (`0.168` mean)** (`+0.055` Private over `T=0.2`!).
- **Honest Calibration:** `T=0.1` genuinely held Public rock-steady (`0.17` twice) and lifted mean Private (`+0.055`), **and** `#31` proved `#13`'s `0.20` sat at the upper variance tail of an unadapted-base **`~0.16–0.17` expected ceiling** — stacking single-run tweaks (`#13 + #09 + #19`) did **not** stack additively.
- **Why:** Verbatim `old_string` copying in `edit_file` and exact symbol/indent fidelity improve at `T=0.1` on the unadapted `31B-QAT` model (unlike off-policy LoRA, which collapsed into repetition loops at low `T`).

### 3. Avoid Repo-Specific Hotspot Maps (Keep Navigation Generic)
- **Proof (`#12` vs `#11`/`#13`):** Adding an explicit `fastapi/rich/requests/httpx` package hotspot map (`#12`) dropped Private to **`0.10`** (`0.15` Pub, `hmean 0.120`), whereas reverting that hotspot map back to the generic 5-step lexical-first workflow (`#13`, zero repo names; note `#11`/`#13` still had two incidental parenthetical mentions of `docs_src/` and `OpenAPI helpers` that should be stripped in clean future builds) hit **`0.20` Private** (`0.17` Pub, `hmean 0.184`).
- **Rule:** Never build explicit lookup maps for public competition repos in system prompts — teach universal navigation (`grep -rn`, `tests/`, `git log -n 5 --stat HEAD~1`, graph fallback).

### 4. Minimal Single-Agent Architecture + All 9 Built-In Tools (Zero Extra Tool Overhead)
- **Proof:** **100% (`4/4`)** of our `>= 0.17` Private runs (`#09`, `#13`, `#19`, `#22`) were **single root `swe_agent` + all 9 built-in tools + 0 skills + 0 sub-agents + 0 LoRA** (category mean: `0.159` Pub / `0.149` Priv / `0.154` combined — #1 of all categories).
- **Why:** Keeps Turn-1 prompt tokens lean (`4,356–4,454` tokens vs `5,003–5,120` with `swe-toolkit`, delaying ADK's `14,336`-token compaction tax of `24–45s`), avoids schema distraction, and preserves full graph fallback when grep misses.

### 5. Exact Operational Budget Envelope: `28` Calls / `8` Min / `40` Turns
- **Proof:** **4/4 (`100%`)** of `>= 0.17` Private submissions used `28c / 8m / 40t`.
  - Controlled upgrade `#08 -> #09` (`24c/5m/35t -> 28c/8m/40t` + `timeout_seconds: 60`, identical prompt/model/`tb=2048`): Private jumped **`+0.05`** (`0.12 -> 0.17`), preventing hung commands/tests from burning `240–300s` on unfamiliar repos.
  - Pushing `max_turns` to `54–60` (`#20`, `#21`, `#23`) dropped both splits (`0.123` Pub / `0.103` Priv).
  - Squeezing `max_time_minutes` to `5m` (`#29`) starved edits inside 2-vCPU Docker (`0.12` Pub / `0.10` Priv).

### 6. Generous Output Headroom (`max_output_tokens: 8192–12288`, `thinking_budget: 4096`)
- **Proof:**
  - **100% (`2/2`)** of runs scoring `>= 0.15` on **BOTH** splits (`#13`: `0.17/0.20`, `#22`: `0.15/0.17`) used **`max_output_tokens = 8192` + `thinking_budget = 4096`**.
  - Raising `max_output_tokens` to `12288` (`tb = 4096`, `#19`) also hit **`0.17` Private** (`0.13` Public) by eliminating mid-JSON `edit_file` payload truncation on multi-hunk edits.
  - While `tb = 2048` with `max_output_tokens = 8192` + `timeout_seconds = 60` (`#09`) reached `0.17` Private (`0.13` Public), cutting `thinking_budget < 2048` (`#27`: `3840/1792` -> `0.13/0.12`, with `8/8` mid-sentence thought cutoffs on 4× L4 traces) or disabling thinking (`#24`: `0.10/0.10`) degraded both splits.

### 7. Lightweight Prompt Guardrails That Prevent Wasted Turns
Across the top dual-split runs (`#13`, `#22`, `#18`, `#19`) and local 4× L4 traces, the highest-ROI prompt instructions (all staying inside `~6.5–6.8 KB`) were:
- **Lexical-first localization (`grep -rn`) -> `tests/` + `git log HEAD~1` -> graph fallback (`k=4–5`)** (fast C `grep` works on any repo size/layout in `0.05s`).
- **Immediate `python3` inline edit fallback** when `edit_file` fails schema/matching (stops retry loops burning `max_turns`).
- **Never mention `/tmp/repro.py` & ban scratch files in `/workspace`** (`#11`/`#13` still mentioned `/tmp/repro.py` on lines 63 & 74, causing `10` `FileWriteError` path-traversal crashes on `fresh_12`; replacing it with inline `python3 -c` / heredoc cut `wf_err` `10 -> 0`, and the hardened prompt reduced avg time `33–44s/task`).
- **Multi-file / mirrored sync-async completeness check** + **observed-path `pytest`** + **1-shot `submit_patch()`**.

---

## 3. What Consistently Failed on Both Splits (Never Repeat)

| Anti-Pattern | Dual-Split Score (Pub / Priv) | Root Cause |
| :--- | :---: | :--- |
| **`include_thoughts: false`** (`#24`) | `0.10 / 0.10` | Model loses working memory across tool calls (`-46%` collapse). |
| **Off-Policy SFT LoRA (`Nemotron`, `bf16 -> W4A16`)** (`#29`) | `0.12 / 0.10` | Caused `10` infinite repetition loops (`25.8m` wasted on `fresh_12`); monotonic degradation (`1.0x: 1/12` < `0.5x: 2/12` < `0.0x: 3/12` raw / `5/12` Docker). |
| **ADK Skills (`swe-toolkit`: `locate.py`/`audit.py`)** (`#27`, `#28`) | `0.13 / 0.12–0.13` | `locate.py` hit its `2.4s/2.7s` alphabetical `os.walk`/`ast.parse` cutoff on larger repos in 2-vCPU Docker + added `+600` Turn-1 tokens. |
| **`max_turns > 40` (`54–60`)** (`#20`, `#21`, `#23`) | `0.12–0.13 / 0.05–0.13` | Prolonged looping/compaction and risked Phase 1 time budget. |
| **Repo-Specific Hotspot Map** (`#12`) | `0.15 / 0.10` | Anchored navigation to Public repos; collapsed on unseen Private repos. |
| **Multi-Agent (`#03`) & Heavy `AgentTool` (`#25`, `#30`)** | `0.10/0.08` & `0.17–0.18/0.12–0.13` | Double-reading or rubber-stamping overhead; `-0.05` Public-to-Private drop. |

---

## 4. Golden Reusable Blueprint (Synthesizing `#13` + `#09`/`#19`/`#22`)

If starting a fresh Gemma 4 `31B-QAT` SWE agent baseline today, start here — **before** testing any complex feature:

```yaml
# agent.yaml: Single root swe_agent, all 9 native tools, 0 skills, 0 sub-agents, 0 off-policy LoRA
model: gemma-4-31b-it-qat-w4a16-ct

# configs/sampling.yaml (proven #1 dual-split: #13 = 0.17 Pub / 0.20 Priv)
temperature: 0.1
top_p: 0.95
top_k: 40
seed: 42
max_output_tokens: 8192      # (or 12288 for long multi-hunk edits: #19 = 0.17 Priv)
thinking_config:
  thinking_budget: 4096
  include_thoughts: true     # Mandatory (+0.085 mean); omit thinking_level on vLLM /v1

# eval_config.yaml (100% of >=0.17 Private runs used 28c / 8m / 40t)
evaluation:
  timeout_seconds: 240       # #13 (0.20 Priv) used 240s; #09 (0.17) used 60s, while #31 Late (60s + edits) got 0.13 Priv — A/B 60s vs 240s isolated
  max_tool_calls: 28         # Fires budget_warning at Call 18
  max_time_minutes: 8        # Survives 2-vCPU Docker test suites
  max_turns: 40              # Hard ceiling (<= max_tool_calls + 12)
```

> **Prospective Validation Reality Check (`#31` Late = `0.17` Pub / `0.13` Priv):** Bundling `#13` (`T=0.1`) + `#09` (`60s` timeout) + `#19` (`python3` edit fallback) + prompt scrub held `0.17` Public and tied Rank 4 dual-split (`0.147` H-Mean), confirming two hard lessons: (1) stacking single-run winners doesn't add linearly (regression to the mean, plus `60s` may clip occasional slow 2-vCPU Private test suites), and (2) unadapted `gemma-4-31b-it-qat-w4a16-ct` saturates around **`~0.16–0.17`** expected score — breaking reliably into `0.22+` requires **on-policy RLVR / rejection-sampled fine-tuning** or execution-verified multi-candidate search (`Pass@K`).

### 3 Rules for Evaluating Improvements on Top of This Blueprint
1. **Always Run Paired Head-to-Head Against This Exact Anchor:** Never accept a change that beats an intermediate/weak baseline; only ship changes that beat the live anchor on a multi-repo blind split (`>= 4` distinct repos) with **zero post-eval edits**.
2. **Expect Noisy Single-Split LB (`r = +0.214`):** Don't discard a clean, repo-agnostic improvement over a `-0.02` to `-0.03` Public dip — byte-identical runs already swing `±0.03` Public / `±0.02` Private.
3. **Portfolio-Hedge Final Picks:** Always pair **1 peak-Public pick** with **1 maximally clean, low-temperature (`T=0.1`), 100% repo-agnostic single-agent pick**.
