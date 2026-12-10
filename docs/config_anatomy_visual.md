# Visual Anatomy of a Gemma 4 Developer Agent Submission

A visual, block-by-block breakdown of every configuration file, prompt section, harness boundary, and runtime interaction in our **#1 Dual-Split Champion (`#13`: `0.17` Public / `0.20` Private)** — grounded in all `30` competition submissions and the official `swegemma` harness specification.

> **Companion Docs:** [Knowledge Digest](knowledge_digest.md) | [30-Submission Findings](post_competition_findings.md) | [Official Harness Spec](../data/HARNESS_README.md) | **Live Champion Files:** [submission/](../submission/)

---

## 1. Big-Picture Submission & Runtime Architecture

Every competition submission is a **declarative-only** directory (no `agent.py`, unpacked `< 3 GiB`, single base model from `ALLOWED_MODEL_NAMES`). Our winning submission (`#13`) contains just **4 files (`7,895 B` unpacked)** — intentionally omitting every optional extension that degraded Private LB:

```mermaid
flowchart LR
    subgraph SUB["submission/ (4 Files · 7,895 B Unpacked)"]
        direction TB
        A["1. agent.yaml (474 B) · Identity, Model & 9 Native Tools"]
        S["2. configs/sampling.yaml (574 B) · T=0.1, 8192/4096, Thinking"]
        E["3. eval_config.yaml (94 B) · 28c / 8m / 40t / 240s"]
        P["4. prompts/system.md (6,753 B · 85.5%) · 5-Step Protocol"]
        A -- "!include" --> P
        A -- "!include" --> S
    end

    subgraph OPT["Optional Harness Extensions (All Degraded Private LB)"]
        direction TB
        O1["sub_agents/*.yaml · Multi-Agent #03 (0.08) / AgentTool #25,#30 (0.12-0.13)"]
        O2["skills/name/ · ADK SkillToolset #27,#28 (0.12-0.13)"]
        O3["adapters/name/ · Off-Policy LoRA #29 (0.10)"]
    end

    subgraph RUN["swegemma Runtime (Kaggle 4x NVIDIA L4 · 96 GB VRAM)"]
        direction TB
        C["adk-submission Compiler · Schema & Single-Model Gate"]
        V["vLLM Server (:8000/v1) · TP=4, max_model_len=32,768"]
        CA["Container A (Agent Sandbox) · 2 vCPU, 4 GiB, network=none"]
        CB["Container B (Grader) · Strip Tests, Apply Patch, Hermetic pytest"]
    end

    SUB --> C
    OPT -. "Avoided in #13" .-> C
    C --> V
    E --> CA
    V <--> CA
    CA -- "git add -N . && git diff" --> CB
```

### Submission File Share (`7,895 B` Unpacked = `0.0002%` of `3 GiB` Limit)

```mermaid
xychart-beta
    title "Champion #13 File Size Breakdown (Bytes)"
    x-axis ["prompts/system.md", "configs/sampling.yaml", "agent.yaml", "eval_config.yaml"]
    y-axis "Bytes" 0 --> 7000
    bar [6753, 574, 474, 94]
```

| # | File | Size | Share | Role in Harness | Competition Impact |
| :-: | :--- | :-: | :-: | :--- | :--- |
| **1** | [`agent.yaml`](../submission/agent.yaml) | `474 B` | `6.0%` | Declares root `LlmAgent`, base model, `!include` wiring, and allowed built-in tools | Single root agent + all `9` native tools was used by **4/4 (`100%`)** of `>= 0.17` Private runs |
| **2** | [`configs/sampling.yaml`](../submission/configs/sampling.yaml) | `574 B` | `7.3%` | Controls decoding (`temperature`, `top_p`, `top_k`, `seed`) and thinking/output token budgets | Highest-ROI knobs: `include_thoughts: true` (`+0.085` mean) & `temperature: 0.1` (`+0.090` Priv) |
| **3** | [`eval_config.yaml`](../submission/eval_config.yaml) | `94 B` | `1.2%` | Sets per-task wall-clock time, tool call cap, turn cap, and bash command timeout | `28c / 8m / 40t` was used by **4/4 (`100%`)** of `>= 0.17` Private runs; `timeout_seconds: 60` (`#09`) lifted Priv `+0.05` |
| **4** | [`prompts/system.md`](../submission/prompts/system.md) | `6,753 B` | `85.5%` | Defines tool-call protocol, exact signatures, 5-step SWE trajectory, guardrails, and budget discipline | Lean `~6.75 KB` (`4,356` Turn-1 tokens) delayed ADK's `14,336`-token compaction wall |

---

## 2. File 1: `agent.yaml` (`474 B`) — Identity, Model & Tool Registry

`agent.yaml` is the entry point compiled by `adk-submission`. Every field maps directly to a closed host registry (`ModelRegistry` and `ToolRegistry`).

```mermaid
flowchart TD
    ROOT["agent.yaml (Root LlmAgent · 15 lines)"]
    ROOT --> ID["Block A: Identity · name: swe_agent · description: concise role"]
    ROOT --> MOD["Block B: Model Rule · gemma-4-31b-it-qat-w4a16-ct · Single Base Model Invariant"]
    ROOT --> INC["Block C: !include Wiring · instruction -> prompts/system.md · generate_content_config -> configs/sampling.yaml"]
    ROOT --> TOOLS["Block D: 9 Native Built-In Tools (Closed ToolRegistry)"]

    TOOLS --> T1["File Ops (3) · read_file · edit_file · write_file"]
    TOOLS --> T2["Code Graph (3) · search_similar_code · get_code_neighbors · get_code_subgraph"]
    TOOLS --> T3["Execution & Lifecycle (3) · run_command · get_status (free) · submit_patch (free, root-only)"]
```

### Field-by-Field Anatomy & Competition Evidence

| Block | YAML Key | Champion Value (`#13`) | Harness Rule / Constraint | What Competition Data Proved |
| :--- | :--- | :--- | :--- | :--- |
| **Identity** | `name`, `description` | `swe_agent` | Root agent identifier (`agent_class` defaults to `LlmAgent`) | Keep single root agent; multi-agent `explorer`/`coder`/`verifier` (`#03`) collapsed to `0.10 / 0.08` |
| **Base Model** | `model` | `gemma-4-31b-it-qat-w4a16-ct` | Must match 1 of 4 W4A16 models in `ALLOWED_MODEL_NAMES` across all agents | Largest permitted model (`~16–18 GB` across 4× L4 leaves `~68 GB` for KV cache) |
| **Wiring** | `instruction`, `generate_content_config` | `!include prompts/system.md`, `!include configs/sampling.yaml` | Relative path only; no `..` escape; max `50 MiB` expanded | Clean separation enables 1-line A/B sweeps (like `#11` vs `#13`) without touching prompt bytes |
| **File Tools** | `read_file`, `edit_file`, `write_file` | Enabled (`3/3`) | `read_file`: `150` lines / `10,000` chars cap; `write_file`: `/workspace` only | Never pass `end_line=-1`; never point `write_file` at `/tmp/...` (triggers path-traversal `FileWriteError`) |
| **Graph Tools** | `search_similar_code`, `get_code_neighbors`, `get_code_subgraph` | Enabled (`3/3`) | Pre-built call/semantic graph per repo; `5,000`-char stdout limit | Removing 2 graph tools (`#16`: `0.15/0.13`) hurt terse tasks where lexical `grep` missed |
| **Lifecycle** | `run_command`, `get_status`, `submit_patch` | Enabled (`3/3`) | `get_status` & `submit_patch` are free (`count_tool_call=False`); `submit_patch` root-only | Native C `grep`/`pytest` via `run_command` beat custom Python ADK skills (`locate.py`/`audit.py`, `#27/#28`: `0.13/0.12–0.13`) |
| **Omitted** | `sub_agents`, `skills`, `adapter` | **None (`0`)** | Permitted by schema (`< 3 GiB`, `max_lora_rank <= 128`) | Every omitted feature regressed Private LB: `AgentTool` (`0.12–0.13`), ADK skills (`0.12–0.13`), off-policy LoRA (`0.10`) |

---

## 3. File 2: `configs/sampling.yaml` (`574 B`) — Decoding & Token-Window Budget

`configs/sampling.yaml` is injected into `generate_content_config` and forwarded through LiteLLM to vLLM (`tool_call_parser="gemma4"`, `reasoning_parser="gemma4"`, `max_model_len=32,768`).

### How `sampling.yaml` Partitions the `32,768`-Token vLLM Context Window

```mermaid
flowchart LR
    subgraph CTX["vLLM Context Window: max_model_len = 32,768 Tokens (4x L4, TP=4)"]
        direction LR
        T1["Turn-1 Prompt · ~4,356 tok · system.md + 9 schemas + task"]
        HIST["Multi-Turn History · Retained thoughts + tool outputs · Compacts at 14,336 tok"]
        HEAD["Active Prompt Ceiling · up to 24,576 tok"]
        subgraph OUT["max_output_tokens = 8,192 (or 12,288 in #19)"]
            direction TB
            TH["thinking_budget: 4,096 · Retained thought channel"]
            PAY["Payload Headroom: 4,096 · Tool-call JSON + edit_file strings"]
        end
        T1 --> HIST --> HEAD --> OUT
    end
```

### Parameter-by-Parameter Anatomy & A/B Competition Proof

| Group | Key | `#13` Value | Golden Blueprint | Exact Role in vLLM / ADK | Empirical Competition Proof |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **Decoding** | `temperature` | **`0.1`** | **`0.1`** | Controls sampling randomness | **Pure 1-char A/B win:** `#13` (`T=0.1`: `0.17 Pub / 0.20 Priv`) vs byte-identical `#11` & `#17` (`T=0.2`: `0.185 Pub / 0.110 Priv` avg) = **`+0.090` Private gain** |
| | `top_p` | `0.95` | `0.95` | Nucleus probability cutoff | Stable across all top dual-split runs (`#13`, `#22`, `#19`, `#09`) |
| | `top_k` | `40` | `40` (or `50`) | Top-`k` candidate cap | `40` won `#13` (`0.17/0.20`); `50` won `#22` (`0.15/0.17`); `64` + `T=1.0` (`#25`) shook down to `0.13` Priv |
| | `seed` | `42` | `42` | Best-effort deterministic seed | Forwarded to vLLM; note byte-identical `#11` vs `#17` still varied `±0.03` Pub / `±0.02` Priv |
| **Output Budget** | `max_output_tokens` | `8192` | `8192` (or `12288`) | Hard cap on thinking + tool-call tokens per turn | `8192` drove `#13` (`0.20` Priv) & `#22` (`0.17` Priv); `12288` (`#19`, `0.17` Priv) prevented mid-JSON `edit_file` truncation on multi-hunk patches |
| **Thinking Config** | `thinking_budget` | `4096` | `4096` | Forwards `thinking_token_budget` to vLLM's logits processor | **100% (`2/2`)** of runs with `>= 0.15` on BOTH splits used `4096`; `< 2048` (`#27`: `1792`) caused `8/8` mid-sentence thought cutoffs |
| | `include_thoughts` | **`true`** | **`true`** | Retains `Part(thought=True)` in subsequent multi-turn history | **Largest single lever (`+0.085` mean):** `#13` (`true`: `0.17 / 0.20`) vs `#24` (`false`: `0.10 / 0.10`) |
| **Omitted** | `thinking_level` | *(omitted)* | *(omitted)* | Maps to `reasoning_effort`; conflicts with vLLM `/v1` | Explicitly omitted per [`HARNESS_README.md` L149](../data/HARNESS_README.md) |

---

## 4. File 3: `eval_config.yaml` (`94 B`) — Budget Guardrails & Termination State Machine

`eval_config.yaml` is parsed by `load_submission_eval_config()` in `scripts/inference.py` to govern the Container A execution loop. Container setup time is **excluded** — the clock starts only at `start_agent_session()`.

```mermaid
flowchart LR
    START["Session Start · Timer=0s, Calls=0, Turns=0"]
    START --> LOOP["Active Agent Turn · Each bash cmd <= timeout_seconds"]
    LOOP --> COMP{"Context >= 14,336 tok or 15 turns?"}
    COMP -- "Yes" --> DOCOMP["ADK Compaction · Retain 5 events, overlap 2 (~24-45s)"]
    DOCOMP --> LOOP
    COMP -- "No" --> WARN{"10 calls left? (Call 18 of 28)"}
    WARN -- "Yes" --> INJECT["Harness injects budget_warning · Prompt forces immediate edit + submit"]
    INJECT --> ENDGATE
    WARN -- "No" --> ENDGATE
    ENDGATE{"Termination Condition?"}
    ENDGATE -- "submit_patch() called" --> PATCH["Extract Patch · git add -N . && git diff"]
    ENDGATE -- "28 calls / 8 min / 40 turns / 3 nudges" --> FALLBACK["Auto Fallback · Harness extracts unsubmitted diff"]
    ENDGATE -- "Continue" --> LOOP
    PATCH --> GRADE["Strip Protected Tests -> Container B Grading"]
    FALLBACK --> GRADE
```

### Knob-by-Knob Breakdown & Competition Envelope

| Key (`evaluation.*`) | Harness Default | `#13` Value | Golden Blueprint | What Happens at Limit | Competition Verdict |
| :--- | :---: | :---: | :---: | :--- | :--- |
| `max_tool_calls` | `100` (`10` sample) | **`28`** | **`28`** | Fires `budget_warning` at `10` calls left (`Call 18`); hard stops at `28` | **4/4 (`100%`)** of `>= 0.17` Private runs used `28` |
| `max_time_minutes` | `60` (`1` sample) | **`8`** | **`8`** | Hard kills agent loop & triggers fallback patch extraction | `8m` survives 2-vCPU Docker `pytest`; `5m` (`#08`, `#29`) starved multi-file edits (`0.10–0.12` Priv) |
| `max_turns` | `500` (`50` sample) | **`40`** | **`40`** | Hard cap on LLM turns (buffer `+12` over `28` calls for errors/compaction/nudges) | Raising to `54–60` (`#20`, `#21`, `#23`) regressed **3/3 times** (`0.123` Pub / `0.103` Priv) |
| `timeout_seconds` | `300` | `240` | **`60`** *(from `#09`)* | Kills hung single bash command (`SIGKILL`) without killing the whole task | Controlled `#08 -> #09` upgrade (`24c/5m/35t -> 28c/8m/40t + 60s`) jumped Private **`+0.05`** (`0.12 -> 0.17`) by stopping hung tests on unfamiliar repos |

---

## 5. File 4: `prompts/system.md` (`85 lines`, `6,753 B`) — Visual Prompt Blueprint

`prompts/system.md` accounts for **`85.5%`** of our champion submission by byte weight. It is organized into **5 distinct functional zones** (summing to **exactly `6,753 B` / `85` lines**):

### Visual Proportion of Prompt Zones (Exact Byte Share)

```mermaid
xychart-beta
    title "prompts/system.md Byte Allocation Across 5 Zones (Total = 6,753 B)"
    x-axis ["1. Persona (L1-9)", "2. Protocol (L10-16)", "3. Tool Sigs (L17-37)", "4. 5-Step Flow (L38-82)", "5. Budget (L83-85)"]
    y-axis "Bytes" 0 --> 4000
    bar [636, 383, 1716, 3723, 295]
```

### Structural Block Map & Embedded 5-Step Agent Workflow

```mermaid
flowchart TD
    Z1["Zone 1: Persona & Turn Economy · L01-L09 · 636 B (9.4%) · Offline /workspace, 12-28 calls, 8m, 2-5 sentence thoughts"]
    Z2["Zone 2: Tool Call Protocol · L10-L16 · 383 B (5.7%) · Native tool call only, 1 tool/turn, no raw XML/JSON, no filler"]
    Z3["Zone 3: Authoritative Tool Signatures · L17-L37 · 1,716 B (25.4%) · Exact params for 9 tools + 1-retry verbatim edit_file rule"]

    subgraph Z4["Zone 4: The 5-Step Trajectory · L38-L82 · 3,723 B (55.1%)"]
        direction TB
        S1["Step 1: Understand Task · L40-L44 · 670 B (9.9%) · Extract symbols, inspect Workspace Layout, check tests/ & HEAD~1"]
        S2["Step 2: Lexical-First Localization · L45-L55 · 763 B (11.3%) · 1-3 calls: grep -rn -> -C 3 -> git log -> graph fallback"]
        S3["Step 3: Root Cause & Guardrails · L56-L64 · 1,068 B (15.8%) · Wrapper/companion check + 4 mandatory anti-tamper & hygiene rules"]
        S4["Step 4: Surgical Implementation · L65-L70 · 403 B (6.0%) · Re-read exact lines, unique edit_file anchor, preserve style/types"]
        S5["Step 5: Verification & Submission · L71-L82 · 793 B (11.7%) · Targeted pytest -> inline repro -> git status/diff -> submit_patch()"]
        S1 --> S2 --> S3 --> S4 --> S5
        S5 -. "Test failure / edge case" .-> S4
    end

    Z5["Zone 5: Budget Discipline · L83-L85 · 295 B (4.4%) · Localize by Call 2-4, first edit Call 6-10, immediate stop on budget_warning"]

    Z1 --> Z2 --> Z3 --> Z4 --> Z5
```

### Line-by-Line Prompt Dissection & Post-Competition Audit

| Zone / Section | Lines | Size (`%`) | Exact Job in the Agent Loop | Post-Competition Audit & Upgrade Notes |
| :--- | :---: | :---: | :--- | :--- |
| **1. Persona & Turn Economy** | `L01–L09` | `636 B` (`9.4%`) | Grounds `/workspace` offline sandbox, sets `12–28` call / `8m` pacing, caps thoughts at `2–5` sentences noting `filepath:lines` | **Worked well.** Keeping `filepath:lines` in `Part(thought=True)` survived ADK compaction (`#13`: `0.20` Priv) |
| **2. Tool Call Protocol** | `L10–L16` | `383 B` (`5.7%`) | Enforces native structured tool calls (`1` tool/turn), bans raw `<tool_call>` XML text and filler prose | **Critical.** Prevents premature plain-text turn exits that burn the harness's `3` continuation nudges |
| **3a. File Tool Signatures** | `L19–L23` | `561 B` (`8.3%`) | Exact signatures for `read_file` (1-indexed, max `150` lines, ban `-1`), `edit_file`, `write_file` | **Critical.** Stops Gemma 4 from hallucinating `end_line=-1` or wrong parameter names (`path` vs `filepath`) |
| **3b. Graph Tool Signatures** | `L24–L28` | `558 B` (`8.3%`) | Exact signatures for `search_similar_code(query, k)`, `get_code_neighbors`, `get_code_subgraph` | **Worked well.** Stops `repo_name` arg hallucination and documents exact dotted symbol format |
| **3c. Exec, Lifecycle & Retry** | `L29–L37` | `563 B` (`8.3%`) | Documents `run_command` (`5,000`-char limit), free `get_status()`, root-only `submit_patch()`, and verbatim `edit_file` retry rule | **Upgrade from `#19` (`0.17` Priv):** Add immediate `run_command("python3 -c ...")` fallback after 1 failed `edit_file` to kill retry loops |
| **4a. Step 1 — Understand** | `L40–L44` | `670 B` (`9.9%`) | Extracts identifiers; teaches terse-prompt fallback (`tests/` + `git log -n 5 --stat HEAD~1`) | **Minor cleanup:** Strip incidental `docs_src/` mention on `L42` for strict 100% repo neutrality |
| **4b. Step 2 — Localize** | `L45–L55` | `763 B` (`11.3%`) | Bounded C `grep -rn` -> context `-C 3` -> `git log` -> graph fallback (`search_similar_code` / `get_code_neighbors`) | **Huge win.** C `grep` runs in `0.05s` inside 2-vCPU Docker (unlike `locate.py` which timed out alphabetically at `2.4s`) |
| **4c. Step 3 — Root Cause** | `L56–L64` | `1,068 B` (`15.8%`) | Multi-layer/companion completeness check + bans bare `except: pass`, protected test edits, and `/workspace` scratch files | **2 known bugs to fix in future builds:** (1) Strip `OpenAPI helpers` / `docs_src/` on `L58`; (2) **Delete `/tmp/repro.py` on `L63`** (caused `10` `write_file` `FileWriteError` crashes on `fresh_12`; use inline `python3 -c` / heredoc only!) |
| **4d. Step 4 — Implement** | `L65–L70` | `403 B` (`6.0%`) | Mandatory re-read before `edit_file`, unique surrounding context, preserve types & backwards compatibility | **Synergized with `T=0.1`:** Low temperature eliminated whitespace/indent copy errors in `old_string` |
| **4e. Step 5 — Verify & Submit** | `L71–L82` | `793 B` (`11.7%`) | Targeted `pytest` (never bare full-suite `pytest`), inline repro check, `git status/diff` hygiene check, immediate `submit_patch()` | **Known bug to fix:** Delete `/tmp/repro.py` mention on `L74` (same `FileWriteError` cause as `L63`) |
| **5. Budget Discipline** | `L83–L85` | `295 B` (`4.4%`) | Pacing milestones (localize Call `2–4`, edit Call `6–10`) + emergency stop on `budget_warning` | **Directly tied to `eval_config.yaml` (`28c`):** `budget_warning` fires at Call `18` (`10` calls left) |

---

## 6. How All 4 Configs Fire Together During a Single Task

```mermaid
sequenceDiagram
    participant Cfg as 4 Submission Configs
    participant ADK as ADK + vLLM (4x L4)
    participant BoxA as Container A (2 vCPU / 4 GiB)
    participant BoxB as Container B (Grader)

    Cfg->>ADK: agent.yaml (31B-QAT, 9 tools) + sampling.yaml (T=0.1, 8192/4096, inc_thoughts=true)
    Cfg->>ADK: prompts/system.md (6,753 B -> Turn-1 ~4,356 tok)
    Cfg->>BoxA: eval_config.yaml (28 calls, 8 min, 40 turns, cmd timeout)

    ADK->>BoxA: Calls 1-3: Lexical grep -rn + tests/ + HEAD~1 (Step 1-2)
    BoxA-->>ADK: Bounded <=5,000-char stdout (fast C grep ~0.05s)
    ADK->>BoxA: Calls 4-6: read_file(start_line, end_line) <=150 lines (Step 3)
    BoxA-->>ADK: Exact source lines (thoughts retained across turns)
    ADK->>BoxA: Calls 7-10: edit_file(old_string, new_string) at T=0.1 (Step 4)
    BoxA-->>ADK: Clean match (zero copy drift)
    ADK->>BoxA: Calls 11-13: Targeted pytest -q + inline python3 -c + git diff (Step 5)
    BoxA-->>ADK: Passing verification + clean working tree
    ADK->>BoxA: Free Call: submit_patch() -> git add -N . && git diff --binary
    BoxA-->>BoxB: Non-empty agent_patch (protected test files stripped)
    BoxB->>BoxB: Fresh baseline -> 4-pass git apply -> reset tests -> apply task.test_patch -> hermetic pytest + JUnit XML
    BoxB-->>ADK: exit_code == 0 & all FAIL_TO_PASS / PASS_TO_PASS green -> resolved = True
```

---

## 7. Architecture Matrix: Champion vs Key Competition Milestones

| Milestone | Archive Zip | Files | Unpacked | Architecture | Sampling (`T / k / out / tb / inc_t`) | Budget (`c / m / t / cmd`) | Public | **Private** | Floor | Verdict |
| :--- | :--- | :-: | :-: | :--- | :---: | :---: | :-: | :-: | :-: | :--- |
| **`#13` 🏆 #1 Dual** | [`sub13_0.17pub_0.20priv_best_dual.zip`](../archive/sub13_0.17pub_0.20priv_best_dual.zip) | **`4`** | **`7.7 KB`** | Single `31B`, `9` tools, `0` skills/LoRA | **`0.1 / 40 / 8192 / 4096 / true`** | **`28 / 8 / 40 / 240s`** | **`0.17`** | **`0.20`** | **`0.17`** | **Best overall & best Private** |
| **`#11` #1 Public** | [`sub11_0.20pub_0.12priv_best_pub.zip`](../archive/sub11_0.20pub_0.12priv_best_pub.zip) | `4` | `7.7 KB` | Identical to `#13` | `0.2 / 40 / 8192 / 4096 / true` | `28 / 8 / 40 / 240s` | **`0.20`** | `0.12` | `0.12` | Only diff vs `#13`: `T=0.2` (`-0.08` Priv) |
| **`#25` Auto Pick** | [`sub25_0.18pub_0.13priv_auto_pick.zip`](../archive/sub25_0.18pub_0.13priv_auto_pick.zip) | `7` | `11.3 KB` | Root + `patch_reviewer` `AgentTool` | `1.0 / 64 / 8192 / 4096 / true` | `28 / 8 / 40 / 240s` | `0.18` | `0.13` | `0.13` | Official final `0.13`; reviewer rubber-stamped |
| **`#30` Final Sub** | [`sub30_0.17pub_0.12priv_finalist_c.zip`](../archive/sub30_0.17pub_0.12priv_finalist_c.zip) | `7` | `11.8 KB` | Hardened `0.20` + `fresh_debugger` `AgentTool` | `0.2 / 40 / 8192 / 4096 / true` | `30 / 8 / 40 / 240s` | `0.17` | `0.12` | `0.12` | `0` `wf_err` locally, but debugger fired `0/12` |
| **`#31` Late `#13+`** | [`sub31_late_0.17pub_0.13priv_golden13plus.zip`](../archive/sub31_late_0.17pub_0.13priv_golden13plus.zip) | `4` | `7.7 KB` | `#13` core + `60s` + `python3` fallback + clean prompt | `0.1 / 40 / 8192 / 4096 / true` | `28 / 8 / 40 / 60s` | `0.17` | `0.13` | `0.13` | Prospective test: held `0.17` Pub; `T=0.1` pair avg `0.165` Priv |
| **`#28` ADK Skills** | *(removed; documented)* | `7` | `~93 KB` | Single `31B` + `swe-toolkit` (`locate.py`/`audit.py`) | `0.2 / 40 / 5120 / 3072 / true` | `30 / 7 / 40 / 180s` | `0.13` | `0.13` | `0.13` | `locate.py` hit `2.4s/2.7s` alphabetical cutoff |
| **`#29` SFT LoRA** | *(removed; documented)* | `9` | `~467 MB` | `v14_clean` + off-policy `Nemotron` LoRA (`r=16`) | `0.2 / 40 / 5120 / 3072 / true` | `30 / 5 / 40 / 120s` | `0.12` | `0.10` | `0.10` | Repetition loops at `T=0.2` + `5m` starvation |
| **`#24` No Thoughts** | *(removed; documented)* | `4` | `~8 KB` | Single `31B`, `9` tools | `0.1 / 40 / 8192 / 4096 / false` | `28 / 8 / 40 / 240s` | `0.10` | `0.10` | `0.10` | Proved `include_thoughts: true` is mandatory |

---

## 8. Synthesis: Clean Next-Gen Config Diff (Applying Every Lesson to `#13`)

If reusing [`submission/`](../submission/) (`#13`) as a starting template for future SWE agent competitions, apply **just 4 surgical upgrades** proven across `#09`, `#19`, and `fresh_12`:

1. **`eval_config.yaml`:** Test `timeout_seconds: 60` (`#09`: `0.17` Priv) vs `#13`'s `240s` (`0.20` Priv) **in isolation** — our bundled Late Validation `#31` (`60s` + prompt edits) scored `0.17` Pub / `0.13` Priv, showing single-run tweaks don't stack additively and `60s` should be isolated from prompt edits.
2. **`configs/sampling.yaml`:** Keep `temperature: 0.1`, `thinking_budget: 4096`, `include_thoughts: true`; optionally raise `max_output_tokens: 8192 -> 12288` (from `#19`: eliminates mid-JSON edit truncation on long multi-hunk edits).
3. **`prompts/system.md` (`L63` & `L74`):** Remove all mentions of `/tmp/repro.py` and mandate inline `python3 -c "..."` / heredocs (eliminated `10 -> 0` `FileWriteError` path-traversal crashes; full hardened prompt cut avg time `33–44s/task` on `fresh_12`).
4. **`prompts/system.md` (`L34`, `L42`, `L58`):** Add a 1-strike `python3` inline edit fallback after a failed `edit_file` (from `#19`), and strip the two incidental `docs_src/` / `OpenAPI helpers` examples for strict 100% repo neutrality.

---

## 9. First-Timer's Glossary: LLM & SWE-Agent Vocabulary

New to LLM engineering or coding-agent benchmarks? Here is every key term used across this repository in plain English:

| Term | Plain-English Definition | Why It Mattered in This Competition |
| :--- | :--- | :--- |
| **Token** | A small piece of text (~¾ of an English word) that an LLM reads or writes. | Every file read, thought, and edit costs tokens against the model's hard limit. |
| **Context Window (`max_model_len`)** | The model's short-term working memory — total tokens it can see at once (`32,768` here). | Prompt + tool history + next reply must all stay inside `32,768` tokens. |
| **Temperature (`T`)** | Controls randomness when picking the next token (`0` = deterministic, `1+` = creative). | Lowering `T: 0.2 -> 0.1` (`#13`) lifted Private LB `+0.090` by eliminating code-copy typos. |
| **Top-K & Top-P Sampling** | Filters that drop unlikely tokens before sampling (`top_k=40` keeps top 40 words; `top_p=0.95` keeps top 95% probability mass). | Keeps outputs clean and on-distribution alongside low temperature. |
| **Thinking Budget & `include_thoughts`** | Private scratchpad tokens (`4,096`) where the model plans before calling a tool; `include_thoughts: true` keeps that reasoning in memory on future turns. | Turning `include_thoughts` off (`#24`) collapsed scores from `0.17/0.20` to `0.10/0.10` (`-0.085` mean). |
| **Quantization (`W4A16` / `QAT`)** | Shrinking model weights from 16-bit floats to 4-bit integers (*Quantization-Aware Training*). | Lets a 31-billion-parameter model fit into ~16–18 GB across 4× L4 GPUs. |
| **vLLM & KV Cache** | High-speed local inference server (`vLLM`) and its memory buffer (`KV cache`, ~68 GB here) storing math from earlier tokens. | Prevents recomputing the system prompt from scratch on every agent turn. |
| **Tool Calling / Native Tools** | Structured JSON actions (`read_file`, `edit_file`, `run_command`, etc.) that let an LLM interact with files and bash. | Using all `9` native tools cleanly beat custom scripts and pruned toolsets. |
| **Context Compaction** | Automatic summarization of older turns once conversation history gets long (`14,336` tokens / `15` turns). | Stops context overflow, but pauses ~24–45s and can drop earlier details — keeping prompts lean delays it. |
| **LoRA & Off-Policy SFT** | **LoRA** attaches small trainable weight patches to a base model; **SFT** (*Supervised Fine-Tuning*) trains by imitating examples. *Off-policy* means copying a different model's trajectories. | Off-policy `Nemotron` LoRA (`#29`) triggered 10 repetition loops on quantized Gemma 4 (`0.10` Priv). |
| **Sub-Agents, `AgentTool` & Skills** | Helper mini-agents (like a reviewer or debugger) or bundled Python helper scripts (`SkillToolset`) attached to the main agent. | Added token/latency overhead and hurt Private generalization compared to one clean root agent. |
| **Public vs Private LB & Shakeup** | **Public LB** is the score shown during the contest; **Private LB** is the final score on hidden unseen repos. **Shakeup** is when rankings shift between them. | Tuned Public-vs-Private correlation was only `r = +0.214`, so hedging with clean low-`T` agents was critical. |
| **Harness & Patch (`git diff`)** | The automated evaluation runner (`swegemma`) that isolates the agent in offline Docker, extracts its code diff, strips test edits, and runs hidden `pytest` tests. | Only real library fixes that pass hidden tests in a clean container earn `resolved = True`. |
| **Pearson `r` (Correlation)** | A number from `-1` to `+1` measuring how closely two scores move together (`+1` = lockstep, `0` = no linear link). | Our tuned runs had only `r = +0.214`, proving single-run Public LB barely predicted Private LB. |
| **Floor & Harmonic Mean (`H-Mean`)** | **Floor** = `min(Public, Private)` (your weaker split). **H-Mean** = `2 × P × R / (P + R)`, a balanced average that penalizes one-sided spikes. | Ranked `#13` (`0.17 / 0.20`, floor `0.17`, `H-Mean 0.184`) #1 over Public-only spikes like `#11` (`0.20 / 0.12`, `H-Mean 0.150`). |
| **Shorthand (`28c/8m/40t`, `tb`, `TP=4`, `wf_err`, `n`)** | `28c/8m/40t` = `28` tool calls / `8` min / `40` turns; `tb` = `thinking_budget`; `TP=4` = Tensor Parallelism across 4 GPUs; `wf_err` = `write_file` errors; `n` = number of runs. | Quick engineering labels used across tables and charts to compare budgets and diagnostics cleanly. |
