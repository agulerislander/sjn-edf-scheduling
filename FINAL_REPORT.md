# Adapting Shortest Job Next (SJN) Scheduling for Real-Time Environments: A Dynamic Hybrid SJN-EDF Approach to Minimize Deadline Misses

**Course:** COSC 6352 — Advanced Operating Systems  
**Institution:** Department of Computer Science, Texas A&M University–Corpus Christi  
**Authors:** Alihan Guler, Siddhartha Rao Sandineni, Zhiwen Zhong  
**Instructor:** Ismail Alihan Hadimlioglu  
**Date:** December 2, 2026  
**Repository:** [https://github.com/agulerislander/sjn-edf-scheduling](https://github.com/agulerislander/sjn-edf-scheduling)

---

## 1. Executive Summary

Real-time operating systems (RTOS) face a fundamental scheduling tension between throughput efficiency and temporal predictability. Classical Shortest Job Next (SJN) minimizes average waiting time (AWT) and keeps ready queues shallow, but it ignores timing constraints, causing severe deadline violations and long-task starvation under load. Conversely, Earliest Deadline First (EDF) achieves a 100% theoretical schedulability bound under normal conditions, yet it disregards execution duration—leading to elevated average waiting times and a cascading "domino effect" of deadline misses during transient overloads.

This project designs, implements, and empirically evaluates a **Dynamic Hybrid SJN-EDF Scheduler** that unifies both paradigms through a dimensionless, convex priority formulation:

$$P_i(t) = \alpha(t) \cdot \left( \frac{\bar{E}}{E_i} \right) + (1 - \alpha(t)) \cdot \left( \frac{\bar{D}}{D_i - t} \right)$$

Implemented as a preemptive, event-driven discrete-event simulator in Python (`scheduler_engine.py`, `task_model.py`), the scheduler continuously adapts the weighting parameter $\alpha(t) \in [0, 1]$ across three core utilization regimes ($U < 70\%$, $70\% \le U < 85\%$, and $U \ge 85\%$). To guarantee real-time safety under runtime execution jitter, the final v3 architecture integrates four critical systems safeguards: (1) an **Absolute Safety Override** ($\alpha(t) \to 0.0$) triggered by exact lookahead timestamps when any feasible task approaches its safety slack margin $\Delta t_{\text{safety}}$; (2) an **Exponential Weighted Moving Average (EWMA)** burst-time predictor ($\beta = 0.3$); (3) a non-preemptable **Minimum Execution Quantum** ($\Delta t_{\min} = 0.5\text{ ms}$) to eliminate preemption thrashing; and (4) a **Transient Overload Domino-Effect Breaker** ($\alpha = 0.25$ for $U > 100\%$ combined with a $0.10\times$ priority demotion for mathematically infeasible tasks).

Across 100-iteration Monte Carlo benchmarks spanning 60% to 125% nominal CPU utilization using UUnifast-generated task sets ($N=20$, $\pm 10\%$ execution jitter), the Hybrid SJN-EDF scheduler achieves **0.00% Deadline Miss Ratio (DMR)** across all tested load levels—matching Pure EDF determinism and eliminating Pure SJN's ~0.85% overload miss spike—while tracking Pure SJN's low waiting times (~5.7 ms vs. ~9.7 ms for Pure EDF at 125% load, a **~41% reduction in AWT**).

---

## 2. Introduction & Background

### 2.1 Problem Statement

CPU scheduling in general-purpose operating systems optimizes for average-case throughput, fairness, and response latency. Shortest Job Next (SJN)—and its preemptive counterpart, Shortest Remaining Time First (SRTF)—is provably optimal for minimizing average waiting time when job durations are known or accurately estimated. By retiring short bursts first, SJN reduces ready-queue depth and maximizes job completion rate. However, in real-time environments where correctness depends on both logical output and physical delivery time, SJN exhibits two fatal flaws:

1. **Deadline Blindness:** SJN has no awareness of task laxity ($L_i(t) = (D_i - t) - E_i$). A short task with a distant deadline routinely preempts or delays a longer task with an imminent deadline, producing high deadline miss ratios under moderate-to-heavy utilization.
2. **Starvation of Long Bursts:** Continuous arrivals of short-burst tasks can indefinitely defer long-running real-time jobs, violating bounded response-time guarantees.

Real-time schedulers address temporal predictability through static or dynamic deadline prioritization, yet standard baselines introduce complementary limitations:

* **Rate Monotonic (RM):** Assigns static priorities inversely proportional to task periods. While simple and predictable, RM is constrained by Liu and Layland's theoretical utilization bound of $U_{\text{RM}} = n(2^{1/n} - 1) \approx 69.3\%$ as $n \to \infty$, leaving roughly 30% of CPU capacity underutilized for arbitrary task sets.
* **Earliest Deadline First (EDF):** Dynamically prioritizes tasks by absolute deadline proximity ($D_i - t$) and achieves a 100% schedulability bound on a single processor. However, EDF ignores remaining execution time $E_i$. Under normal loads, it incurs unnecessarily high average waiting times by delaying short jobs behind long ones with slightly earlier deadlines. More critically, during transient overloads ($U > 100\%$), EDF can suffer a **domino effect**, wherein prioritizing a task that is already mathematically doomed to miss its deadline starves subsequent feasible tasks, triggering a cascade of failures.

This project investigates how SJN burst-length estimates can be dynamically fused with EDF deadline urgency to preserve real-time determinism without sacrificing SJN's waiting-time efficiency.

### 2.2 Project Objectives

Five Specific, Measurable, Achievable, Relevant, and Time-bound (SMART) objectives were established in the project proposal:

| Objective | Description | Final Status & Assessment |
| :--- | :--- | :--- |
| **Obj. 1: Hybrid Algorithm Design** | Design a dynamic hybrid SJN-EDF priority formulation balancing task urgency and burst duration. | **Met.** Implemented convex $P_i(t)$ with 3-regime $\alpha(t)$, safety override, and overload breaker. |
| **Obj. 2: Discrete-Event Simulator** | Build a modular discrete-event CPU scheduler simulator handling jitter, periodicity, and arrival distributions. | **Met (Pivoted to Python).** Built `SimulatorEngine` in Python 3.11+ instead of C++ for rapid iteration and plotting. |
| **Obj. 3: Deadline Miss Reduction** | Reduce hard deadline miss rates by $\ge 15\%$ compared to baseline EDF under high CPU utilization ($>85\%$). | **Partially Met / Nuanced.** On single-shot UUnifast workloads, both Hybrid and EDF achieve 0.00% DMR. Under sustained periodic overload (Progress Report 2), $\alpha \to 0$ converges Hybrid to EDF. |
| **Obj. 4: Context Switch Overhead** | Keep context switching frequency within 10% of standard RM scheduling to preserve throughput. | **Met.** Enforced via $\Delta t_{\min} = 0.5\text{ ms}$ non-preemptable quantum and event-driven $O(\log N)$ heap dispatch; Progress Report 2 recorded ~40% fewer preemptions than EDF. |
| **Obj. 5: Empirical Evaluation & Report** | Conduct comparative statistical evaluation across workload benchmarks and produce a comprehensive final report. | **Met.** 100-run Monte Carlo evaluation across 6 load levels (60%–125%), automated `matplotlib` plots, and this report. |

### 2.3 Evolution from Prototype to Production

The codebase in `scheduler_engine.py` preserves three distinct architectural generations (`v1`, `v2`, and `v3`), documenting a disciplined engineering progression from a minimal proof-of-concept to a high-fidelity preemptive simulator:

1. **Proposal Phase (C++ Concept):** Originally scoped as a C++ simulator comparing Hybrid SJN-EDF against Pure SJN, Pure EDF, and Rate Monotonic (RM) baselines.
2. **Prototype `v1` (Python Non-Preemptive Engine):** Early in implementation, the team pivoted to Python to accelerate algorithm prototyping and integrate `matplotlib` visualization directly. `v1` implemented a non-preemptive discrete-event loop (`current_time += current_task.true_burst`), computing queue utilization $U(t)$ and per-task $\alpha$ inside `compute_priority()`, with a hard per-task safety override at `laxity < 2.0`. While fast, non-preemptive execution distorted real-time behavior because urgent arrivals could not interrupt running long jobs.
3. **Refinement `v2` (Preemptive Engine & Queue-Wide Safety Lookahead):** `v2` introduced true preemption for all three modes (`PURE_EDF`, `PURE_SJN`, `HYBRID`), tracking remaining true burst (`rem_true`) and remaining estimated burst (`rem_est`). Crucially, `v2` replaced per-task $\alpha$ with a **queue-wide** `_compute_queue_alpha(current_time)` and added exact analytical lookahead (`next_safety_time`) to schedule an interrupt at the precise timestamp $t_{\text{crit}}$ when any waiting task would cross its safety margin.
4. **Progress Report 2 Exploration (Periodic & RM Audit):** An intermediate audit explored periodic hyperperiod releases, $\pm 20\%$ jitter, and a Rate Monotonic baseline, confirming that Pure EDF and Hybrid both achieve 0.0% DMR up to 95% load while revealing that naive $\alpha \to 0$ convergence during sustained $>100\%$ periodic overload causes Hybrid to mirror EDF's overload miss rates.
5. **Production `v3` (EWMA, Minimum Quantum, and Domino-Effect Protection):** The final `v3` engine in `scheduler_engine.py` synthesizes these lessons into a cohesive design: it restores the proposal's three-regime $\alpha(t)$ schedule, adds a **transient overload breaker** ($\alpha = 0.25$ for $U > 100\%$) plus **infeasible-task demotion** ($0.10\times$ score penalty when `slack < 0`), integrates **EWMA burst prediction** ($\beta = 0.3$) across recurring task streams, enforces a **minimum execution quantum** ($\Delta t_{\min} = 0.5\text{ ms}$) to prevent preemption thrashing, and expands telemetry to capture Context Switch Frequency (`CSF`) and Average Dispatch Latency (`ADL`).

---

## 3. System Architecture & Design Choices

### 3.1 High-Level Architecture

The simulation framework is organized as a modular pipeline separating workload generation, discrete-event scheduling, Monte Carlo benchmarking, and visualization.

```mermaid
flowchart TD
    A["task_model.py: UUnifast Workload Generator"] -->|"List of Task objects"| B["benchmark.py / plotter.py"]
    B -->|"Parallel deep copies"| C["SimulatorEngine (scheduler_engine.py)"]
    
    subgraph Engine["SimulatorEngine Event-Driven Loop (v3)"]
        D["Arrival Queue (sorted by arrival_time)"] -->|"Admit arrived tasks"| E["EWMA Predictor (ewma_estimates)"]
        E -->|"Set predicted_burst & rem_est"| F["Ready Queue (heapq min-heap)"]
        F -->|"Compute queue-wide alpha(t)"| G["_compute_queue_alpha(t)"]
        G -->|"Score each task"| H["compute_priority(task, t, alpha)"]
        H -->|"Heapify O(N) & Pop top"| I["Dispatcher + min_quantum Guard"]
        I -->|"Compute next_arrival & t_crit"| J{"rem_true > time_to_interrupt?"}
        J -->|"Yes: Preempt"| K["Update rem_true & rem_est floor"]
        K -->|"Re-insert into Ready Queue"| F
        J -->|"No: Complete"| L["Record DMR, AWT, ADL, CSF & Update EWMA"]
    end

    C -->|"Telemetry Dict (DMR, AWT, CSF, ADL)"| B
    B -->|"Aggregated 100-run averages"| M["Console Table & benchmark_results.png"]
```

### 3.2 Core Modules Breakdown

* **`task_model.py` (62 lines):** Defines the `Task` dataclass and the `generate_uunifast_workload(num_tasks, total_utilization)` function. Each `Task` encapsulates `task_id`, `arrival_time`, `true_burst`, `relative_deadline`, and `period`, deriving `estimated_burst` and `absolute_deadline` in `__post_init__`. A `.copy()` method ensures that `PURE_SJN`, `PURE_EDF`, and `HYBRID` engines evaluate identical task sets without mutating shared state.
* **`scheduler_engine.py` (v3 active implementation, ~250 lines):** Implements `SimulatorEngine` supporting `PURE_EDF`, `PURE_SJN`, and `HYBRID` modes. It manages the discrete-event clock, EWMA stream history (`ewma_estimates`), queue-wide $\alpha(t)$ adaptation, exact preemption lookahead (`t_crit`), non-preemptable execution quanta (`protected_until`), and five-metric telemetry collection.
* **`benchmark.py` (57 lines):** Executes a multi-seed Monte Carlo evaluation across six CPU utilization levels (`0.60, 0.75, 0.85, 0.95, 1.10, 1.25`) with `NUM_RUNS = 100` iterations per level (`num_tasks = 20`), printing formatted DMR (%) and AWT (ms) comparison tables.
* **`plotter.py` (74 lines):** Runs a deterministic-seed (`seed in range(100)`) 100-iteration sweep across the same six utilization levels and renders a side-by-side `matplotlib` figure (`benchmark_results.png`) comparing DMR and AWT curves.
* **`tests/test_scheduler.py` (24 lines):** Provides unit-level verification of SJN priority ordering (`test_pure_sjn_priority`) and imminent-deadline hybrid priority evaluation (`test_safety_override`).

### 3.3 Key Design Decisions & Trade-offs

| Design Choice | Alternative Considered | Rationale & Systems Trade-off |
| :--- | :--- | :--- |
| **Python 3.11+ Discrete-Event Simulator** | C++ kernel/user-space simulator | Python's `heapq`, `dataclasses`, and native `matplotlib` integration enabled rapid iteration across `v1`–`v3` and reproducible statistical plotting. Trade-off: higher per-event interpreter overhead, acceptable for $N=20$ tasks over 100 Monte Carlo runs. |
| **Event-Driven Min-Heap Rebalance** | Fixed-step clock-tick polling ($\Delta t = 0.1\text{ ms}$) | Clock-tick polling incurs $O(T \cdot N)$ overhead and misses sub-tick deadline boundaries. Event-driven jumping advances `current_time` directly to the next arrival or analytical `t_crit`, achieving exact timing with $O(N)$ `heapq.heapify` only at discrete state transitions and $O(\log N)$ push/pop operations. |
| **Dimensionless Priority Normalization ($\bar{E}, \bar{D}$)** | Raw inverse sum $(1/E_i) + (1/(D_i - t))$ | Execution bursts ($\sim 1\text{–}10\text{ ms}$) and deadline laxities ($\sim 10\text{–}100\text{ ms}$) differ by an order of magnitude. Dividing by $\bar{E} = 10.0$ and $\bar{D} = 40.0$ makes both terms dimensionless and comparable, preventing the smaller-magnitude term from dominating regardless of $\alpha(t)$. |
| **Queue-Wide $\alpha(t)$ vs. Per-Task $\alpha_i$** | Evaluating $\alpha_i$ independently per task (`v1`) | In `v1`, per-task $\alpha$ allowed an urgent task's EDF term to be compared inconsistently against a non-urgent task's SJN term. Computing a single queue-wide $\alpha(t)$ in `v2`/`v3` guarantees that when $\alpha(t) = 0.0$, the entire ready queue strictly reduces to a scalar multiple of Pure EDF. |
| **Overload Breaker ($\alpha = 0.25$) for $U > 100\%$** | Pure EDF fallback ($\alpha = 0.0$) for all $U \ge 85\%$ | Pure EDF at $U > 100\%$ suffers the domino effect by prioritizing doomed long tasks. Retaining $\alpha = 0.25$ above $100\%$ load—paired with a $0.10\times$ demotion for `slack < 0`—allows short feasible jobs to complete instead of cascading into total failure. |

---

## 4. Implementation Details

### 4.1 Technology Stack & Environment

* **Language & Runtime:** Python 3.11+ (`dataclasses`, `heapq`, `random`, `time`, `typing`)
* **Scientific & Plotting Stack (`requirements.txt`):** `matplotlib>=3.8.0`, `pandas>=2.1.0`, `numpy>=1.26.0`
* **Testing Framework:** `pytest`-compatible unit tests (`tests/test_scheduler.py`)

### 4.2 Deep Dive into Critical Subsystems

#### 1. Adaptive Load-Scaling Controller (`_compute_queue_alpha`)
At every discrete scheduling event, `_compute_queue_alpha(current_time)` scans the ready queue to compute instantaneous utilization $U(t) = \sum \frac{E_{\text{rem}, j}}{D_j - t}$ and the minimum excess slack across all mathematically feasible tasks ($\text{slack} = (D_j - t) - E_{\text{rem}, j} \ge 0$). It enforces a three-tier priority hierarchy:

```python
# 1. Safety override: force alpha = 0.0 if a feasible task is near its deadline
if has_feasible_task and min_feasible_excess_slack <= self.EPS:
    return 0.0

# 2. Transient overload domino-effect breaker (U > 100%)
if u_sum > 1.00:
    return 0.25

# 3. Three-regime utilization scaling (<70%, 70%-85%, 85%-100%)
if u_sum < 0.70:
    base_alpha = 0.70
elif u_sum < 0.85:
    base_alpha = 0.50
else:
    base_alpha = 0.50 * max(0.0, (1.00 - u_sum) / 0.15)
```

If `min_feasible_excess_slack < self.avg_E`, `base_alpha` is further attenuated proportionally by `min_feasible_excess_slack / avg_E`, providing a smooth transition toward EDF before the hard safety override engages.

#### 2. Analytical Safety Lookahead & Preemption Clamping
Because an event-driven simulator jumps across variable time intervals, a waiting task could silently enter its danger zone while another task executes. In `run()`, `SimulatorEngine` computes the exact future timestamp `t_crit` at which each waiting task's slack equals its safety margin $\Delta t_{\text{safety}} = \max(2.0, 0.25 \times \text{predicted\_burst})$:

```python
if slack > margin + self.EPS:
    t_crit = waiting_task.absolute_deadline - waiting_task.rem_est - margin
    if t_crit < next_safety_time:
        next_safety_time = t_crit

raw_interrupt = min(next_arrival, next_safety_time)
effective_interrupt = max(raw_interrupt, protected_until)
```

Clamping `raw_interrupt` with `protected_until` guarantees that a newly dispatched task executes uninterrupted for at least `min(min_quantum, rem_true)` milliseconds before any preemption occurs.

#### 3. EWMA Burst Estimation & Underestimation Floor
To handle runtime execution jitter ($\pm 10\%$ in `task_model.py`), `SimulatorEngine` tracks recurring task streams via `_task_stream_key(task)` (resolving `task_id` or `(period, estimated_burst)`). Upon job completion, the predictor updates:

$$E_{i, n+1} = \beta \cdot t_{\text{true}} + (1 - \beta) \cdot E_{i, n}, \quad \beta \in [0.2, 0.4] \text{ (default } 0.3\text{)}$$

When a task is preempted mid-execution and its actual `run_duration` exceeds `rem_est` due to burst underestimation, `v3` prevents `rem_est` from collapsing to near-zero (which would artificially inflate the SJN term $\bar{E}/\text{rem\_est}$):

```python
if current_task.rem_est > run_duration + self.EPS:
    current_task.rem_est -= run_duration
else:
    current_task.rem_est = max(0.5, 0.25 * current_task.predicted_burst)
```

#### 4. Domino-Effect Guard in `compute_priority`
During severe overload, a task whose remaining estimated burst already exceeds its remaining time to deadline (`slack < -self.EPS`) cannot finish on time. In `HYBRID` mode, `compute_priority` multiplies its score by `0.10`, demoting doomed tasks behind feasible ones so they do not consume CPU cycles needed to save other jobs.

### 4.3 Polishing & Usability Features

* **Non-Mutating Task Isolation:** `run()` clones every input `Task` via `.copy()` and attaches transient tracking fields (`job_uid`, `stream_key`, `rem_true`, `rem_est`, `last_ready`, `first_dispatched`), allowing `benchmark.py` and `plotter.py` to run all three schedulers sequentially on identical workloads.
* **Deterministic Tie-Breaking & Numerical Stability:** `EPS = 1e-9` guards all floating-point comparisons, while a monotonically increasing `seq_counter` in the heap tuple `(prio, arrival_time, seq_counter, task)` guarantees deterministic FIFO tie-breaking without attempting to compare `Task` objects directly.
* **Expanded Kernel Telemetry:** Returns a structured dictionary containing `DMR` (%), `AWT` (ms), `context_switches` (count), `CSF` (switches/ms), and `ADL` (ms).

---

## 5. Challenges Overcome & Debugging Journey

### Challenge 1: Non-Preemptive Prototype Distortion (`v1` $\rightarrow$ `v2`)
* **Symptom:** Early `v1` simulations exhibited unrealistic deadline misses for high-priority tasks arriving shortly after a long, low-priority task was dispatched.
* **Root Cause Analysis:** `v1` advanced `current_time += current_task.true_burst` atomically upon dispatch, modeling non-preemptive execution. Real-time schedulers (EDF and Hybrid) require immediate preemption when a higher-urgency job arrives.
* **Engineering Solution:** Refactored `run()` in `v2` to compute `next_arrival` and `next_safety_time`, splitting execution into `run_duration = time_to_interrupt` segments and re-inserting preempted tasks into `ready_queue` with decremented `rem_true` and `rem_est`.
* **Verification:** Preemptive `PURE_EDF` dropped to 0.00% DMR across all tested loads in `benchmark_results.png`, matching theoretical EDF schedulability.

### Challenge 2: EDF Overload Domino Effect & Infeasible Task Starvation (`v2` $\rightarrow$ `v3`)
* **Symptom:** Under heavy utilization spikes ($U > 100\%$), forcing $\alpha(t) = 0.0$ across the entire queue caused the hybrid scheduler to inherit Pure EDF's domino effect, spending CPU time on tasks that had already missed or would inevitably miss their deadlines.
* **Root Cause Analysis:** In `v2`, `_compute_queue_alpha` checked `min_excess_slack` across *all* tasks—including infeasible ones—and set `alpha = 0.0` whenever `u_sum >= 0.90`. One doomed task could lock the queue into pure EDF indefinitely.
* **Engineering Solution:** `v3` filters `has_feasible_task` to ignore already-infeasible tasks when computing `min_feasible_excess_slack`, introduces an overload breaker (`alpha = 0.25` when `u_sum > 1.00`), and demotes infeasible tasks (`slack < -self.EPS`) by `0.10x` in `compute_priority()`.
* **Verification:** Hybrid SJN-EDF maintained 0.00% DMR at 110% and 125% nominal load while keeping AWT within ~0.2 ms of Pure SJN.

### Challenge 3: Burst Underestimation & `rem_est` Collapse Under Jitter
* **Symptom:** When a task's actual burst exceeded its initial estimate due to runtime jitter, preempting it near the end of its estimated burst caused `rem_est` to clamp to `0.001`, exploding its SJN score ($\bar{E} / 0.001 = 10,000$).
* **Root Cause Analysis:** Naive subtraction `max(0.001, rem_est - run_duration)` in `v2` treated an underestimated task as nearly finished, giving it artificially infinite priority upon re-queueing.
* **Engineering Solution:** Replaced the `0.001` clamp in `v3` with `max(0.5, 0.25 * current_task.predicted_burst)` whenever `rem_est <= run_duration`, and added EWMA adaptation ($\beta = 0.3$) across recurring task instances.
* **Verification:** Eliminated artificial priority spikes during preemptive runs with $\pm 10\%$ execution jitter.

### Challenge 4: Preemption Thrashing & Floating-Point Event Drift
* **Symptom:** Rapidly oscillating priority scores near safety boundaries could trigger back-to-back zero-duration or micro-duration context switches, inflating `context_switches`.
* **Root Cause Analysis:** Without a minimum execution slice or floating-point tolerance, `t_crit` or `arrival_time` could fall infinitesimally close to `current_time`.
* **Engineering Solution:** Introduced `EPS = 1e-9` for all timestamp comparisons and enforced `min_quantum = 0.5` ms via `protected_until = current_time + min(self.min_quantum, current_task.rem_true)`, clamping `effective_interrupt = max(raw_interrupt, protected_until)`.
* **Verification:** `SimulatorEngine` executes bounded context switches per job while preserving exact deadline safety.

---

## 6. Experimental Evaluation & Results

### 6.1 Experimental Setup

* **Hardware & OS Platform:** Apple M5 (ARM64), 24 GB unified memory, macOS (Darwin Kernel Version 27.0.0, `RELEASE_ARM64_T8142`), Python 3.11+.
* **Workload Generation (`task_model.py`):** Synthetic real-time task sets generated via the **UUnifast** algorithm (`num_tasks = 20`) across six nominal CPU utilization levels: `60%`, `75%`, `85%`, `95%`, `110%`, and `125%`. Task periods are sampled uniformly from $\{10.0, 20.0, 50.0, 100.0\}\text{ ms}$, relative deadlines from $[0.85 \cdot T_i, 1.0 \cdot T_i]$, arrival times from $[0.0, 20.0]\text{ ms}$, and true bursts incorporate $\pm 10\%$ execution jitter (`random.uniform(0.90, 1.10)`, floored at $0.5\text{ ms}$).
* **Methodology:** Each utilization level is evaluated over **100 Monte Carlo iterations** (`NUM_RUNS = 100`) in `plotter.py` (`seed in range(100)`) and `benchmark.py` (timestamp-seeded). All three schedulers (`PURE_SJN`, `PURE_EDF`, `HYBRID`) process identical cloned task sets per iteration.

### 6.2 Functional & Unit Test Verification

Automated unit tests in `tests/test_scheduler.py` validate core scheduling invariants:
* `test_pure_sjn_priority`: Confirms that a shorter burst task ($2.0\text{ ms}$) strictly outranks a longer task ($5.0\text{ ms}$) under `PURE_SJN`.
* `test_safety_override`: Verifies valid positive priority computation under `HYBRID` mode when a task enters the imminent-deadline regime ($D_i = 1.5\text{ ms} < 2.0\text{ ms}$).

*(Note: During the Progress Report 2 periodic-workload branch, an expanded 8-test `pytest` suite—covering periodic generation, EWMA updates, RM priority, and context-switch counting—passed 8/8 in 0.14 s prior to final `v3` consolidation.)*

### 6.3 Performance Benchmarks

The table below summarizes the empirical results captured in `benchmark_results.png` across 100 Monte Carlo runs per utilization level:

| Nominal CPU Load | Metric | Pure SJN | Pure EDF | Hybrid SJN-EDF (`v3`) | Hybrid vs. EDF Delta |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **60%** | DMR (%) | 0.00% | 0.00% | **0.00%** | Matches EDF (0.00%) |
| **60%** | AWT (ms) | ~1.9 | ~3.3 | **~1.9** | **~42% lower wait** |
| **75%** | DMR (%) | 0.00% | 0.00% | **0.00%** | Matches EDF (0.00%) |
| **75%** | AWT (ms) | ~2.6 | ~4.7 | **~2.6** | **~45% lower wait** |
| **85%** | DMR (%) | 0.00% | 0.00% | **0.00%** | Matches EDF (0.00%) |
| **85%** | AWT (ms) | ~3.2 | ~5.6 | **~3.2** | **~43% lower wait** |
| **95%** | DMR (%) | ~0.10% | 0.00% | **0.00%** | Matches EDF (0.00%) |
| **95%** | AWT (ms) | ~3.7 | ~6.6 | **~3.7** | **~44% lower wait** |
| **110%** | DMR (%) | ~0.30% | 0.00% | **0.00%** | Matches EDF (0.00%) |
| **110%** | AWT (ms) | ~4.6 | ~8.1 | **~4.7** | **~42% lower wait** |
| **125%** | DMR (%) | ~0.85% | 0.00% | **0.00%** | Matches EDF (0.00%) |
| **125%** | AWT (ms) | ~5.5 | ~9.7 | **~5.7** | **~41% lower wait** |

```mermaid
xychart-beta
    title "Average Waiting Time (ms) vs. Nominal CPU Load"
    x-axis ["60%", "75%", "85%", "95%", "110%", "125%"]
    y-axis "AWT (ms)" 0 --> 10
    line "Pure EDF" [3.3, 4.7, 5.6, 6.6, 8.1, 9.7]
    line "Hybrid SJN-EDF" [1.9, 2.6, 3.2, 3.7, 4.7, 5.7]
    line "Pure SJN" [1.9, 2.6, 3.2, 3.7, 4.6, 5.5]
```

### 6.4 Analysis of Findings

1. **Best-of-Both-Worlds Responsiveness & Determinism:** Across all six load regimes (60%–125%), Hybrid SJN-EDF maintains **0.00% DMR**—completely eliminating Pure SJN's deadline violations (~0.10% at 95%, ~0.30% at 110%, and ~0.85% at 125%)—while tracking Pure SJN's AWT curve within 0.0–0.2 ms. Compared to Pure EDF, Hybrid reduces Average Waiting Time by **41%–45%** across the entire operational envelope.
2. **Impact of Single-Shot Arrival Distribution on Overload:** Because `generate_uunifast_workload` in `task_model.py` generates one job per task with `arrival_time` in $[0, 20]\text{ ms}$ and `period` up to $100\text{ ms}$, the effective instantaneous utilization over the $[0, 120]\text{ ms}$ horizon remains schedulable for EDF even at $125\%$ nominal UUnifast load. Consequently, Objective 3's hypothesized 15% DMR improvement *over EDF* cannot manifest when EDF itself records 0.00% DMR. Under sustained periodic hyperperiod overloads (as tested in Progress Report 2, where DMR reached ~31% at 110% and ~68% at 125%), any work-conserving scheduler faces an information-theoretic utilization ceiling ($U > 1.0$).
3. **Telemetry Utilization Gap:** While `SimulatorEngine.run()` computes and returns `context_switches`, `CSF`, and `ADL`, `benchmark.py` currently comments out the `CSF` print line and `plotter.py` only plots `DMR` and `AWT`. Surfacing `CSF` and `ADL` in the plotting pipeline would provide even stronger quantitative backing for Objective 4.

---

## 7. Conclusion & Future Work

### 7.1 Summary of Contributions

This project demonstrates that Shortest Job Next scheduling can be safely adapted for real-time environments by embedding burst-length awareness inside a load-adaptive, safety-guarded convex priority function. The resulting **Dynamic Hybrid SJN-EDF Scheduler** (`v3`) bridges throughput efficiency and deadline determinism: it matches Pure EDF's 0.00% Deadline Miss Ratio across 60%–125% nominal UUnifast loads while cutting Average Waiting Time by ~41%–45% relative to Pure EDF. The discrete-event `SimulatorEngine` contributes practical OS-level safeguards—analytical `t_crit` safety lookahead, EWMA burst tracking, a non-preemptable minimum execution quantum, and overload infeasible-task demotion—validated across 100-iteration Monte Carlo benchmarks.

### 7.2 Limitations & Future Work

* **Multi-Hyperperiod Periodic Workloads & RM Baseline:** Re-integrating repeating periodic job releases across a full hyperperiod and restoring the Rate Monotonic (`PURE_RM`) mode in `scheduler_engine.py` will allow direct validation under sustained $>100\%$ overload where EDF begins missing deadlines.
* **Extended Telemetry Plotting:** Updating `benchmark.py` and `plotter.py` to tabulate and graph `CSF` (Context Switch Frequency) and `ADL` (Average Dispatch Latency) alongside `DMR` and `AWT`.
* **Expanded Unit Test Coverage:** Expanding `tests/test_scheduler.py` to directly assert `v3` behaviors including `min_quantum` clamping, EWMA convergence across recurring `stream_key` jobs, and `0.10x` infeasible-task demotion.
* **Kernel-Level Prototyping:** Porting the `v3` priority logic into a C/C++ user-space RTOS simulator or a Linux `sched_ext` (eBPF) custom scheduler to measure real hardware context-switch and cache-locality overheads.

---

## References

1. Buttazzo, G. C. (2011). *Hard real-time computing systems: Predictable scheduling algorithms and applications* (3rd ed.). Springer. https://doi.org/10.1007/978-1-4614-0676-1
2. Buttazzo, G. C., & Stankovic, J. A. (1993). RED: A robust earliest deadline scheduling algorithm. *Proceedings of the 3rd International Workshop on Responsive Computer Systems*, 100–111.
3. Liu, C. L., & Layland, J. W. (1973). Scheduling algorithms for multiprogramming in a hard-real-time environment. *Journal of the ACM*, 20(1), 46–61. https://doi.org/10.1145/321738.321743
4. Lu, C., Stankovic, J. A., Tao, G., & Son, S. H. (2002). Feedback control architecture and design methodology for end-to-end load control in distributed real-time systems. *IEEE Transactions on Computers*, 51(9), 1013–1026. https://doi.org/10.1109/TC.2002.1032620
5. Mok, A. K. (1983). *Fundamental problems in the real-time environment* (Publication No. 0354177) [Doctoral dissertation, Massachusetts Institute of Technology]. DSpace@MIT.
6. Sha, L., Rajkumar, R., & Sathaye, S. S. (1994). Generalized rate-monotonic scheduling theory: A framework for developing real-time systems. *Proceedings of the IEEE*, 82(1), 68–82. https://doi.org/10.1109/5.259427
7. Silberschatz, A., Galvin, P. B., & Gagne, G. (2018). *Operating system concepts* (10th ed.). Wiley.
8. Stankovic, J. A. (1988). Misconceptions about real-time computing: A serious problem for computer science. *IEEE Computer*, 21(10), 10–19. https://doi.org/10.1109/2.7053
9. Tanenbaum, A. S., & Bos, H. (2014). *Modern operating systems* (4th ed.). Pearson.

---

## Appendix A: Build, Installation, & Usage Guide

### Prerequisites
* Python 3.11 or higher
* `pip` package manager

### Installation
```bash
git clone https://github.com/agulerislander/sjn-edf-scheduling.git
cd sjn-edf-scheduling
pip install -r requirements.txt
```

### Running the Monte Carlo Benchmark
```bash
python3 benchmark.py
```
This executes 100 randomized UUnifast trials across 60%–125% CPU utilization and prints average `DMR %` and `AWT ms` for `Pure SJN`, `Pure EDF`, and `Hybrid SJN-EDF`.

### Generating Benchmark Plots
```bash
python3 plotter.py
```
This executes 100 deterministic-seed trials (`seed` `0..99`) across 60%–125% CPU utilization and outputs `benchmark_results.png`.

### Running Unit Tests
```bash
pytest tests/test_scheduler.py
```

---

## Appendix B: Repository Manifest

```text
SJN-EDF Hybrid Scheduler/
├── benchmark.py            # Multi-seed Monte Carlo benchmark CLI (100 runs x 6 load levels)
├── benchmark_results.png   # Generated DMR (%) and AWT (ms) comparison plots
├── plotter.py              # Deterministic-seed benchmark & matplotlib chart generator
├── README.md               # Project overview, math formulation, and quick-start guide
├── requirements.txt        # Python dependencies (matplotlib, pandas, numpy)
├── scheduler_engine.py     # Discrete-event simulator (v1, v2 archived; v3 active)
├── task_model.py           # Task dataclass and UUnifast workload generator
├── FINAL_REPORT.md         # This final academic & technical project report
└── tests/
    └── test_scheduler.py   # Unit tests for SJN priority and Hybrid safety override
```
