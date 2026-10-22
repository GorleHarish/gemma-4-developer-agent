# Gemma 4 Developer Agent 🤖⚡

An autonomous Software Engineering (SWE) agent designed for Google's **[Gemma 4 Developer Agent Competition](https://www.kaggle.com/competitions/gemma-4-developer-agent)** on Kaggle.

---

## 🎯 Architecture Overview

This project provides a complete foundation to develop, evaluate, and package autonomous developer agents powered by Google's **Gemma 4** model family (e.g., `gemma-4-31b-it-qat-w4a16-ct`, `gemma-4-12b-it-qat-w4a16-ct`).

Submissions run offline in Kaggle's evaluation sandbox via the `swegemma` harness. To comply with security rules, the agent is declared **declaratively** in `submission/`:

```
gemma-4-developer-agent/
├── submission/                      # Zipped directly into submission.zip
│   ├── agent.yaml                   # Root agent definition & tool registry
│   ├── configs/
│   │   └── sampling.yaml            # Temperature, top_p, stop tokens
│   ├── prompts/
│   │   ├── system.md                # Master prompt (rules, tool syntax, guardrails)
│   │   ├── locate_bug.md            # Code graph caller/callee traversal guide
│   │   └── verify_patch.md          # Test validation & diff generation guide
│   ├── sub_agents/                  # Multi-agent role delegation
│   │   ├── explorer.yaml            # Locates culprit files via code graph
│   │   ├── coder.yaml               # Performs surgical multi-line edits
│   │   └── verifier.yaml            # Runs test suite & verifies bug fix
│   └── adapters/                    # Optional PEFT/LoRA weight checkpoints
├── scripts/
│   ├── package_submission.py        # Validates schema & builds submission.zip
│   ├── mock_local_eval.py           # Offline evaluation runner with swegemma
│   └── setup_env.sh                 # Environment setup script
├── notebooks/                       # Kaggle experimentation notebooks
└── requirements.txt                 # Local development requirements
```

---

## 🚀 Quick Start

### 1. Environment Setup
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Validate & Build Submission Zip
Before uploading to Kaggle, validate that your YAML configs and prompts are intact:
```bash
python scripts/package_submission.py
```
This generates `submission.zip` in the project root.

### 3. Run Local Offline Evaluation
To test your agent against local tasks before submitting:
```bash
python scripts/mock_local_eval.py --tasks-file tasks.jsonl --max-tasks 3
```

---

## 🔑 Key Invariants & Competition Rules
1. **Offline Only**: Internet access is disabled during Kaggle evaluation. Models are served via local vLLM on port `8000`.
2. **Declarative Architecture**: No arbitrary Python entrypoints (`agent.py`). Everything must be declared in `agent.yaml` using closed host registries (`ToolRegistry`, `ModelRegistry`).
3. **Graph-First Code Navigation**: Leverage `get_code_neighbors` and `search_similar_code` to navigate codebase dependencies instead of flooding context with raw file reads.
4. **Anchor-Enforced Surgical Edits**: Multi-line edits must preserve syntax integrity; test suite verification is required prior to calling `submit_patch`.
