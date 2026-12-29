"""Run project-provided argv commands under a bounded CPU/time budget on Linux."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main():
    root = Path.cwd()
    out = root / "out"
    out.mkdir(exist_ok=True)
    batch = sys.argv[1]
    plan = json.loads((root / "shard_plan.json").read_text())
    job = plan["jobs"][batch]
    for rel, expected in json.loads((root / "payload_hashes.json").read_text()).items():
        if hashlib.sha256((root / rel).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"payload mismatch: {rel}")
    available = sorted(os.sched_getaffinity(0))
    cpus = int(os.environ.get("GHA_ORCH_CPUS", "1"))
    if len(available) < cpus:
        raise RuntimeError(f"requested {cpus} CPU, available {len(available)}")
    os.sched_setaffinity(0, available[:cpus])
    (out / "sysinfo.json").write_text(json.dumps({
        "batch_id": batch, "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "cpuinfo": Path("/proc/cpuinfo").read_text(),
        "meminfo": Path("/proc/meminfo").read_text(),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "repo": os.environ.get("GITHUB_REPOSITORY"),
        "sha": os.environ.get("GITHUB_SHA"),
        "manifest_sha256": plan.get("manifest_sha256"),
    }, indent=2))
    steps = job.get("params", {}).get("commands", [])
    if not steps:
        raise RuntimeError("params.commands must contain at least one argv array")
    budget = float(job.get("solver_budget_s") or os.environ.get("GHA_ORCH_SOLVER_BUDGET_S", "120"))
    failed = False
    for index, argv in enumerate(steps):
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            raise ValueError("each command must be a nonempty array of strings")
        started = time.monotonic()
        timed_out = False
        with (out / f"step-{index}.stdout").open("wb") as stdout, (out / f"step-{index}.stderr").open("wb") as stderr:
            proc = subprocess.Popen(argv, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                proc.wait(timeout=budget)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        row = dict(batch_id=batch, step=index, argv=argv, exit_code=proc.returncode,
                   timed_out=timed_out, wall_s=time.monotonic()-started,
                   seed=job.get("params", {}).get("seed"))
        with (out / "rows.jsonl").open("a") as stream:
            stream.write(json.dumps(row) + "\n")
        failed |= timed_out or proc.returncode != 0
    # Transport verification only. Project-specific correctness checks belong in commands.
    hashes = {str(p.relative_to(out)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in out.rglob("*") if p.is_file() and p.name != "output_hashes.json"}
    (out / "output_hashes.json").write_text(json.dumps(hashes, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
