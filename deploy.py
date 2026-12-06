#!/usr/bin/env python3
"""Upload an Audual overlay to the PYNQ board's Jupyter workspace over SSH.

By default the newest bitstream in ``src/hw/build`` is used, together with
its ``.hwh`` handoff file and a matching ``.dtbo`` (if one exists).  The
files are copied into the board's Jupyter notebook directory alongside a
small notebook that loads the overlay, so everything is ready to run from
JupyterLab at http://pynq:9090.

The board is reached through the SSH host alias ``pynq``::

    # ~/.ssh/config
    Host pynq
        HostName 192.168.2.99   # board IP
        User xilinx             # PYNQ default

Usage::

    python3 deploy.py                       # upload the current build
    python3 deploy.py --dtbo design.dtbo    # add a device tree overlay
    python3 deploy.py --run                 # upload and load the overlay
"""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
BUILD_DIR = PROJECT_ROOT / "src" / "hw" / "build"
DEFAULT_HOST = "pynq"
DEFAULT_USER = "xilinx"
DEFAULT_REMOTE_DIR = "/home/xilinx/jupyter_notebooks/audual"
JUPYTER_PORT = 9090


def _newest(paths):
    return max(paths, key=lambda path: path.stat().st_mtime)


def _display(path):
    try:
        return path.relative_to(PROJECT_ROOT)
    except ValueError:
        return path


def _existing(value, kind):
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        sys.exit(f"error: {kind} file not found: {path}")
    return path


def _paired(candidates, stem):
    """Return the candidate belonging to *stem*, if there is one."""
    names = [stem]
    if stem.endswith("_wrapper"):
        names.append(stem[: -len("_wrapper")])
    for name in names:
        matches = [path for path in candidates if path.stem == name]
        if matches:
            return _newest(matches)
    return None


def find_bitstream(explicit):
    if explicit:
        return _existing(explicit, "bitstream")
    candidates = list(BUILD_DIR.rglob("*.bit"))
    if not candidates:
        sys.exit(
            "error: no .bit file found under src/hw/build; "
            "build the hardware first or pass --bit"
        )
    return _newest(candidates)


def find_hwh(bitstream, explicit):
    if explicit:
        return _existing(explicit, "hwh")
    candidates = list(BUILD_DIR.rglob("*.hwh"))
    match = _paired(candidates, bitstream.stem)
    if match:
        return match
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        sys.exit(
            "error: no .hwh file found under src/hw/build; "
            "PYNQ needs it next to the bitstream (or pass --hwh)"
        )
    listed = ", ".join(str(_display(path)) for path in candidates)
    sys.exit(
        f"error: could not pair a .hwh file with {bitstream.name}; "
        f"pass --hwh (found: {listed})"
    )


def find_dtbo(bitstream, explicit):
    if explicit:
        return _existing(explicit, "dtbo")
    candidates = list(BUILD_DIR.rglob("*.dtbo"))
    match = _paired(candidates, bitstream.stem)
    if match:
        return match
    if candidates:
        print(
            f"warning: no .dtbo matches {bitstream.name}; uploading without one "
            "(optional; use --dtbo to choose)",
            file=sys.stderr,
        )
    return None


def stage(bitstream, hwh, dtbo, directory):
    """Copy the files under the bitstream's name; PYNQ matches by filename."""
    stem = bitstream.stem
    bit_name = f"{stem}{bitstream.suffix.lower()}"
    shutil.copyfile(bitstream, directory / bit_name)
    names = [bit_name]
    for source, suffix in ((hwh, ".hwh"), (dtbo, ".dtbo")):
        if source is not None:
            name = f"{stem}{suffix}"
            shutil.copyfile(source, directory / name)
            names.append(name)
    return bit_name, names


def make_notebook(bit_name, has_dtbo):
    stem = Path(bit_name).stem
    markdown = [
        "# Audual overlay\n",
        "\n",
        f"Uploaded by `deploy.py` from `{bit_name}`",
    ]
    if has_dtbo:
        markdown.append(f" with device tree overlay `{stem}.dtbo`")
    markdown.append(".\n\nRun the cell below to load it (this programs the FPGA).\n")

    comment = f"  # finds {stem}.hwh"
    if has_dtbo:
        comment += f" and {stem}.dtbo"
    code = [
        "from pynq import Overlay\n",
        "\n",
        f'overlay = Overlay("{bit_name}"){comment}\n',
        "overlay\n",
    ]

    return {
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": markdown},
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": code,
            },
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }


def _url_host(host):
    """Resolve an SSH alias to the host name used in the browser URL."""
    try:
        result = subprocess.run(
            ["ssh", "-G", host], capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return host
    for line in result.stdout.splitlines():
        key, _, value = line.partition(" ")
        if key.lower() == "hostname" and value:
            return value
    return host


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Upload an Audual bitstream and device tree overlay to the "
        "PYNQ board's Jupyter workspace over SSH."
    )
    parser.add_argument(
        "--bit", help="bitstream to upload (default: newest .bit in src/hw/build)"
    )
    parser.add_argument(
        "--dtbo", help="device tree overlay to upload (default: matching .dtbo)"
    )
    parser.add_argument(
        "--hwh", help="hardware handoff file (default: matching .hwh in the build)"
    )
    parser.add_argument(
        "--host", default=DEFAULT_HOST, help=f"SSH host or alias (default: {DEFAULT_HOST})"
    )
    parser.add_argument(
        "--user", default=DEFAULT_USER, help=f"SSH user on the board (default: {DEFAULT_USER})"
    )
    parser.add_argument(
        "--dir",
        default=DEFAULT_REMOTE_DIR,
        help=f"remote Jupyter directory (default: {DEFAULT_REMOTE_DIR})",
    )
    parser.add_argument(
        "--run", action="store_true", help="execute the notebook on the board after uploading"
    )
    parser.add_argument(
        "--no-notebook", action="store_true", help="only upload the files"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the SSH/SCP commands without running them"
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.run and args.no_notebook:
        sys.exit("error: --run needs the generated notebook (drop --no-notebook)")

    bitstream = find_bitstream(args.bit)
    hwh = find_hwh(bitstream, args.hwh)
    dtbo = find_dtbo(bitstream, args.dtbo)

    print(f"Bitstream: {_display(bitstream)}")
    print(f"Handoff  : {_display(hwh)}")
    print(f"Overlay  : {_display(dtbo) if dtbo else '(none; optional for PYNQ)'}")

    stem = bitstream.stem
    if hwh.stem != stem:
        print(
            f"note: uploading {hwh.name} as {stem}.hwh "
            "(PYNQ matches files by name)",
            file=sys.stderr,
        )
    if dtbo and dtbo.stem != stem:
        print(
            f"note: uploading {dtbo.name} as {stem}.dtbo",
            file=sys.stderr,
        )

    destination = f"{args.user}@{args.host}" if args.user else args.host
    remote_dir = args.dir.rstrip("/")

    # Reuse one SSH connection so password auth is requested only once.
    ssh_options = []
    control_dir = None
    if not args.dry_run and os.name == "posix":
        control_dir = tempfile.mkdtemp(prefix="audual-ssh-")
        control_path = str(Path(control_dir) / "control")
        ssh_options = [
            "-o", "ControlMaster=auto",
            "-o", f"ControlPath={control_path}",
            "-o", "ControlPersist=120",
        ]

    def run(command):
        print("+", " ".join(shlex.quote(str(part)) for part in command))
        if args.dry_run:
            return
        try:
            subprocess.run(command, check=True)
        except FileNotFoundError:
            sys.exit(f"error: {command[0]} not found (install an OpenSSH client)")
        except subprocess.CalledProcessError as exc:
            if exc.returncode == 255:
                sys.exit(
                    f"error: could not connect to '{args.host}'. Configure it in "
                    "~/.ssh/config, check the board is up, and try 'ssh "
                    f"{args.host}' first."
                )
            sys.exit(exc.returncode)

    try:
        with tempfile.TemporaryDirectory(prefix="audual-deploy-") as tmp:
            staging = Path(tmp)
            bit_name, uploads = stage(bitstream, hwh, dtbo, staging)
            notebook = None
            if not args.no_notebook:
                notebook = f"{stem}.ipynb"
                (staging / notebook).write_text(
                    json.dumps(make_notebook(bit_name, dtbo is not None), indent=1)
                    + "\n",
                    encoding="utf-8",
                )
                uploads.append(notebook)

            run(
                [
                    "ssh",
                    *ssh_options,
                    destination,
                    f"mkdir -p {shlex.quote(remote_dir)}",
                ]
            )
            run(
                [
                    "scp",
                    *ssh_options,
                    *[str(staging / name) for name in uploads],
                    f"{destination}:{remote_dir}/",
                ]
            )

            print()
            print(f"Uploaded to {args.host}:{remote_dir}/")
            for name in uploads:
                print(f"  {name}")

            if notebook:
                url = (
                    f"http://{_url_host(args.host)}:{JUPYTER_PORT}"
                    f"/notebooks/{Path(remote_dir).name}/{notebook}"
                )
                print(f"\nOpen: {url}")

            if args.run:
                print("\nExecuting the notebook on the board...")
                command = (
                    f"cd {shlex.quote(remote_dir)} && "
                    "jupyter nbconvert --to notebook --execute --inplace "
                    f"--ExecutePreprocessor.timeout=180 {shlex.quote(notebook)}"
                )
                run(["ssh", *ssh_options, destination, command])
                print("Overlay loaded on the board.")
    finally:
        if control_dir:
            subprocess.run(
                ["ssh", *ssh_options, "-O", "exit", destination],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            shutil.rmtree(control_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
