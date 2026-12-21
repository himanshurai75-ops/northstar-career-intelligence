"""Northstar v1.0 local Windows foundation."""
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from backend.northstar.local_runtime import PORT, ORIGIN, configure

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local"


def pg(*args):
    subprocess.run(list(map(str, args)), check=True)


def credentials(folder):
    file = folder / "private.json"
    if not file.exists():
        with file.open("x", encoding="utf8") as out:
            json.dump([secrets.token_urlsafe(32) for _ in range(2)], out)
    return json.loads(file.read_text(encoding="utf8"))


def run(test, extra=False):
    import psycopg
    from psycopg import sql
    from verify import verify, disconnected, migrate

    os.chdir(ROOT)
    for name in list(os.environ):
        if name.startswith("PG"):
            del os.environ[name]
    for binary in ("pg_ctl", "initdb", "pg_dump", "pg_restore", "postgres"):
        if not shutil.which(binary):
            raise SystemExit("Missing PostgreSQL binary: " + binary)
    folder = LOCAL / ("test-" + secrets.token_hex(6) if test else "development")
    folder.mkdir(parents=True, exist_ok=True)
    data = folder / "data"
    admin, runtime = credentials(folder)
    import socket as net
    existing=False
    if not test and not extra:
        try:
            with net.create_connection(('127.0.0.1',55432),timeout=1):
                existing=True
        except OSError:
            pass
    api_port=str(PORT)
    if not test:
        from northstar_desktop import find_board
        if find_board():
            print('Northstar is already running. Open '+ORIGIN,flush=True)
            return
        # Never take over a listener or open another copy on a different port.
        with socket.socket() as probe:
            try:
                probe.bind(('127.0.0.1',PORT))
            except OSError as exc:
                raise RuntimeError(f'Port {PORT} is in use. Close the previous server before updating.') from exc
    if existing:
        port='55432'
    else:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0 if test else 55432))
            port = str(sock.getsockname()[1])
    os.environ.update(PGUSER="ns_owner", PGPASSWORD=admin, PGHOST="127.0.0.1",
                      PGPORT=port, PGDATABASE="postgres", PGCONNECT_TIMEOUT="3")
    if existing:
        with psycopg.connect(dbname='northstar') as check:
            if Path(check.execute('SHOW data_directory').fetchone()[0]).resolve()!=data.resolve():
                raise RuntimeError('Unexpected database on port 55432.')
    else:
        if not data.exists():
            pwfile = folder / "bootstrap.tmp"
            try:
                pwfile.write_text(admin + "\n", encoding="ascii")
                pg("initdb", "-D", data, "-U", "ns_owner", "-A", "scram-sha-256",
                   "--encoding=UTF8", "--locale=C", "--pwfile=" + str(pwfile))
            finally:
                pwfile.unlink(missing_ok=True)
        pg("pg_ctl", "-D", data, "-l", folder / "server.log", "-o",
           "-h 127.0.0.1 -p " + port, "-w", "start")
    try:
        with psycopg.connect(autocommit=True) as conn:
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='ns_runtime'").fetchone():
                conn.execute(sql.SQL("CREATE ROLE ns_runtime LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD {}")
                             .format(sql.Literal(runtime)))
            if not test and not conn.execute("SELECT 1 FROM pg_database WHERE datname='northstar'").fetchone():
                conn.execute("CREATE DATABASE northstar")
        if test:
            verify(folder, runtime)
        else:
            os.environ["PGDATABASE"] = "northstar"
            with psycopg.connect() as owner:
                needs_backup = owner.execute("SELECT NOT coalesce(has_table_privilege('ns_runtime',to_regclass('public.account_events'),'SELECT'),false) AND to_regclass('public.profiles') IS NOT NULL").fetchone()[0]
            if needs_backup:
                backup = folder / ("before-006-" + secrets.token_hex(6) + ".dump")
                pg("pg_dump", "-Fc", "-f", backup, "northstar")
                print("Local pre-upgrade backup saved in", folder)
            migrate("upgrade", "head")
            from setup_account import setup
            from backend.northstar.alerts import bind_initial
            with psycopg.connect() as owner:
                bind_initial(owner)
            setup(extra)
            os.environ["NORTHSTAR_PORT"]=api_port
            print(f"Open http://127.0.0.1:{api_port}/ after startup. Press Ctrl+C to stop.",flush=True)
            os.environ.update(PGUSER="ns_runtime", PGPASSWORD=runtime)
            if existing:
                pg(sys.executable,"-m","uvicorn","backend.northstar.api.main:app",
                   "--no-access-log","--host","127.0.0.1","--port",api_port)
                return
            worker_env={k:v for k,v in os.environ.items() if not k.startswith("PG")}
            with open(LOCAL/"discovery.log","a",encoding="utf8") as log:
                worker=subprocess.Popen([sys.executable,"-m","backend.northstar.discovery"],
                                        env=worker_env,stdout=log,stderr=log)
                try:
                    pg(sys.executable, "-m", "uvicorn", "backend.northstar.api.main:app",
                       "--no-access-log", "--host", "127.0.0.1", "--port", api_port)
                finally:
                    if worker.poll() is None:
                        worker.terminate()
                    worker.wait(timeout=10)
    finally:
        if not existing:
            pg("pg_ctl", "-D", data, "-w", "-m", "fast", "stop")
    if test:
        disconnected()
        print("Live verification passed. Evidence in", folder)


if __name__ == "__main__":
    configure()
    if sys.argv[1:] not in (["verify"], ["start"], ["add-account"]):
        raise SystemExit("Choose verify or start")
    run(sys.argv[1] == "verify", sys.argv[1] == "add-account")
