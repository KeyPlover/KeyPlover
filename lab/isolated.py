"""Per-run offline personal and authenticator containers, never a Docker socket mount."""

import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from .channel import USERS, call

ROOT = Path(__file__).resolve().parents[1]
CLI_DIGEST = "82e3463fac361025804f57bbdc8070ab9b4b0459888ebeb7b771981e6003e746"


def docker(*args, data=b"", check=True):
    return subprocess.run(
        ["docker", *args], input=data, check=check, capture_output=True, timeout=60
    ).stdout


def local():
    if not os.getenv("DOCKER_HOST", "unix://").startswith("unix://") or not docker(
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    ).startswith(b"unix://"):
        sys.exit("Local Docker required")


def credential(label, service, user):
    if (
        not re.fullmatch("kp-[a-f0-9]{16}", label)
        or user not in USERS
        or service not in ("factor", "personal")
    ):
        raise ValueError
    return docker(
        "exec", label + "-" + service, "python", "-B", "-m", "lab." + service, user
    ).strip()


def console(args):
    local()
    if not sys.stdout.isatty() or len(args) != 3:
        sys.exit("Use a private terminal and provide the run name and account")
    print(credential(args[1], args[0], args[2]).decode())


@contextmanager
def stack(vw, python, browser):
    local()
    executable = shutil.which("bw")
    if (
        not executable
        or hashlib.sha256(Path(executable).read_bytes()).hexdigest() != CLI_DIGEST
    ):
        sys.exit("Pinned bw 2026.10.1 required on PATH. See WEB.md.")
    label = "kp-" + secrets.token_hex(8)
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="kp-links-") as tmp:
        base = Path(tmp)

        def start(name, image, *cmd, network="none", mounts=(), opt=()):
            full = label + "-" + name
            docker(
                "run",
                "--rm",
                "-d",
                "--name",
                full,
                "--label",
                "keyplover.ui=" + label,
                "--pull=never",
                "--network",
                network,
                "--security-opt=no-new-privileges",
                "--ulimit",
                "core=0",
                "--log-driver=none",
                *opt,
                *mounts,
                image,
                *cmd,
            )
            return full

        try:
            server = start(
                "vault",
                vw,
                "sh",
                "/init.sh",
                opt=(
                    "--tmpfs",
                    "/data:mode=0700",
                    "-e",
                    "ROCKET_PORT=8443",
                    "-e",
                    "DOMAIN=https://localhost:8443",
                    "-e",
                    'ROCKET_TLS={certs="/data/cert.pem",key="/data/key.pem"}',
                    "-e",
                    "DISABLE_ICON_DOWNLOAD=true",
                    "-e",
                    "SIGNUPS_ALLOWED=true",
                    "-v",
                    f"{ROOT}/lab/start-vault.sh:/init.sh:ro",
                ),
            )
            for _ in range(80):
                if docker(
                    "exec",
                    server,
                    "curl",
                    "-fsS",
                    "--cacert",
                    "/data/cert.pem",
                    "https://127.0.0.1:8443/api/config",
                    check=False,
                ):
                    break
                time.sleep(0.2)
            else:
                sys.exit("Disposable vault unavailable")
            cert = docker("exec", server, "cat", "/data/cert.pem")
            for name in ("personal", "factor"):
                link = base / name
                link.mkdir(mode=0o700)
                mounts = ["-v", f"{link}:/channel"]
                for module in ("channel", name):
                    mounts += ["-v", f"{ROOT}/lab/{module}.py:/app/lab/{module}.py:ro"]
                if name == "personal":
                    mounts += ["-v", f"{Path(executable).resolve()}:/bw:ro"]
                command = ("python", "-B", "-m", "lab." + name)
                node = start(
                    name,
                    browser if name == "personal" else python,
                    *command if name == "factor" else ("sleep", "3600"),
                    network="container:" + server if name == "personal" else "none",
                    mounts=mounts,
                    opt=(
                        "--read-only",
                        "--cap-drop=ALL",
                        "--user",
                        f"{os.getuid()}:{os.getgid()}",
                        "--tmpfs",
                        "/tmp:mode=1777",
                        "--shm-size=256m",
                        "-e",
                        "HOME=/tmp",
                        "-w",
                        "/app",
                    ),
                )
                if name == "personal":
                    # docker exec -d does not forward stdin. Write the public certificate first.
                    docker(
                        "exec",
                        "-i",
                        node,
                        "sh",
                        "-ec",
                        "cat >/tmp/public.pem",
                        data=cert,
                    )
                    docker(
                        "exec",
                        "-d",
                        node,
                        "sh",
                        "-ec",
                        "exec python -B -m lab.personal </tmp/public.pem",
                    )
                for _ in range(60):
                    if (link / "socket").is_socket():
                        break
                    time.sleep(0.15)
                else:
                    sys.exit(name + " did not start")
            yield label, base
        finally:
            ids = (
                docker("ps", "-aq", "--filter", "label=keyplover.ui=" + label)
                .decode()
                .split()
            )
            if ids:
                docker("rm", "-fv", *ids, check=False)
            if docker("ps", "-aq", "--filter", "label=keyplover.ui=" + label).strip():
                raise RuntimeError("UI cleanup incomplete")


def verify_storage(label, base):
    # This inspection runs only in the synthetic drill, after the app browser exits.
    server = label + "-vault"
    docker("exec", server, "/vaultwarden", "backup")
    raw = docker("exec", server, "sh", "-ec", "cat /data/db_*.sqlite3")
    if not raw.startswith(b"SQLite format 3") or any(
        marker in raw
        for marker in (
            b"Fieldwork",
            b"alice@keyplover.test",
            b"fieldwork.test",
            b"Synthetic vault interoperability check",
        )
    ):
        raise RuntimeError("Unexpected backup or plaintext item marker")
    path = base / "snapshot"
    path.write_bytes(raw)
    db = sqlite3.connect(path)
    try:
        row = db.execute(
            "SELECT name,notes,data FROM ciphers WHERE deleted_at IS NULL"
        ).fetchall()
        if len(row) != 1:
            raise RuntimeError("Unexpected active item count")
        name, notes, data = row[0]
        login = {k.lower(): v for k, v in json.loads(data).items()}
        if not all(
            re.match(r"^2[.][^|]+[|][^|]+[|][^|]+$", field or "")
            for field in (name, notes, login["username"], login["password"])
        ):
            raise RuntimeError("Expected protected personal fields")
    finally:
        db.close()
        path.unlink()
    print(
        "PASS  Vaultwarden backup contains protected title, note, username and password",
        flush=True,
    )
    docker(
        "exec",
        label + "-personal",
        "python",
        "-B",
        "-c",
        "from lab.personal import web; web('alice',False,{'title':'Fieldwork','notes':'Synthetic vault interoperability check'})",
    )
    print("PASS  fresh stock web vault decrypted the CLI item and locked", flush=True)


def verify_custody(label, base):
    from .sessions import verify

    os.environ["KP_CHANNELS"] = str(base)
    if call("factor", user="drew", action="issue") != {"ok": False}:
        raise RuntimeError("Custodian exposed issuance")
    if time.time() % 30 > 27:
        time.sleep(3)
    code = credential(label, "factor", "drew").decode()
    if not verify("drew", code) or verify("drew", code):
        raise RuntimeError("Custody verification or replay check failed")
    pending = credential(label, "factor", "runner").decode()
    docker("rm", "-fv", label + "-factor")
    if verify("runner", pending):
        raise RuntimeError("Expected fail-closed verification")
    print(
        "PASS  verification-only channel, replay rejection and custodian loss",
        flush=True,
    )


def run(vw, python, browser, test=False):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    if not test and not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("Run ./kplo ui in a private interactive terminal")
    local()
    endpoint = (
        docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
        .decode()
        .strip()
    )
    with tempfile.TemporaryDirectory() as config:
        # Keep user proxy settings out of all lab containers.
        os.environ.pop("DOCKER_CONTEXT", None)
        os.environ.update(DOCKER_HOST=endpoint, DOCKER_CONFIG=config)
        with stack(vw, python, browser) as (label, base):
            execute(label, base, browser, test)


def execute(label, base, browser, test):
    if not test:
        print(
            f"Separate terminal commands • ./kplo factor {label} alice  •  ./kplo personal {label} alice",
            flush=True,
        )
        subprocess.run(
            [sys.executable, "-B", "-c", "from lab.web import launch;launch()"],
            cwd=ROOT,
            env={
                **{
                    k: v
                    for k, v in os.environ.items()
                    if k
                    in {
                        "HOME",
                        "USER",
                        "PATH",
                        "LANG",
                        "LC_ALL",
                        "DISPLAY",
                        "XAUTHORITY",
                        "WAYLAND_DISPLAY",
                        "XDG_RUNTIME_DIR",
                        "XDG_SESSION_TYPE",
                        "TERM",
                    }
                },
                "KP_CHANNELS": str(base),
            },
            check=True,
        )
        return
    mounts = []
    for path in ("web", "lab", "examples/project.json", "tests/web_ui.py"):
        mounts += ["-v", f"{ROOT}/{path}:/app/{path}:ro"]
    if os.getenv("KP_SCREENSHOTS"):
        mounts += ["-v", os.environ["KP_SCREENSHOTS"] + ":/shots"]
    with subprocess.Popen(
        [
            "docker",
            "run",
            "-i",
            "--rm",
            "--label",
            "keyplover.ui=" + label,
            "--pull=never",
            "--read-only",
            "--network",
            "none",
            "--log-driver=none",
            "--shm-size=512m",
            "--tmpfs",
            "/tmp:mode=1777",
            "--security-opt=no-new-privileges",
            "--ulimit",
            "core=0",
            "-e",
            "KP_CHANNELS=/links",
            "-v",
            f"{base}:/links:ro",
            *mounts,
            "-w",
            "/app",
            browser,
            "python",
            "-Bu",
            "-m",
            "tests.web_ui",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as testproc:
        for line in testproc.stdout:
            if line.startswith(b"ISSUE "):
                _, service, user = line.decode().split()
                testproc.stdin.write(credential(label, service, user) + b"\n")
                testproc.stdin.flush()
            else:
                print(line.decode().strip(), flush=True)
        if testproc.wait():
            raise RuntimeError("Browser integration failed")
    verify_custody(label, base)
    verify_storage(label, base)
