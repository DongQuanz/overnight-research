<div align="center">

<a href="https://github.com/DongQuanz/overnight-research">
  <img src="assets/banner.svg" alt="overnight-research — Autonomous overnight research harness for Claude Code" width="100%" />
</a>

<br /><br />

[![License: MIT](https://img.shields.io/badge/License-MIT-0F172A?style=flat-square&logo=opensourceinitiative&logoColor=white)](LICENSE)
[![Python 3.10+ stdlib](https://img.shields.io/badge/Python-3.10%2B%20stdlib-1E3A5F?style=flat-square&logo=python&logoColor=white)](scripts/quota.py)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-14532D?style=flat-square)](#requirements)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-Claude%20Code-4338CA?style=flat-square)](SKILL.md)

<p>
  <strong>English</strong> &nbsp;·&nbsp; <a href="README.vi.md">Tiếng Việt</a>
</p>

<p>
  <a href="#why-overnight-research">Why this harness</a> &nbsp;·&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;·&nbsp;
  <a href="#installation">Installation</a> &nbsp;·&nbsp;
  <a href="#quickstart">Quickstart</a> &nbsp;·&nbsp;
  <a href="#cli-reference">CLI Reference</a>
</p>

</div>

---

**`overnight-research`** is an autonomous research skill and zero-dependency Python/Bash harness for running disciplined, long-horizon investigation sessions while you sleep.

Instead of burning your morning quota, stalling on blocking prompts, or waking up to unverified claims, it enforces a strict operating loop: **measure real 5-hour / 7-day subscription limits, sleep and auto-wake on reset, run CPU experiments in parallel with deep reasoning, pre-register every prediction before viewing results, and leave a decision-ready `MORNING_REPORT.md` by your stop time.**

---

## Why `overnight-research`?

Unattended overnight agent runs usually fail in four predictable ways. This skill encodes hard mechanical guards for all four:

| Failure Mode | Naive Overnight Prompt | `overnight-research` |
|---|---|---|
| **Stalls at midnight** | Calls a blocking question tool while you are asleep, wasting the entire night | Asks 3 startup questions (stop time, final-window cap, Kaggle GPU permission) as **non-blocking text** and proceeds immediately with safe defaults |
| **Burns your morning quota** | Exhausts the 5-hour window right before you wake up, leaving you locked out at 08:00 | **`quota.py`** tracks real `five_hour` & `seven_day` utilization via official `rate_limit_event`, sleeps at `< 7%`, auto-wakes after reset, and caps the final window at `max(50%, linear)` |
| **Unwanted GPU spend / baseline edits** | Accidentally pushes GPU kernels or modifies upstream experiment directories | **`kaggle_push_cpu.sh`** rejects any GPU/TPU/public metadata; all session artifacts live isolated inside `overnight/<YYYY-MM-DD>/` |
| **Unreliable morning conclusions** | Post-hoc cherry-picking on test splits, no uncertainty bars, lost state on restart | Mandatory **`PREDICTIONS.md`** (timestamped before runs), calibrated CPU proxies, **`CHECKPOINT.md`** crash recovery, and structured **`MORNING_REPORT.md`** |

---

## How it works

### Quota Governor State Machine (`scripts/quota.py`)

```mermaid
stateDiagram-v2
    [*] --> CONTINUE : Start session & heartbeat
    CONTINUE --> SLEEP : Non-final 5h window < 7% left\n(or 7d < 7% & resets before stop)
    SLEEP --> CONTINUE : Auto-wake cron\n(resets_at + 3 min)
    CONTINUE --> WRAP_UP : < 25 min to stop\nor final window hits cap - 4%
    WRAP_UP --> STOP : Write MORNING_REPORT.md\n& delete session crons
    SLEEP --> STOP : Wake time passes stop time
    STOP --> [*]
```

### Four core subsystems

1. **Official Quota Metering (`scripts/quota.py` + `scripts/statusline_usage.py`)**
   - Never reads `~/.claude/.credentials.json`, never calls undocumented OAuth endpoints, and never guesses percentages from token counts.
   - Reads official `rate_limit_event` utilization (`five_hour` and `seven_day` + `resetsAt`) either from the live terminal status line (`~/.claude/usage/latest.json`) or a tiny Haiku probe (`~0.01%` quota, cached for 10 minutes).
2. **Hardware-Aware Compute Routing (`scripts/machine_check.sh` + `scripts/runq.py`)**
   - Evaluates CPU threads, total/available RAM, and 1-minute load to output a `STRONG` or `WEAK` verdict.
   - On `STRONG` machines, runs all CPU experiments locally via `runq.py` — a live-reloading worker pool with atomic `.claimed` locks, automatic `DONE` / `result.json` skip-on-resume, and thread pinning (`OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS`).
   - On `WEAK` machines only, allows CPU-only Kaggle offloading guarded by `kaggle_slots.sh` and `kaggle_push_cpu.sh` (which hard-rejects `enable_gpu`, `enable_tpu`, accelerator `machine_shape`, or `is_private: false`).
3. **Zero Idle Waiting**
   - Never burns a turn just polling or sleeping on a background job. While `runq.py` executes experiments, the agent performs high-leverage reasoning: mathematical derivations, competing hypotheses in `THEORY.md`, model-free diagnostics, error slicing, and next-experiment design.
4. **Crash-Proof Workspace & Scientific Discipline**
   - Every session is isolated in `overnight/<YYYY-MM-DD>/` with four structured templates (`CHECKPOINT.md`, `PREDICTIONS.md`, `THEORY.md`, `MORNING_REPORT.md`) plus per-project memory in `.claude/overnight-context.md`.

---

## Requirements

- **Python** `3.10+` *(standard library only — zero `pip` packages required)*
- **Linux / macOS** with `bash` (`nproc`, `lscpu`, `/proc/meminfo` used by `machine_check.sh`)
- **Claude Code CLI** (`claude` on `PATH`, or `CLAUDE_BIN` env var) for `quota.py`
- **Optional:** `kaggle` CLI *(only needed on `WEAK` machines if offloading CPU kernels)*

---

## Installation

### Install as a Claude Code Skill (recommended)

Clone directly into `~/.claude/skills/overnight-research` so Claude Code auto-discovers it on every project:

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/DongQuanz/overnight-research.git ~/.claude/skills/overnight-research
```

To sync updates on another machine later:

```bash
git -C ~/.claude/skills/overnight-research pull
```

### Optional · Live Usage Status Line (eliminates periodic probes)

Copy `statusline_usage.py` into `~/.claude/usage/` so Claude Code updates `~/.claude/usage/latest.json` automatically after every turn:

```bash
mkdir -p ~/.claude/usage
cp ~/.claude/skills/overnight-research/scripts/statusline_usage.py ~/.claude/usage/statusline_usage.py
chmod +x ~/.claude/usage/statusline_usage.py
```

Add the following to `~/.claude/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 ~/.claude/usage/statusline_usage.py"
  }
}
```

---

## Quickstart

### 1. Trigger a session in Claude Code

Simply tell Claude Code in any project directory:

> *"Run an overnight research session until 08:00. Final window cap 60%. No Kaggle GPU. Focus on diagnosing why model X degrades on unseen entities."*

The agent will automatically probe quota, check hardware (`machine_check.sh`), initialize `overnight/<YYYY-MM-DD>/`, set up a session heartbeat, and run continuously until `WRAP_UP` / `STOP`.

### 2. Test the standalone utilities directly

```bash
# Check hardware verdict (STRONG vs WEAK) & recommended worker/thread split
bash ~/.claude/skills/overnight-research/scripts/machine_check.sh

# Probe current 5h/7d quota and compute verdict for an 08:00 stop time
python3 ~/.claude/skills/overnight-research/scripts/quota.py --stop 08:00

# Run a live-reloading CPU experiment queue (3 workers × 4 threads)
python3 ~/.claude/skills/overnight-research/scripts/runq.py \
  overnight/2026-12-20/queue.txt \
  --root overnight/2026-12-20 \
  --workers 3 --threads 4
```

Example `queue.txt` format (`{out}` expands to `overnight/<date>/out/runs/<run-name>`):

```text
# Lines starting with # are ignored; new lines can be appended while runq.py is running
baseline_s1  python train.py --seed 1 --out {out}
ablation_s1  python train.py --seed 1 --no-norm --out {out}
```

---

## CLI Reference & Workspace Layout

<details>
<summary><strong><code>scripts/quota.py</code> — Quota Governor & Sleep/Wake Scheduler</strong></summary>

<br />

| Flag | Default | Description |
|---|---|---|
| `--stop` | `None` | Stop time as `HH:MM` (local time) or ISO-8601 timestamp |
| `--final-budget` | `max(50%, linear)` | Max `%` allowed in the 5-hour window containing `--stop` |
| `--sleep-below` | `7.0` | Trigger `SLEEP` when remaining quota drops below this `%` |
| `--wrap-margin` | `4.0` | Trigger `WRAP_UP` this many `%` before `--final-budget` |
| `--wrap-minutes` | `25` | Trigger `WRAP_UP` this many minutes before `--stop` |
| `--wake-delay` | `3` | Minutes after `resets_at` to schedule auto-wake cron |
| `--max-age` | `600` | Reuse `~/.claude/usage/latest.json` if newer than `N` seconds |
| `--probe-only` | `False` | Only probe and print current `five_hour` / `seven_day` usage |
| `--json` | `False` | Emit machine-readable JSON output |

</details>

<details>
<summary><strong><code>scripts/runq.py</code> — Live-Reloading CPU Worker Pool</strong></summary>

<br />

| Flag | Default | Description |
|---|---|---|
| `queue` | *(required)* | Path to queue file (`<run-name> <command...>`) |
| `--root` | *(required)* | Session root directory (creates `out/runs/` and `logs/`) |
| `--workers` | `3` | Concurrent worker processes |
| `--threads` | `4` | Sets `OMP`/`MKL`/`OPENBLAS`/`NUMEXPR_NUM_THREADS` per worker |
| `--cwd` | `.` | Working directory for spawned commands |

</details>

<details>
<summary><strong><code>scripts/kaggle_slots.sh</code> &amp; <code>scripts/kaggle_push_cpu.sh</code> — CPU-Only Kaggle Guard</strong></summary>

<br />

- `bash scripts/kaggle_slots.sh [N=20] [MAX_CONCURRENT=5]` — Counts active `RUNNING`/`QUEUED` kernels and prints `FREE_SLOTS=<k>`.
- `bash scripts/kaggle_push_cpu.sh <kernel-dir> [timeout_s]` — Inspects `kernel-metadata.json` via `python3 -I` and **hard-rejects** the push if `enable_gpu=true`, `enable_tpu=true`, `machine_shape` is an accelerator, or `is_private=false`. Intentionally has no bypass flag.

</details>

<details>
<summary><strong>Repository Structure &amp; Session Templates</strong></summary>

<br />

```text
overnight-research/
├── assets/
│   ├── banner.svg                        # Repository hero banner
│   ├── CHECKPOINT.template.md            # Crash-recovery state, permissions & event log
│   ├── PREDICTIONS.template.md           # Pre-registered hypotheses & pass/fail criteria
│   ├── MORNING_REPORT.template.md        # Decision-ready morning briefing template
│   ├── overnight-context.template.md     # Per-project context (.claude/overnight-context.md)
│   └── kernel-metadata.cpu.json          # Safe private CPU-only Kaggle kernel metadata
├── scripts/
│   ├── quota.py                          # Official 5h/7d quota governor (CONTINUE/SLEEP/WRAP_UP/STOP)
│   ├── statusline_usage.py               # Live Claude Code status line usage logger
│   ├── machine_check.sh                  # Hardware profiler (STRONG vs WEAK verdict)
│   ├── runq.py                           # Atomic, resumable, live-reloading CPU worker pool
│   ├── kaggle_slots.sh                   # Active Kaggle kernel slot counter
│   └── kaggle_push_cpu.sh                # Hard CPU-only + private Kaggle push guard
├── SKILL.md                              # Complete autonomous operating protocol
├── README.md                             # English documentation (default)
├── README.vi.md                          # Vietnamese documentation
└── LICENSE
```

</details>

---

<div align="center">
  <sub>Released under the <a href="LICENSE">MIT License</a> · Built by <a href="https://github.com/DongQuanz">@DongQuanz</a></sub>
</div>
