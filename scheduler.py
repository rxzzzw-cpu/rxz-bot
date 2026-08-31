import asyncio
import json
import os
import re
import time
from dataclasses import dataclass, asdict
from typing import Awaitable, Callable, Optional


def parse_interval(spec: str) -> float:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|m|h|d)?", spec.strip().lower())
    if not m:
        raise ValueError(f"Invalid interval: {spec!r}")
    value = float(m.group(1))
    mult  = {"s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2) or "s"]
    return value * mult


@dataclass
class Job:
    job_id: str
    channel_id: int
    guild_id: int
    container: str
    command: str
    interval: float
    created_by: int
    next_run: float
    enabled: bool = True


class Scheduler:
    def __init__(self, persist_path, runner: Callable[[Job], Awaitable[None]]):
        self.persist_path = persist_path
        self.runner       = runner
        self.jobs: dict[str, Job] = {}
        self._load()

    def _load(self):
        if not os.path.exists(self.persist_path):
            return
        try:
            with open(self.persist_path) as f:
                for d in json.load(f):
                    j = Job(**d)
                    j.next_run = time.time() + j.interval
                    self.jobs[j.job_id] = j
        except Exception as e:
            print(f"[SCHEDULER] load failed: {e}")

    def _save(self):
        try:
            with open(self.persist_path, "w") as f:
                json.dump([asdict(j) for j in self.jobs.values()], f, indent=2)
        except Exception as e:
            print(f"[SCHEDULER] save failed: {e}")

    def add(self, job: Job):
        self.jobs[job.job_id] = job
        self._save()

    def remove(self, job_id: str) -> bool:
        if job_id in self.jobs:
            del self.jobs[job_id]
            self._save()
            return True
        return False

    def list(self, channel_id: Optional[int] = None):
        jobs = list(self.jobs.values())
        if channel_id is not None:
            jobs = [j for j in jobs if j.channel_id == channel_id]
        return jobs

    def start(self, loop):
        loop.create_task(self._run())

    async def _run(self):
        while True:
            now = time.time()
            for job in list(self.jobs.values()):
                if job.enabled and job.next_run <= now:
                    job.next_run = now + job.interval
                    self._save()
                    try:
                        await self.runner(job)
                    except Exception as e:
                        print(f"[SCHEDULER] job {job.job_id} failed: {e}")
            await asyncio.sleep(1)
