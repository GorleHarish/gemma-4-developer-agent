# Google — The Gemma 4 Developer Agent Competition: 30-Submission Post-Competition Findings

A complete empirical audit of all **30 Kaggle submissions** (`29` scored, `1` exception) and accompanying **Kaggle 4× L4 local diagnostic runs** on `gemma-4-31b-it-qat-w4a16-ct` inside the `swegemma` / `adk-submission` harness (`Oct 22 – Dec 01, 2026`).

> **Machine-Readable Dataset:** Full 30-row submission log with exact IDs, timestamps, untruncated descriptions, Public scores, Private scores, and deltas is saved at [kaggle_submissions_complete.csv](../outputs/kaggle_submissions_complete.csv). Milestone submission zips (`#13`, `#11`, `#25`, `#30`) are preserved in [archive/](../archive/) and `#13` (`0.17` Pub / `0.20` Priv) is unpacked in [submission/](../submission/).

---

## 1. Executive Summary

| Metric | Value | Notes |
| :--- | :---: | :--- |
| **Total Submissions** | `30` in-competition (`29` scored, `1` exception) + `1` Late (`#31`) | Oct 22 – Dec 01, 2026 (+ Dec 10 Late Validation) |
| **Best Public LB** | **`0.20`** (`#11`, `58047501`) | Shook down to `0.12` Private (`0.160` combined mean) |
| **Best Private LB (Unselected)** | **`0.20`** (`#13`, `58112638`) | **`0.17` Public / `0.20` Private (`0.185` combined mean — #1 overall!)** |
| **Official Final Private LB** | **`0.13`** (`#25`, `58634355`) | User selected `#11` (`0.12` Priv); Kaggle auto-selected `#25` (`0.18` Pub / `0.13` Priv) |
| **Tuned Runs Mean (`#08–#30`, `n=23`)** | Pub `0.1474` / Priv `0.1278` | Mean shift `Priv − Pub = -0.0196`; **Pearson `r = +0.214`** |
| **Byte-Identical Reproducibility (`#11` vs `#17`)** | Pub `0.20` vs `0.17`; Priv `0.12` vs `0.10` | Exact same zip (`submission_0_20.zip`): `±0.03` Public, `±0.02` Private variance |

### Headline Takeaway
Across 29 scored submissions, **simplicity, low-temperature determinism (`T=0.1`), interleaved thinking retention (`include_thoughts: true`), generic navigation without repo hotspot maps, and a tight `28 calls / 8 min / 40 turns` budget beat every complex add-on** — including multi-agent workflows, `AgentTool` reviewers/debuggers, custom ADK Python skills (`swe-toolkit`), and off-policy SFT LoRA.

Every single one of our **4 submissions that reached `>= 0.17` on Private LB** (`#13 = 0.20`, `#22 = 0.17`, `#09 = 0.17`, `#19 = 0.17`) shared the exact same minimalist core:
- **Single root `swe_agent`** (`gemma-4-31b-it-qat-w4a16-ct`), **all 9 built-in tools**
- **ZERO ADK skills**, **ZERO sub-agents**, **ZERO LoRA adapters**, **ZERO repo-specific hotspot maps** (note: `#11`/`#13`'s `6,753 B` prompt had zero repo names, though two incidental parenthetical mentions of `docs_src/` and `OpenAPI helpers` remained and should be stripped in clean future builds)
- **`max_tool_calls: 28`, `max_time_minutes: 8`, `max_turns: 40`**
- **`include_thoughts: true`**, **`max_output_tokens >= 8192`**, **`temperature: 0.1–0.2`**

---

## 2. Category Leaderboard (All 29 Scored Submissions)

Ranked by **Combined Mean (`(Public + Private) / 2`)**:

| Category | Count (`n`) | Mean Public | Mean Private | Combined Mean | Best Private | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Clean `28c/8m/40t` Core (Single-Agent, 0 Skills, 0 LoRA)** | `8` | `0.159` | **`0.149`** | **`0.154`** | **`0.20`** | **Clear #1** — contains 4/4 runs with `Priv >= 0.17` |
| **AgentTool (`patch_reviewer` / `fresh_debugger`)** | `2` | **`0.175`** | `0.125` | `0.150` | `0.13` | Public-strong, `-0.05` Private shake-down |
| **Budget / Tool Ablations (`31c/43t`, `35c/44t`, 7 tools)** | `3` | `0.157` | `0.130` | `0.143` | `0.13` | Slightly below clean `28c/8m/40t` core |
| **Single-Agent 31B (`thinking_budget: 2048`)** | `2` | `0.150` | `0.125` | `0.138` | `0.13` | Lower ceiling than `tb=4096` |
| **Early Single-Agent 31B (`#07`)** | `1` | `0.120` | `0.150` | `0.135` | `0.15` | Early strong Private signal |
| **ADK Skills (`swe-toolkit`: `locate.py` + `audit.py`)** | `2` | `0.130` | `0.125` | `0.128` | `0.13` | Systematic `-0.026` mean drop on both splits |
| **Repo-Overfit Prompt (`fastapi/rich/requests/httpx` map)** | `1` | `0.150` | `0.100` | `0.125` | `0.10` | Severe `-0.05` Private generalization penalty |
| **`max_turns > 40` (`54–60` turns)** | `3` | `0.123` | `0.103` | `0.113` | `0.13` | Regressed 3/3 times on both splits |
| **Off-Policy SFT LoRA (`Nemotron-SFT-SWE-v3`, `bf16 -> W4A16`)** | `1` | `0.120` | `0.100` | `0.110` | `0.10` | Greedy repetition loops & base-reasoning drift |
| **`include_thoughts: false` (`#24`)** | `1` | `0.100` | `0.100` | `0.100` | `0.10` | Catastrophic `-0.085` drop vs `#13` (`0.185`) |
| **Multi-Agent (`explorer`/`coder`/`verifier`, `#03`)** | `1` | `0.100` | `0.080` | `0.090` | `0.08` | Budget exhaustion & double-reading |
| **Low Thinking / Early Baselines (`#01,#02,#05,#06`)** | `4` | `0.070` | `0.058` | `0.064` | `0.12` | Pre-tuning scaffolding |

---

## 3. What Actually Worked (Verified Across Public & Private LB)

### 3.1. Interleaved Reasoning Retention (`include_thoughts: true`) Was the #1 Single Lever (`+0.085` Combined Mean)
Comparing our cleanest 1-variable pair (both `T=0.1`, `tb=4096`, `max_turns=40`, single root agent):
- **`#13` (`include_thoughts: true`):** `0.17` Public / **`0.20` Private** (`0.185` mean)
- **`#24` (`include_thoughts: false`):** `0.10` Public / **`0.10` Private** (`0.100` mean)

Stripping `Part(thought=True)` from multi-turn tool history caused Gemma 4 to lose track of line numbers, hypotheses, and prior test failures across turns, collapsing both Public (`-0.07`) and Private (`-0.10`) scores by nearly half.

### 3.2. Lowering Temperature from `0.2` to `0.1` Was a Pure 1-Character Controlled Win (`0.20` Private / `0.17` Public)
- Direct zip diff between `#13` (`submission_(4).zip`) and `#11`/`#17` (`submission_0_20.zip`) proved `agent.yaml` (`474 B`), `eval_config.yaml` (`94 B`), `prompts/system.md` (`6,753 B`), and all other sampling keys were **100% byte-for-byte identical** — the **sole difference** was `temperature: 0.2 -> 0.1`:
  - `#11` (`T=0.2`, Nov 06): `0.20` Public / `0.12` Private (`0.160` mean)
  - `#17` (`T=0.2`, Nov 12, byte-identical `#11`): `0.17` Public / `0.10` Private (`0.135` mean)
  - Average of both `T=0.2` runs: **`0.185` Public / `0.110` Private (`0.148` mean)**
  - **`#13` (`58112638`, Nov 08 — ONLY `temperature: 0.2 -> 0.1`):** **`0.17` Public / `0.20` Private (`0.185` mean)** — **`+0.090` Private LB gain** over the `T=0.2` mean!
- At `T=0.1` on the **unadapted** base model (with `include_thoughts: true`, `tb=4096`), verbatim `old_string` copying in `edit_file` became significantly cleaner without triggering the repetition collapse we later observed on off-policy LoRA.

### 3.3. Hard Budget Sweet Spot: `max_tool_calls: 28`, `max_time_minutes: 8`, `max_turns: 40`
- **4 out of 4 (`100%`)** of our `>= 0.17` Private LB runs used `28` tool calls, `8` minutes, and `40` turns (`#09`, `#13`, `#19`, `#22`).
- Raising `max_turns` past `40` regressed **3 out of 3 times** on both splits:
  - `#23` (isolated `max_turns: 60` on exact `0.20` base): `0.13` Pub / `0.13` Priv (`0.130`)
  - `#21` (`max_turns: 54`): `0.12` Pub / `0.13` Priv (`0.125`)
  - `#20` (`max_turns: 60` + prompt change): `0.12` Pub / `0.05` Priv (`0.085`)
- Conversely, cutting `max_time_minutes` too aggressively (`5m` in `#29`) starved multi-file edits inside the throttled **2-vCPU / 4-GiB Docker** containers (`0.12` Pub / `0.10` Priv).

### 3.4. Single Root Agent With All 9 Built-In Tools Beat Multi-Agent & Tool Pruning
- Early `multi agent` (`#03`): `0.10` Pub / `0.08` Priv (`0.090` mean) — sub-agent handoffs double-read files and exhausted shared tool/time budgets.
- Removing `search_similar_code` & `get_code_subgraph` (`#16`): `0.15` Pub / `0.13` Priv (`0.140`) — hurt whenever lexical grep missed terse prompts.

### 3.5. Three Surprising Private-LB Winners We Misread During the Competition
Because we judged submissions solely by single-run Public LB (`r = +0.214` with Private!), we abandoned **four** strong Private-generalizing ideas after seeing `0.13–0.17` on Public:

| Sub | Public | **Private** | `Priv − Pub` | Key Mechanism That Generalized to Unseen Private Repos |
| :---: | :---: | :---: | :---: | :--- |
| **`#13`** | `0.17` | **`0.20`** | **`+0.03`** | **Exact `#11` (`submission_0_20.zip`) with ONLY `temperature: 0.2 -> 0.1`** (`8192/4096`, `28c/8m/40t/240s`; byte-verified via `submission_(4).zip`) |
| **`#22`** | `0.15` | **`0.17`** | **`+0.02`** | `v3` prompt (`exact-name matching`, `repro-first`, `get_status <120s` guard, `allow_multiple`) + `top_k=50` (`8192/4096`, `28c/8m/40t`) |
| **`#19`** | `0.13` | **`0.17`** | **`+0.04`** | **`max_output_tokens: 12288`** (`tb=4096`, stopping mid-JSON `edit_file` truncation) + immediate `python3` fallback + 1-line routine thoughts (`28c/8m/40t`) |
| **`#09`** | `0.13` | **`0.17`** | **`+0.04`** | **Isolated `eval_config.yaml` upgrade from `#08`** (`24c/5m/35t -> 28c/8m/40t` + **`timeout_seconds: 60`**, keeping `tb=2048/max_out=8192`): `+0.05` Priv by blocking hung commands |

*(Notice: `#19` and `#09` both dropped to `0.13` Public yet jumped `+0.04` to `0.17` Private — proving that **guarding against hung commands (`60s`)** and **eliminating mid-JSON edit truncation (`12288`)** paid off disproportionately on unseen Private repositories!)*

### 3.6. Prospective Late Validation (`#31` Golden `#13+` -> `0.17` Public / `0.13` Private) — Regression to the Mean & Base Ceiling
After the competition closed, we tested our synthesized **Golden `#13+` Blueprint** as Late Submission `#31` ([sub31_late_0.17pub_0.13priv_golden13plus.zip](../archive/sub31_late_0.17pub_0.13priv_golden13plus.zip)): exact `#13` (`T=0.1`, `8192/4096`, `28c/8m/40t`, `0` skills/LoRA) plus `timeout_seconds: 60` (`#09`), 1-strike `python3` inline edit fallback (`#19`), and removing `/tmp/repro.py` & `docs_src/`/`OpenAPI` mentions (`6,726 B`).
- **Observed Score:** **`0.17` Public / `0.13` Private** (`0.150` mean, `0.13` floor, `0.147` H-Mean — tied Rank 4 dual-split; updating tuned `#08–#31` `n=24` to `0.1483` Pub / `0.1279` Priv, `r = +0.2125`, and `Clean 28c/8m/40t Core` `n=9` to `0.160` Pub / `0.147` Priv / `0.153` mean).
- **Three Unfiltered Scientific Lessons:**
  1. **`T=0.1` still beat `T=0.2` across paired runs:** Our `T=0.1` pair (`#13` `0.17/0.20` + `#31` `0.17/0.13`) averaged **`0.170` Pub / `0.165` Priv (`0.168` mean)** vs our `T=0.2` pair (`#11` `0.20/0.12` + `#17` `0.17/0.10`) at **`0.185` Pub / `0.110` Priv (`0.148` mean)** — a **`+0.055` Private lift** and rock-steady `0.17` Public on both runs.
  2. **Single-run winners do not stack additively:** Combining `#13` (`0.20` Priv) + `#09` (`60s` -> `0.17` Priv) + `#19` (`python3` fallback -> `0.17` Priv) did not reach `0.22+`. Two mechanisms explain why: (a) `#13`'s `0.20` Private included favorable `+0.03–0.04` tail variance on ~60 hidden tasks, and (b) bundling `timeout_seconds: 60` + `python3` heredoc edits together introduced unisolated variance (e.g., `60s` can clip occasional slow test collection inside 2-vCPU Private containers).
  3. **True Unadapted Base Ceiling (`~0.16–0.17`):** Across 30 scored submissions, prompt/sampling/budget tuning on unadapted `gemma-4-31b-it-qat-w4a16-ct` converges to **`~0.16–0.17` expected resolution rate** (variance tails `0.13–0.20`). Reliably exceeding `0.22+` on both splits requires **on-policy RLVR / rejection-sampled Gemma 4 fine-tuning** or genuine execution-verified multi-candidate (`Pass@K`) selection.

---

## 4. What Did NOT Work (And the Exact Forensic Root Causes)

### 4.1. ADK `SkillToolset` (`swe-toolkit`: `locate.py` + `audit.py`) — `0.12–0.13` on Both Splits (`#27`, `#28`)
- Both pure-declarative `swe-toolkit` submissions locked to **`0.13` Public / `0.12–0.13` Private** (`#27 v10`: `0.13/0.12`; `#28 v12_lean3`: `0.13/0.13`), even after fixing prompt bloat (`9.6 KB -> 6.4 KB`), `max_turns` (`44 -> 40`), and `thinking_budget` (`1792 -> 3072`).
- **Exact Root Cause Found in Code:**
  1. `locate.py` walked directories **strictly alphabetically (`dirnames[:] = sorted(...)`)** with a hard **`2.4s` walk deadline** and **`2.7s` AST-parse deadline**. On our small 16-vCPU local benchmark repos (`fastapi` core ~55 `.py` files, `rich` ~90 `.py` files), it indexed 100% of files in `<1.5s`. On larger unseen Private repos inside **2-vCPU throttled Docker**, `locate.py` timed out inside `a*..c*`, completely missing `d*..z*` source directories and `tests/` (near `'t'`) — whereas plain C `grep -rn` scans an entire repo in `0.05s`!
  2. `SkillToolset` added 3 extra tool schemas (`+550–670` Turn-1 tokens), pushing trajectories earlier into ADK's `14,336`-token compaction wall (`24–45s` per compaction).

### 4.2. Off-Policy SFT LoRA (`SFT_V2` on `Nemotron-SFT-SWE-v3`) — `0.12` Public / `0.10` Private (`#29`)
- **Training Looked Textbook:** `322` external Python trajectories across `144` non-overlapping repos (`0%` competition overlap), exact Gemma 4 token-anchor thinking mask (`100%` `<|channel>thought\n` preserved), clean convergence (`eval_loss: 0.6666 -> 0.6068`), passed live 2-turn Kaggle vLLM canary, and beat our old `0.13` `swe-toolkit` baseline on `holdout_16` (`6/16` raw / `7/16` Docker vs `5/16`).
- **Live LB & Paired Shootout Exposed the Fatal Flaw:**
  - Live LB crashed to **`0.12` Public / `0.10` Private**.
  - On our fresh 4-repo paired Kaggle 4× L4 shootout (`fresh_12`: `fastapi`, `rich`, `requests`, `httpx`), turning LoRA strength down produced a **strictly monotonic improvement**:
    - **`1.0×` LoRA (`alpha=16, T=0.2`):** `1/12` raw / `3/12` Docker (`392.8s/t`, **`10` infinite repetition loops burning `25.8 min` across `9/12` tasks!**)
    - **`0.5×` LoRA (`alpha=8, T=0.6/k=64`):** `2/12` raw / `3/12` Docker (`331.8s/t`, `1` loop — cured loops, still trailed base!)
    - **`0.0×` LoRA (`BASE_020`, unadapted `31B`):** **`3/12` raw / `5/12` Docker** (`339.1s/t`, `1` loop)
- **Lesson:** Off-policy SFT trained on another model's synthetic trajectories (`Nemotron`) in `bf16` and bolted onto a W4A16-quantized `31B` model destabilizes decoding (triggering verbatim thought loops at `T=0.2`) and degrades native reasoning. Meaningful LoRA gains on a strong quantized base require **on-policy rejection-sampled / RL trajectories** generated by Gemma 4 itself.

### 4.3. `AgentTool` Add-Ons (`patch_reviewer` `#25` & `fresh_debugger` `#30`) — Public Mirage (`0.17–0.18` Pub -> `0.12–0.13` Priv)
- `#25` (`patch_reviewer`, `T=1.0/k=64` solver + `T=0.1` reviewer): `0.18` Public / `0.13` Private (`-0.05`). Local trace audits showed the same-model 31B reviewer rubber-stamped `8/8` patches (`VERDICT: PASS`) while burning `23.2%` of runtime.
- `#30` (`Finalist C`, hardened prompt + conditional Pass@2 `fresh_debugger`): `0.17` Public / `0.12` Private (`-0.05`). On `fresh_12`, it tied `BASE_020` (`5/12` Docker, `44s/t` faster, `0` `wf_err`, `12/12` clean submits), but the root model triggered `fresh_debugger` `0/12` times, leaving its Private score identical to `#11` (`0.12`).

### 4.4. Hardcoding Public Repo Hotspot Maps (`#12`) — `-0.05` Private Generalization Penalty
- Adding a `"Step 2.5 package hotspot map (fastapi/rich/requests/httpx)"` dropped Private LB to **`0.10`** (`0.15` Public), compared to **`0.20` Private** when reverting that hotspot map back to exact `#11` (`submission_0_20.zip`) with `T=0.1` (`#13`) the very next day.

### 4.5. Evaluation & Selection Methodology Pitfalls
1. **Unanchored Local Validation:** For two weeks we benchmarked `swe-toolkit` and `SFT_V2` on `holdout_16` (`fastapi` + `rich` only) against `v12` (`5/16`) without ever running `submission_0_20.zip` on `holdout_16`. Because `v12` was a `0.13` LB agent, beating it (`6/16`) created an illusion of `0.22+` when the true anchor was much higher. The moment we ran a **paired head-to-head shootout against exact `submission_0_20.zip` on an unseen 4-repo split (`fresh_12`)**, local eval immediately caught `SFT_V2`'s failure (`1/12` vs `3/12` raw; `3/12` vs `5/12` Docker).
2. **Post-Eval Config Edits:** Shrinking `max_time_minutes: 6 -> 5` before uploading `#29` without re-evaluating killed tasks mid-edit (`3/6` winning `holdout_16` solves took `> 5m` even on 16-vCPU subprocess).
3. **Final 2-Pick Portfolio Selection:** On a small, noisy ~60-task Public split (`Pearson r = +0.214` with Private among tuned runs), selecting solely by peak Public score (`#11 = 0.20` Pub -> `0.12` Priv; auto-selected `#25 = 0.18` Pub -> `0.13` Priv) left our **#1 Private & #1 Combined submission (`#13 = 0.17` Pub / `0.20` Priv)** unselected.

---

## 5. Complete 30-Submission Log (Chronological)

| # | Sub ID | Date (IST) | Status | Public | Private | Mean | `Priv−Pub` | Category | Summary / Key Changes |
| :-: | :--- | :--- | :--- | :-: | :-: | :-: | :-: | :--- | :--- |
| 01 | `57520535` | 2026-10-22 | Succeeded | `0.00` | `0.00` | `0.000` | `+0.00` | Early Baseline | Initial setup / empty baseline |
| 02 | `57660480` | 2026-10-26 | Succeeded | `0.12` | `0.12` | `0.120` | `+0.00` | Early Baseline | First working single-agent baseline |
| 03 | `57705162` | 2026-10-27 | Succeeded | `0.10` | `0.08` | `0.090` | `-0.02` | Multi-Agent | Multi-agent architecture (`explorer`/`coder`/`verifier`) |
| 04 | `—` | 2026-10-28 | Exception | `—` | `—` | `—` | `—` | Error | Single agent focused; Thinking on (Notebook Threw Exception) |
| 05 | `57781324` | 2026-10-30 | Succeeded | `0.06` | `0.06` | `0.060` | `+0.00` | Low Thinking / Early | Early low-thinking config |
| 06 | `57835477` | 2026-10-31 | Succeeded | `0.10` | `0.05` | `0.075` | `-0.05` | Low Thinking / Early | Early experiment |
| 07 | `57879675` | 2026-11-01 | Succeeded | `0.12` | `0.15` | `0.135` | `+0.03` | Single-Agent 31B | Early single-agent 31B |
| 08 | `57934649` | 2026-11-03 | Succeeded | `0.15` | `0.12` | `0.135` | `-0.03` | Single-Agent (`tb=2048`) | `24c/5m/35t`, `T=0.2`, `tb=2048`, `max_out=8192`, `tests/` + `HEAD~1` |
| **09** | **`57984552`** | **2026-11-04** | **Succeeded** | **`0.13`** | **`0.17`** | **`0.150`** | **`+0.04`** | **Clean `28c/8m/40t` Core** | **`#08` (`tb=2048`) + `eval_config` upgrade only: `timeout_seconds=60`, `28c/8m/40t`** |
| 10 | `58022806` | 2026-11-05 | Succeeded | `0.15` | `0.13` | `0.140` | `-0.02` | Single-Agent (`tb=2048`) | `28c/8m/40t/240s`, Graph-first localization, `T=0.2`, `tb=2048` |
| **11** | **`58047501`** | **2026-11-06** | **Succeeded ★** | **`0.20`** | **`0.12`** | **`0.160`** | **`-0.08`** | **Clean `28c/8m/40t` Core** | **User Pick #1 (`submission_0_20.zip`): `T=0.2/k=40`, `8192/4096`, `28c/8m/40t/240s`** |
| 12 | `58073619` | 2026-11-07 | Succeeded | `0.15` | `0.10` | `0.125` | `-0.05` | Repo-Overfit Prompt | `0.20` base + `fastapi/rich/requests/httpx` hotspot map |
| **13** | **`58112638`** | **2026-11-08** | **Succeeded 🏆** | **`0.17`** | **`0.20`** | **`0.185`** | **`+0.03`** | **Clean `28c/8m/40t` Core** | **#1 OVERALL (`submission_(4).zip`): Byte-identical to `#11` (`submission_0_20.zip`) with ONLY `temperature: 0.2 -> 0.1` (`8192/4096`, `28c/8m/40t/240s`)** |
| 14 | `58152771` | 2026-11-09 | Succeeded | `0.15` | `0.13` | `0.140` | `-0.02` | Clean `28c/8m/40t` Core | `0.20` base (`T=0.2`) + 2-strike `edit_file` Python fallback |
| 15 | `58186495` | 2026-11-10 | Succeeded | `0.15` | `0.13` | `0.140` | `-0.02` | Budget / Tool Ablation | `0.20` base + `31c/43t` + `pytest -x -q --tb=short` |
| 16 | `58230385` | 2026-11-11 | Succeeded | `0.15` | `0.13` | `0.140` | `-0.02` | Budget / Tool Ablation | `0.20` base minus `search_similar_code` & `get_code_subgraph` |
| 17 | `58258482` | 2026-11-12 | Succeeded | `0.17` | `0.10` | `0.135` | `-0.07` | Clean `28c/8m/40t` Core | Byte-identical re-run of `#11` (`submission_0_20.zip`, `T=0.2`) |
| 18 | `58293322` | 2026-11-13 | Succeeded | `0.17` | `0.13` | `0.150` | `-0.04` | Clean `28c/8m/40t` Core | 1-line `Target\|Finding\|Next`, `8192`, `k=5`, `28c/8m/40t` |
| **19** | **`58334746`** | **2026-11-14** | **Succeeded** | **`0.13`** | **`0.17`** | **`0.150`** | **`+0.04`** | **Clean `28c/8m/40t` Core** | **`max_output_tokens=12288` (`tb=4096`), 1-line thought, anti-loop `edit_file` + `python3` fallback, `28c/8m/40t`** |
| 20 | `58382920` | 2026-11-15 | Succeeded | `0.12` | `0.05` | `0.085` | `-0.07` | `max_turns > 40` | `max_turns=60` + prompt change on `0.20` base |
| 21 | `58421456` | 2026-11-16 | Succeeded | `0.12` | `0.13` | `0.125` | `+0.01` | `max_turns > 40` | `T=0.2/k=30`, `8192/4096`, `28c/8m/54t`, `6.9 KB` prompt |
| **22** | **`58458707`** | **2026-11-17** | **Succeeded** | **`0.15`** | **`0.17`** | **`0.160`** | **`+0.02`** | **Clean `28c/8m/40t` Core** | **`v3`: `0.20` base + `top_k=50` + repro-first + `get_status <120s` + `allow_multiple` (`28c/8m/40t`)** |
| 23 | `58524265` | 2026-11-19 | Succeeded | `0.13` | `0.13` | `0.130` | `+0.00` | `max_turns > 40` | Isolated `max_turns=60` on exact `0.20` base |
| 24 | `58577351` | 2026-11-20 | Succeeded | `0.10` | `0.10` | `0.100` | `+0.00` | `include_thoughts=false` | `Bet A`: `T=0.1`, `tb=4096`, **`include_thoughts=false`**, `40t` |
| **25** | **`58634355`** | **2026-11-21** | **Succeeded ★** | **`0.18`** | **`0.13`** | **`0.155`** | **`-0.05`** | **AgentTool** | **Auto-Pick #2 (`submission_0_18.zip`): `T=1.0/k=64` + `T=0.1` `patch_reviewer` `AgentTool`** |
| 26 | `58717417` | 2026-11-22 | Succeeded | `0.17` | `0.13` | `0.150` | `-0.04` | Budget / Tool Ablation | `slot1_v4`: `5120/3072`, `T=0.4/k=64`, `35c/6m/44t/120s`, `6.69 KB` |
| 27 | `58851024` | 2026-11-25 | Succeeded | `0.13` | `0.12` | `0.125` | `-0.01` | ADK Skills (`swe-toolkit`) | `v10`: `34c/44t/6m/150s`, `3840/1792`, `swe-toolkit` (`locate.py` + `audit.py`) |
| 28 | `58963562` | 2026-11-27 | Succeeded | `0.13` | `0.13` | `0.130` | `+0.00` | ADK Skills (`swe-toolkit`) | `v12_lean3`: `4.4 KB` + `0.75 KB` `swe-toolkit`, `5120/3072`, `30c/40t/7m/180s` |
| 29 | `59098116` | 2026-11-29 | Succeeded | `0.12` | `0.10` | `0.110` | `-0.02` | Off-Policy SFT LoRA | `v14_clean` + `SFT_V2` (`r=16, alpha=16`, `Nemotron`), `5m/120s/30c/40t`, `5120/3072` |
| 30 | `59218406` | 2026-12-01 | Succeeded | `0.17` | `0.12` | `0.145` | `-0.05` | AgentTool | `Finalist C`: Hardened `0.20` (`8192/4096`, `8m/30c/40t`, `0` skills) + `fresh_debugger` `AgentTool` |
| **31** | `late` | 2026-12-10 | Succeeded (Late) | `0.17` | `0.13` | `0.150` | `-0.04` | Clean `28c/8m/40t` Core | **Prospective `#13+` validation:** `#13` (`T=0.1`) + `60s` timeout + `python3` fallback + `/tmp/repro.py` & `docs_src`/`OpenAPI` scrub (`6,726 B`) |

*(★ = Evaluated for final leaderboard score; 🏆 = Best Private LB & Best Combined Mean across all 30 runs.)*

---

## 6. Playbook for the Next Autonomous Coding Agent Competition

1. **Always Anchor Local Eval Against Your Live Best Submission on Multi-Repo Splits:** Never compare a new architecture solely against an intermediate baseline or a 2-repo subset. Run paired head-to-head evals (`anchor` vs `candidate` in the same vLLM server) across diverse repo layouts, and mirror container CPU/memory throttling (`2 vCPUs / 4 GiB`) when testing custom scripts.
2. **Never Edit Configs After Local Validation:** Freeze every YAML, prompt, and timeout identically between local eval and upload.
3. **Treat `T=0.1` + `include_thoughts: true` + `max_output_tokens >= 8192–12288` + Short Command Timeouts (`60s`) as the Default Foundation on Gemma 4:** Keep the agent loop minimal (single root agent, native tools, `<= 40` turns, `0` repo hardcodes) before layering complexity.
4. **Only Use On-Policy Data for Agent LoRA Fine-Tuning:** Skip off-policy synthetic traces from other model families on quantized base models; invest compute in on-policy rejection sampling (filtering the base model's own verified passing trajectories) or RLVR.
5. **Hedge Final 2-Pick Selections Against Public/Private Shakeup:** When Public-Private correlation is noisy (`r ≈ 0.21`), never pick two high-Public/high-complexity variants — pair **1 highest-Public submission** with **1 cleanest, lowest-temperature, 100% repo-agnostic single-agent submission**.
