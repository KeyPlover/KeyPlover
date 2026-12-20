"""Build two ephemeral, NIC-free Linux guests from local lab dependencies."""

import os
import re
import runpy
import secrets
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
lab = runpy.run_path(str(ROOT / "kplo"))
KERNEL = Path("/usr/lib/modules") / os.uname().release / "vmlinuz"


def build(root, initrd):
    def copy(path):
        dest = root / path.relative_to("/")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        dest.chmod(0o755)

    stdlib = Path(sysconfig.get_path("stdlib"))
    for path in stdlib.iterdir():
        if path.name in {"site-packages", "dist-packages", "__pycache__"}:
            continue
        if path.is_dir():
            shutil.copytree(
                path,
                root / path.relative_to("/"),
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        elif path.suffix == ".py":
            copy(path)
    bins = [
        Path("/usr/bin") / name
        for name in (
            "mkdir",
            "bash",
            "python3",
            "mount",
            "docker",
            "dockerd",
            "containerd",
            "containerd-shim-runc-v2",
            "runc",
            "sleep",
            "env",
            "ip",
            "kmod",
        )
    ]
    for path in bins:
        copy(path)
    for path in bins + list((stdlib / "lib-dynload").glob("*.so")):
        result = subprocess.run(
            ["ldd", path], capture_output=True, text=True, check=False
        )
        for lib in re.findall(r"(/[^\s]+) \(0x", result.stdout):
            if not (root / lib[1:]).exists():
                copy(Path(lib))
    for directory in (
        "proc",
        "sys",
        "dev",
        "tmp",
        "run",
        "var",
        "etc",
        "root",
        "app",
        "archive",
        "keys",
        "owner",
    ):
        (root / directory).mkdir(exist_ok=True)
    (root / "var/run").symlink_to("/run")
    copy(Path("/lib64/ld-linux-x86-64.so.2"))
    (root / "lib").symlink_to("usr/lib")
    (root / "bin").symlink_to("usr/bin")
    (root / "usr/bin/sh").symlink_to("bash")
    (root / "usr/bin/insmod").symlink_to("kmod")
    (root / "etc/passwd").write_text("root:x:0:0:root:/root:/bin/sh\n")
    (root / "etc/group").write_text("root:x:0:\ndocker:x:999:\n")
    for f in (
        "kplo",
        "examples/project.json",
        "tests/vm/guest.py",
        "tests/browser/locked.py",
        "lab/bao.hcl",
        "lab/start-vault.sh",
        *[
            f"lab/{name}.py"
            for name in (
                "admin",
                "common",
                "configuration",
                "consumer",
                "custody",
                "profiles",
                "recovery",
                "worker",
            )
        ],
    ):
        dest = root / "app" / f
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / f, dest)
    shutil.copyfile(ROOT / "tests/vm/init", root / "init")
    (root / "init").chmod(0o755)
    module = subprocess.check_output(["modinfo", "-n", "overlay"], text=True).strip()
    with (root / "overlay.ko").open("wb") as stream:
        subprocess.run(["zstd", "-dc", module], stdout=stream, check=True)
    with initrd.open("wb") as stream:
        subprocess.run(
            ["cpio", "-o", "-H", "newc", "--quiet"],
            input="".join(str(p.relative_to(root)) + "\n" for p in root.rglob("*")),
            text=True,
            cwd=root,
            stdout=stream,
            check=True,
        )


def main():
    if "," in str(ROOT.parent):
        sys.exit("Use a checkout path without commas")
    if not KERNEL.is_file() or not os.access("/dev/kvm", os.W_OK):
        sys.exit("Local KVM and readable matching kernel required")
    endpoint = lab["docker"](
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    ).stdout.strip()
    if (
        not endpoint.startswith("unix://")
        or os.getenv("DOCKER_HOST", endpoint) != endpoint
    ):
        sys.exit("Local Docker required")
    with (
        tempfile.TemporaryDirectory(dir="/dev/shm", prefix="kp-media-") as tmp,
        tempfile.TemporaryDirectory(dir=ROOT.parent, prefix="kp-vm-") as work,
    ):
        folder = Path(work)
        initrd = folder / "boot"
        root = folder / "root"
        build(root, initrd)
        images = folder / "images"
        with images.open("wb") as output:
            subprocess.run(
                [
                    "docker",
                    "--host",
                    endpoint,
                    "save",
                    *[lab[n] for n in ("VW", "BAO", "PYTHON", "BROWSER")],
                ],
                stdout=output,
                check=True,
            )
        disks = [folder / "archive", Path(tmp) / "keys", Path(tmp) / "owner"]
        for disk in disks:
            with disk.open("xb") as f:
                f.truncate(64 * 1024 * 1024)
        run = secrets.token_hex(16)
        boots = set()
        for phase in ("source", "target"):
            cmd = [
                "qemu-system-x86_64",
                "-smbios",
                "type=1,product=KeyPloverLab",
                "-no-user-config",
                "-nodefaults",
                "-display",
                "none",
                "-monitor",
                "none",
                "-serial",
                "stdio",
                "-no-reboot",
                "-nic",
                "none",
                "-enable-kvm",
                "-cpu",
                "host",
                "-m",
                "3072",
                "-smp",
                "2",
                "-kernel",
                KERNEL,
                "-initrd",
                initrd,
                "-append",
                f"console=ttyS0 quiet panic=1 kp_phase={phase} kp_run={run}",
            ]
            for i, path in enumerate([images, *disks]):
                ro = "on" if not i or phase == "target" else "off"
                cmd += ["-drive", f"file={path},format=raw,if=virtio,readonly={ro}"]
            scratch = folder / "docker.img"
            with scratch.open("xb") as f:
                f.truncate(12 * 1024**3)
            subprocess.run(["mkfs.ext4", "-q", scratch], check=True)
            cmd += ["-drive", f"file={scratch},format=raw,if=virtio"]
            print("Booting", phase, flush=True)
            start = time.monotonic()
            result = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                timeout=300,
                check=True,
                text=True,
                errors="replace",
            )
            scratch.unlink()
            ids = re.findall(r"^KP_BOOT ([a-f0-9-]+)$", result.stdout, re.MULTILINE)
            for line in result.stdout.splitlines():
                if line.startswith(("PASS  ", "KP_", "Cleaned up")):
                    print(line, flush=True)
            if (
                len(ids) != 1
                or ids[0] in boots
                or "KP_DONE " + phase not in result.stdout.splitlines()
            ):
                sys.exit("Guest verification failed")
            boots.add(ids[0])
            print(
                f"PASS  {phase} guest exited in {time.monotonic() - start:.1f}s",
                flush=True,
            )


if __name__ == "__main__":
    main()
