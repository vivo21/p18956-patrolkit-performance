import base64
import contextlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _candidate_bin_dirs():
    configured = os.environ.get("PG_BIN_DIR")
    if configured:
        yield Path(configured)
    for executable in ("initdb", "pg_ctl"):
        found = shutil.which(executable)
        if found:
            yield Path(found).resolve().parent
    yield Path("D:/pgsql/pgsql/bin")
    yield Path("D:/pgsql/bin")
    for base in (
        Path("C:/Program Files/PostgreSQL"),
        Path("/usr/lib/postgresql"),
        Path("/usr/local/pgsql"),
    ):
        if base.is_dir():
            for child in sorted(base.iterdir(), reverse=True):
                if child.is_dir():
                    yield child / "bin"
                    yield child


def _find_bin_dir():
    for directory in _candidate_bin_dirs():
        if (directory / "initdb.exe").is_file() or (directory / "initdb").is_file():
            if (
                (directory / "pg_ctl.exe").is_file()
                or (directory / "pg_ctl").is_file()
            ):
                return directory
    raise SystemExit(
        "PostgreSQL 17 server binaries were not found. "
        "Install PostgreSQL 17 and put initdb/pg_ctl on PATH, "
        "or set PG_BIN_DIR to the PostgreSQL 17 bin directory. "
        "Alternatively set PG_EXTERNAL=1 and provide an existing server "
        "through PGHOST/PGPORT/PGUSER/PGPASSWORD."
    )


def _tool(directory, name):
    for suffix in (".exe", ""):
        candidate = directory / (name + suffix)
        if candidate.is_file():
            return str(candidate)
    raise SystemExit(f"missing PostgreSQL tool {name} under {directory}")


def _run(command, *, timeout):
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _version(initdb):
    result = _run([initdb, "--version"], timeout=20)
    output = (result.stdout + result.stderr).strip()
    match = re.search(r"PostgreSQL\)\s+(\d+)\.", output)
    if not match:
        raise SystemExit(f"cannot determine PostgreSQL version from: {output}")
    major = int(match.group(1))
    if major != 17:
        raise SystemExit(
            f"PostgreSQL 17 is required; {initdb} reports major version {major}. "
            "Set PG_BIN_DIR to a PostgreSQL 17 bin directory."
        )
    display_version = re.search(r"PostgreSQL\)\s+([0-9.]+)", output)
    return "PostgreSQL " + display_version.group(1)


def _require_external():
    if "PGPASSWORD" not in os.environ:
        raise SystemExit(
            "PG_EXTERNAL=1 requires PGPASSWORD to be supplied by the caller. "
            "No password is stored in the repository."
        )


@contextlib.contextmanager
def managed_postgres(notify=True):
    """Yield connection environment; start an isolated PG 17 cluster when needed."""
    if os.environ.get("PG_EXTERNAL") == "1":
        _require_external()
        yield {}
        return

    bin_dir = _find_bin_dir()
    initdb = _tool(bin_dir, "initdb")
    pg_ctl = _tool(bin_dir, "pg_ctl")
    version = _version(initdb)
    port = int(os.environ.get("PGPORT") or _free_port())
    if not 1 <= port <= 65535:
        raise SystemExit(f"invalid PGPORT: {port}")
    password = secrets.token_urlsafe(24)
    # tempfile.mkdtemp() passes mode=0o700 on Windows. Python 3.13 then
    # installs an ACL containing only SYSTEM/Administrators/OWNER RIGHTS,
    # which can deny the initdb child process access to its password file and
    # data directory in restricted host environments. Use an inherited-ACL
    # random directory on Windows; keep 0700 on POSIX.
    base = Path(tempfile.gettempdir())
    root = None
    for _ in range(100):
        candidate = base / ("patrolkit-pg-" + secrets.token_hex(8))
        try:
            if os.name == "nt":
                candidate.mkdir()
            else:
                candidate.mkdir(mode=0o700)
            root = candidate
            break
        except FileExistsError:
            continue
    if root is None:
        raise SystemExit("could not create a temporary PostgreSQL directory")
    data = root / "data"
    log = root / "postgres.log"
    password_file = root / "initdb-password"
    started = False
    try:
        password_file.write_text(password, encoding="utf-8")
        result = _run(
            [
                initdb,
                "-D",
                str(data),
                "--auth=scram-sha-256",
                "--username=postgres",
                "--pwfile",
                str(password_file),
                "--encoding=UTF8",
                "--locale=C",
            ],
            timeout=120,
        )
        if result.returncode != 0:
            raise SystemExit(
                "initdb failed:\n" + (result.stdout + result.stderr).strip()
            )
        password_file.unlink(missing_ok=True)
        result = subprocess.run(
            [
                pg_ctl,
                "-D",
                str(data),
                "-l",
                str(log),
                "-o",
                f"-p {port} -h 127.0.0.1",
                "-w",
                "start",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
        if result.returncode != 0:
            tail = ""
            if log.exists():
                tail = "\n" + log.read_text(encoding="utf-8", errors="replace")[-2000:]
            raise SystemExit(
                "PostgreSQL start failed:\n"
                + (result.stdout + result.stderr).strip()
                + tail
            )
        started = True
        if notify:
            print(
                f"managed {version} at 127.0.0.1:{port} "
                "(temporary, random password, stopped after this command)",
                file=sys.stdout,
                flush=True,
            )
        yield {
            "PGHOST": "127.0.0.1",
            "PGPORT": str(port),
            "PGUSER": "postgres",
            "PGPASSWORD": password,
        }
    finally:
        if started:
            _run([pg_ctl, "-D", str(data), "-m", "fast", "-w", "stop"], timeout=60)
        shutil.rmtree(root, ignore_errors=True)


def ensure_database():
    import psycopg
    from psycopg import sql

    host = os.environ.get("PGHOST", "127.0.0.1")
    port = os.environ.get("PGPORT", "5433")
    user = os.environ.get("PGUSER", "postgres")
    password = os.environ.get("PGPASSWORD", "")
    database = os.environ.get("PGDATABASE", "patrolkit_verify")
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise SystemExit("PGDATABASE must contain only letters, digits, and underscores")
    with psycopg.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        dbname="postgres",
        autocommit=True,
    ) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", [database]
        ).fetchone()
        if not exists:
            connection.execute(
                sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database))
            )
    return database


def main():
    os.environ.setdefault("PGDATABASE", "patrolkit_verify")
    with managed_postgres() as runtime_env:
        os.environ.update(runtime_env)
        database = ensure_database()
        env = dict(os.environ)
        env["PGDATABASE"] = database
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-s",
            "--create-db",
            "-vv",
            "--tb=short",
        ]
        completed = subprocess.run(command, env=env)
    raise SystemExit(completed.returncode)


# ---------------------------------------------------------------------------
# Verifier helpers (imported by tests/conftest)
# ---------------------------------------------------------------------------


def encode_cursor(created_at, pk):
    normalised = created_at.astimezone(dt_timezone.utc).isoformat()
    raw = f"{normalised}|{int(pk)}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _day_bounds(start, end):
    start_at = datetime.combine(start, time.min, tzinfo=dt_timezone.utc)
    end_at = datetime.combine(end + timedelta(days=1), time.min, tzinfo=dt_timezone.utc)
    return start_at, end_at


def detail_metrics(start, end, site_id=None):
    from django.db import connection

    start_at, end_at = _day_bounds(start, end)
    params = [start_at, end_at]
    site_sql = ""
    if site_id is not None:
        site_sql = " AND site_id = %s"
        params.append(site_id)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*), "
            "COUNT(*) FILTER (WHERE status = 'done'), "
            "COUNT(*) FILTER (WHERE status IN ('pending', 'in_progress')) "
            "FROM patrol_workorder "
            "WHERE is_deleted = false AND created_at >= %s AND created_at < %s"
            + site_sql,
            params,
        )
        orders, completed, pending = cursor.fetchone()
        photo_params = [start_at, end_at]
        photo_site = ""
        if site_id is not None:
            photo_site = " AND w.site_id = %s"
            photo_params.append(site_id)
        cursor.execute(
            "SELECT COUNT(*) FROM patrol_photo p "
            "JOIN patrol_workorder w ON w.id = p.work_order_id "
            "WHERE w.is_deleted = false AND w.created_at >= %s "
            "AND w.created_at < %s" + photo_site,
            photo_params,
        )
        photos = cursor.fetchone()[0]
    rate = round(completed / orders, 4) if orders else 0.0
    return {
        "orders": orders,
        "completed": completed,
        "pending": pending,
        "photos": photos,
        "completion_rate": rate,
    }


def detail_rows(start, end, site_id=None):
    from django.db import connection

    start_at, end_at = _day_bounds(start, end)
    params = [start_at, end_at]
    site_sql = ""
    if site_id is not None:
        site_sql = " AND w.site_id = %s"
        params.append(site_id)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT (w.created_at AT TIME ZONE 'UTC')::date AS day, "
            "w.site_id, s.name, "
            "COUNT(DISTINCT w.id), "
            "COUNT(DISTINCT w.id) FILTER (WHERE w.status = 'done'), "
            "COUNT(DISTINCT w.id) FILTER (WHERE w.status IN ('pending', 'in_progress')), "
            "COUNT(p.id) "
            "FROM patrol_workorder w "
            "JOIN patrol_site s ON s.id = w.site_id "
            "LEFT JOIN patrol_photo p ON p.work_order_id = w.id "
            "WHERE w.is_deleted = false AND w.created_at >= %s "
            "AND w.created_at < %s" + site_sql
            + " GROUP BY 1, w.site_id, s.name ORDER BY 1, w.site_id",
            params,
        )
        return [
            {
                "day": str(row[0]),
                "site_id": row[1],
                "site_name": row[2],
                "orders": row[3],
                "completed": row[4],
                "pending": row[5],
                "photos": row[6],
            }
            for row in cursor.fetchall()
        ]


def count_expected(site_id=None, status=None, assignee_id=None, date_from=None, date_to=None, q=None):
    from django.db import connection

    clauses = ["is_deleted = false"]
    params = []
    if site_id is not None:
        clauses.append("site_id = %s")
        params.append(site_id)
    if assignee_id is not None:
        clauses.append("assignee_id = %s")
        params.append(assignee_id)
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if date_from is not None:
        clauses.append("created_at >= %s")
        params.append(_day_bounds(date_from, date_from)[0])
    if date_to is not None:
        clauses.append("created_at < %s")
        params.append(_day_bounds(date_to, date_to)[1])
    if q:
        clauses.append("(title ILIKE %s OR device_id IN (SELECT id FROM patrol_device WHERE code ILIKE %s))")
        params.extend([f"%{q}%", f"%{q}%"])
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM patrol_workorder WHERE " + " AND ".join(clauses),
            params,
        )
        return cursor.fetchone()[0]


def expected_ids(site_id=None, status=None, assignee_id=None, date_from=None, date_to=None, q=None, limit=None):
    from django.db import connection

    clauses = ["is_deleted = false"]
    params = []
    if site_id is not None:
        clauses.append("site_id = %s")
        params.append(site_id)
    if assignee_id is not None:
        clauses.append("assignee_id = %s")
        params.append(assignee_id)
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if date_from is not None:
        clauses.append("created_at >= %s")
        params.append(_day_bounds(date_from, date_from)[0])
    if date_to is not None:
        clauses.append("created_at < %s")
        params.append(_day_bounds(date_to, date_to)[1])
    if q:
        clauses.append("(title ILIKE %s OR device_id IN (SELECT id FROM patrol_device WHERE code ILIKE %s))")
        params.extend([f"%{q}%", f"%{q}%"])
    sql = (
        "SELECT id FROM patrol_workorder WHERE "
        + " AND ".join(clauses)
        + " ORDER BY created_at DESC, id DESC"
    )
    if limit is not None:
        sql += " LIMIT %s"
        params.append(limit)
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return [row[0] for row in cursor.fetchall()]


def cursor_row_at_offset(offset=50000):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT created_at, id FROM patrol_workorder "
            "WHERE is_deleted = false ORDER BY created_at DESC, id DESC "
            "OFFSET %s LIMIT 1",
            [offset],
        )
        return cursor.fetchone()


def expected_after_cursor(
    created_at,
    pk,
    page_size=20,
    site_id=None,
    status=None,
    assignee_id=None,
    date_from=None,
    date_to=None,
):
    from django.db import connection

    clauses = ["is_deleted = false", "(created_at, id) < (%s, %s)"]
    params = [created_at, pk]
    if site_id is not None:
        clauses.append("site_id = %s")
        params.append(site_id)
    if assignee_id is not None:
        clauses.append("assignee_id = %s")
        params.append(assignee_id)
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if date_from is not None:
        clauses.append("created_at >= %s")
        params.append(_day_bounds(date_from, date_from)[0])
    if date_to is not None:
        clauses.append("created_at < %s")
        params.append(_day_bounds(date_to, date_to)[1])
    params.append(page_size)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id FROM patrol_workorder "
            "WHERE " + " AND ".join(clauses) + " "
            "ORDER BY created_at DESC, id DESC LIMIT %s",
            params,
        )
        return [row[0] for row in cursor.fetchall()]


def plan_from_sql(sql):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql)
        raw = cursor.fetchone()[0]
    return json.loads(raw) if isinstance(raw, str) else raw


def walk_plan(node):
    yield node
    for child in node.get("Plans", []) or []:
        yield from walk_plan(child)


def plan_has_seq_scan(plan, relation="patrol_workorder"):
    root = plan[0]["Plan"] if isinstance(plan, list) else plan.get("Plan", plan)
    for node in walk_plan(root):
        if node.get("Node Type") in ("Seq Scan", "Parallel Seq Scan") and node.get("Relation Name") == relation:
            return True
    return False


def plan_index_names(plan):
    root = plan[0]["Plan"] if isinstance(plan, list) else plan.get("Plan", plan)
    return [
        node.get("Index Name")
        for node in walk_plan(root)
        if node.get("Index Name")
    ]


def rows_sql(captured_queries):
    candidates = [
        query["sql"]
        for query in captured_queries
        if 'FROM "patrol_workorder"' in query["sql"] and "LIMIT" in query["sql"]
    ]
    return candidates[-1] if candidates else None


def index_definitions(table="patrol_workorder"):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = %s "
            "ORDER BY indexname",
            [table],
        )
        return [(row[0], " ".join(row[1].lower().split())) for row in cursor.fetchall()]


def command_exists(name):
    from django.core.management import get_commands

    return name in get_commands()


def call_refresh(start, end, site=None, backfill=False):
    from django.core.management import call_command

    call_command(
        "refresh_summary",
        start=start,
        end=end,
        site=site,
        backfill=backfill,
        verbosity=0,
    )


if __name__ == "__main__":
    main()
