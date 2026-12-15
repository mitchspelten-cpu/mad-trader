"""Non-root local preflight and optional liveness probe. Never grants authority."""
import fcntl
import http.client
import json
import multiprocessing
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo
import fastapi
import pydantic_core
import uvicorn


def child():
    ZoneInfo("America/New_York")
    ZoneInfo("Europe/Amsterdam")


def probe():
    home = Path(os.environ["MAD_HOME"])
    if (sys.version_info[:2]!=(3,12) or os.geteuid()==0 or not home.is_absolute()
            or home.stat().st_uid!=os.geteuid() or home.stat().st_mode & 0o077
            or not (home/"web/dist/index.html").is_file() or (home/"QUARANTINE").exists()):
        raise SystemExit("Unsafe runtime or private storage")
    if os.environ.get("MAD_MODE")=="gateway":
        witness=Path(os.environ["MAD_WITNESS"])
        if (platform.system(),platform.machine())!=("Linux","x86_64") or not witness.is_dir():
            raise SystemExit("Gateway requires staged Linux amd64 storage")
    if shutil.disk_usage(home).free<1024**3:
        raise SystemExit("Storage pressure")
    memory=Path("/sys/fs/cgroup/memory.events")
    if memory.exists():
        print("Memory events",memory.read_text().splitlines())
    with tempfile.TemporaryDirectory(dir=home) as work:
        path=Path(work)/"probe"
        with path.open("w") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with path.open() as second:
                try:
                    fcntl.flock(second,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:
                    pass
                else:
                    raise SystemExit("Lock unavailable")
        c=sqlite3.connect(path)
        try:
            if c.execute("SELECT json_valid('{}')").fetchone()!=(1,):
                raise SystemExit("SQLite JSON missing")
            c.execute("CREATE TABLE probe(id INTEGER PRIMARY KEY)")
        finally:
            c.close()
    process=multiprocessing.get_context("spawn").Process(target=child)
    process.start()
    process.join(10)
    if process.is_alive():
        process.kill()
        process.join()
    if process.exitcode:
        raise SystemExit("Spawn failed")
    if "--health" in sys.argv:
        conn=http.client.HTTPConnection("127.0.0.1",8765,timeout=3)
        conn.request("GET","/api/v1/session",headers={"Host":"mad.home.arpa"})
        result=conn.getresponse()
        if result.status!=200 or not json.load(result)["enrolled"]:
            raise SystemExit("Web session service unavailable")
    print(platform.system(),platform.machine(),sys.version.split()[0],sqlite3.sqlite_version)


if __name__=="__main__":
    probe()
