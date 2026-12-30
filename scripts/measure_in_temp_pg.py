"""Run measure_patrol.py against an isolated temporary PostgreSQL 17.6 cluster.

Usage (cwd must be a branch worktree that has verifier/run.py and
scripts/measure_patrol.py):

    python <review>/scripts/measure_in_temp_pg.py --mode reference --out <json>

The wrapper starts the same managed PostgreSQL cluster used by the verifier,
creates the database, runs migrate + full seed_patrol, runs the measurement,
and stops the cluster. This avoids depending on the host's persistent 5433
service and records the cluster's independent startup in the raw output.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "reference"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--explain", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from verifier.run import ensure_database, managed_postgres

    for key in ("PGHOST", "PGPORT", "PGUSER", "PGPASSWORD", "PGDATABASE", "PG_EXTERNAL"):
        os.environ.pop(key, None)
    with managed_postgres() as env:
        os.environ.update(env)
        os.environ["PGDATABASE"] = "patrolkit_measure"
        ensure_database()
        print("migrating isolated database ...", flush=True)
        subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            cwd=root,
            env=dict(os.environ),
            check=True,
        )
        print("seeding 800000 work orders / 1200000 photos ...", flush=True)
        subprocess.run(
            [sys.executable, "manage.py", "seed_patrol"],
            cwd=root,
            env=dict(os.environ),
            check=True,
        )
        print("running measure_patrol.py ...", flush=True)
        command = [
            sys.executable,
            "scripts/measure_patrol.py",
            "--mode",
            args.mode,
            "--samples",
            str(args.samples),
            "--out",
            args.out,
        ]
        if args.explain:
            command.append("--explain")
        completed = subprocess.run(
            command,
            cwd=root,
            env=dict(os.environ),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if completed.returncode != 0:
            print(completed.stderr, file=sys.stderr)
            raise SystemExit(completed.returncode)
        print("measurement written to " + str(args.out), flush=True)


if __name__ == "__main__":
    main()
