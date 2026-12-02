# v2
import heapq
from typing import List, Tuple, Dict
from task_model import Task


class SimulatorEngine:
    EPS = 1e-9  # Floating-point tolerance for event timestamps

    def __init__(self, mode: str, avg_E: float = 10.0, avg_D: float = 40.0):
        """
        mode options:
        - 'PURE_EDF' : Preemptive EDF based on absolute deadline proximity.
        - 'PURE_SJN' : Preemptive SJN (SRTF) based on remaining estimated burst.
        - 'HYBRID'   : Preemptive dynamic alpha-weighted SJN-EDF formula.
        """
        self.mode = mode
        self.avg_E = avg_E
        self.avg_D = avg_D
        self.ready_queue: List[Tuple[float, float, int, Task]] = []
        self.missed_deadlines = 0
        self.total_completed = 0
        self.total_waiting_time = 0.0

    def _safety_margin(self, task: Task) -> float:
        # Reserve at least 2.0 ms or 25% of estimated burst to absorb estimation error
        return max(2.0, 0.25 * task.estimated_burst)

    def _compute_queue_alpha(self, current_time: float) -> float:
        if self.mode == "PURE_EDF":
            return 0.0
        if self.mode == "PURE_SJN":
            return 1.0
        if not self.ready_queue:
            return 0.80

        u_sum = 0.0
        min_excess_slack = float("inf")

        for _, _, _, t in self.ready_queue:
            time_left = max(0.001, t.absolute_deadline - current_time)
            slack = (t.absolute_deadline - current_time) - t.rem_est
            excess_slack = slack - self._safety_margin(t)

            u_sum += t.rem_true / time_left
            min_excess_slack = min(min_excess_slack, excess_slack)

        # Queue-wide safety override: if ANY task enters its danger zone,
        # switch the entire queue to alpha = 0.0 (exact Pure EDF ordering)
        if min_excess_slack <= self.EPS or u_sum >= 0.90:
            return 0.0

        # Smoothly blend from SJN-dominant (0.80) toward EDF (0.0) as load or slack tightens
        load_factor = max(0.0, 1.0 - (u_sum / 0.90))
        slack_factor = min(1.0, min_excess_slack / max(0.001, self.avg_E))
        return 0.80 * load_factor * slack_factor

    def compute_priority(
        self, task: Task, current_time: float, alpha: float = 0.5
    ) -> float:
        time_left = max(0.001, task.absolute_deadline - current_time)
        rem_est = max(0.001, getattr(task, "rem_est", task.estimated_burst))

        if self.mode == "PURE_EDF":
            return 1.0 / time_left

        elif self.mode == "PURE_SJN":
            return 1.0 / rem_est

        elif self.mode == "HYBRID":
            # When alpha == 0.0, this reduces to an exact scalar multiple of PURE_EDF
            sjn_term = self.avg_E / rem_est
            edf_term = self.avg_D / time_left
            return (alpha * sjn_term) + ((1.0 - alpha) * edf_term)

        return 0.0

    def run(self, task_list: List[Task]) -> Dict[str, float]:
        self.ready_queue = []
        self.missed_deadlines = 0
        self.total_completed = 0
        self.total_waiting_time = 0.0

        current_time = 0.0
        seq_counter = 0

        arrival_list: List[Task] = []
        for t in sorted(task_list, key=lambda x: x.arrival_time):
            task_copy = t.copy()
            task_copy.rem_true = float(task_copy.true_burst)
            task_copy.rem_est = float(task_copy.estimated_burst)
            task_copy.last_ready = float(task_copy.arrival_time)
            arrival_list.append(task_copy)

        while arrival_list or self.ready_queue:
            # 1. Admit all tasks that have arrived by current_time
            while (
                arrival_list
                and arrival_list[0].arrival_time <= current_time + self.EPS
            ):
                arrived = arrival_list.pop(0)
                heapq.heappush(
                    self.ready_queue,
                    (0.0, arrived.arrival_time, seq_counter, arrived),
                )
                seq_counter += 1

            if not self.ready_queue and arrival_list:
                current_time = arrival_list[0].arrival_time
                continue

            # 2. Rebalance queue with a single queue-wide alpha at this event tick
            alpha = self._compute_queue_alpha(current_time)
            rebalanced = []
            while self.ready_queue:
                _, arr, seq, task = heapq.heappop(self.ready_queue)
                prio = -self.compute_priority(task, current_time, alpha)
                rebalanced.append((prio, arr, seq, task))
            heapq.heapify(rebalanced)
            self.ready_queue = rebalanced

            # 3. Dispatch highest priority task
            _, arrival, seq, current_task = heapq.heappop(self.ready_queue)
            self.total_waiting_time += max(
                0.0, current_time - current_task.last_ready
            )

            # 4. Find earliest preemption point:
            #    (a) next task arrival, or
            #    (b) exact timestamp when a waiting task crosses its safety slack margin
            next_arrival = (
                arrival_list[0].arrival_time if arrival_list else float("inf")
            )
            next_safety_time = float("inf")

            if self.mode == "HYBRID":
                for _, _, _, waiting_task in self.ready_queue:
                    margin = self._safety_margin(waiting_task)
                    slack = (
                        waiting_task.absolute_deadline - current_time
                    ) - waiting_task.rem_est
                    if slack > margin + self.EPS:
                        t_crit = (
                            waiting_task.absolute_deadline
                            - waiting_task.rem_est
                            - margin
                        )
                        if t_crit < next_safety_time:
                            next_safety_time = t_crit

            next_interrupt = min(next_arrival, next_safety_time)
            time_to_interrupt = next_interrupt - current_time

            if current_task.rem_true > time_to_interrupt + self.EPS:
                # Preempt running task and return it to the ready queue
                run_duration = time_to_interrupt
                current_time = next_interrupt
                current_task.rem_true -= run_duration
                current_task.rem_est = max(
                    0.001, current_task.rem_est - run_duration
                )
                current_task.last_ready = current_time

                heapq.heappush(
                    self.ready_queue, (0.0, arrival, seq, current_task)
                )
            else:
                # Task finishes before any preemption event
                current_time += current_task.rem_true
                current_task.rem_true = 0.0
                self.total_completed += 1

                if current_time > current_task.absolute_deadline + self.EPS:
                    self.missed_deadlines += 1

        dmr = (
            (self.missed_deadlines / self.total_completed * 100)
            if self.total_completed
            else 0.0
        )
        awt = (
            (self.total_waiting_time / self.total_completed)
            if self.total_completed
            else 0.0
        )

        return {"DMR": dmr, "AWT": awt}

