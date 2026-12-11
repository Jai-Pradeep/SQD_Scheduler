"""Modeled QPU: one FIFO server shared by all jobs.

service_s = overhead_s + shots * per_shot_s  (MODELED; nothing here is measured)
A request waits for every earlier request to finish (queue wait is modeled too). Times are on the runtime clock;
the runtime really waits for t_end before the shots become available, so wall-clock completion times include
modeled quantum time, while QuantumRecord keeps it separately for reporting.
Optional background_util in [0, 1) models other tenants' load by stretching service time by 1/(1 - u).
"""
from __future__ import annotations

from dataclasses import dataclass

from qcs.types import QuantumRecord


@dataclass
class QPUConfig:
    overhead_s: float = 2.0  # per request: compile/load/queue-dispatch overhead
    per_shot_s: float = 2e-4  # e.g. 10k shots = 2 s
    background_util: float = 0.0


class ModeledQPU:
    def __init__(self, cfg: QPUConfig):
        self.cfg = cfg
        self.free_at = 0.0

    def submit(self, job_id: str, shots: int, now: float) -> QuantumRecord:
        c = self.cfg
        service = (c.overhead_s + shots * c.per_shot_s) / (1.0 - c.background_util)
        start = max(now, self.free_at)
        self.free_at = start + service
        return QuantumRecord(job_id=job_id, shots=shots, t_submit=now, t_start=start, t_end=start + service)
