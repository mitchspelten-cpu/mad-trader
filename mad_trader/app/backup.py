"""Cold backup. Keep the returned ciphertext hash and private key off the guest."""
import fcntl
import hashlib
import json
import re
import sqlite3
import subprocess
import tarfile
import tempfile
from contextlib import closing
from pathlib import Path

from .session import snapshot,HALT
from .supervision import exclusive,Control
from ..domain import require

FILES = re.compile(r"(?:[a-f0-9]{32}|catalog|unified|control)\.sqlite")


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def check(path):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as c:
        require(c.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"integrity failure")
        if path.name=="catalog.sqlite":
            require(not c.execute("SELECT 1 FROM runs WHERE state IN ('running','interrupted','failed')").fetchone(),
                    "unresolved activity")


def backup(root,destination,certificate,release):
    require(re.fullmatch("[a-f0-9]{40}",release) and not destination.exists(),"release or destination")
    with (root/"operator.lock").open("a") as lock,exclusive(root),tempfile.TemporaryDirectory() as work:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        status = snapshot(root)["state"]
        require(status in {HALT,"Unconfigured"},"unresolved session")
        files = {}
        for source in root.glob("*.sqlite"):
            require(FILES.fullmatch(source.name) and not source.is_symlink(),"unknown database")
            check(source)
            target = Path(work)/source.name
            with closing(sqlite3.connect(source)) as src,closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                if source.name=="catalog.sqlite":
                    dst.execute("DELETE FROM sessions")
                    dst.commit()
                    dst.execute("VACUUM")
            files[source.name] = fingerprint(target)
        require("catalog.sqlite" in files,"no catalog")
        witness = Control(root).witness
        metadata = dict(release=release,files=files,tip=witness.read_text() if witness.exists() else None)
        (Path(work)/"manifest").write_text(json.dumps(metadata))
        archive = Path(work)/"cold.tar"
        with tarfile.open(archive,"w") as tar:
            for name in [*files,"manifest"]:
                tar.add(Path(work)/name,arcname=name)
        with destination.open("xb") as out:
            subprocess.run(["openssl","cms","-encrypt","-aes256","-binary","-outform","DER",
                            "-in",archive,certificate],stdout=out,check=True)
    return fingerprint(destination)


def restore(archive,digest,key,release,directory,current_tip):
    require(fingerprint(archive)==digest and not directory.exists(),"untrusted backup or existing target")
    directory.mkdir(mode=0o700)
    (directory/"QUARANTINE").touch()
    with tempfile.TemporaryDirectory() as work:
        plain = Path(work)/"plain"
        subprocess.run(["openssl","cms","-decrypt","-binary","-inform","DER","-in",archive,
                        "-inkey",key,"-out",plain],check=True)
        with tarfile.open(plain) as tar:
            manifest = json.load(tar.extractfile("manifest"))
            require(manifest["release"]==release and manifest["tip"]==current_tip,"stale checkpoint")
            for name,expected in manifest["files"].items():
                require(FILES.fullmatch(name) and tar.getmember(name).isfile(),"unsafe name")
                path = directory/name
                path.write_bytes(tar.extractfile(name).read())
                require(fingerprint(path)==expected,"snapshot mismatch")
                check(path)
    return manifest


if __name__=="__main__":
    import sys
    from .store import HOME
    match sys.argv[1:]:
        case ["save",dest,cert,release]:
            print(backup(HOME,Path(dest),Path(cert),release))
        case ["verify",archive,digest,key,release,dest,tip]:
            print(restore(Path(archive),digest,Path(key),release,Path(dest),None if tip=="none" else tip))
        case _:
            raise SystemExit("Use save or verify as documented in DEPLOYMENT_READINESS.md")
