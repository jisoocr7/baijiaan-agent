"""One-command clean deployment of baijiaan-agent to the Aliyun ECS server.

Usage:
    uv run python scripts/deploy_ecs.py --host 47.110.151.209
    uv run python scripts/deploy_ecs.py --host 47.110.151.209 --sync-env
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import time

import httpx

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(cmd: list[str], *, input_text: str | None = None) -> None:
    if input_text is not None:
        raw = input_text.replace("\r\n", "\n").encode("utf-8")
        proc = subprocess.run(cmd, input=raw)
    else:
        proc = subprocess.run(cmd)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}")


def build_archive(dst: pathlib.Path) -> int:
    include_files = [
        "pyproject.toml",
        "ecosystem_assets/confirm-then-escalate-skill/scripts/escalation_engine.py",
        "uv.lock",
        "README.md",
        "docs/api_contract_v1.md",
        "scripts/smoke_test_backend.py",
    ]
    with tarfile.open(dst, "w:gz") as tf:
        for rel in include_files:
            p = REPO_ROOT / rel
            if p.exists():
                tf.add(p, arcname=rel)
        for folder in ("src", "frontend"):
            fdir = REPO_ROOT / folder
            if fdir.exists():
                for p in fdir.rglob("*"):
                    if (
                        p.is_file()
                        and "__pycache__" not in p.parts
                        and "node_modules" not in p.parts
                        and p.suffix != ".pyc"
                    ):
                        tf.add(p, arcname=str(p.relative_to(REPO_ROOT)).replace("\\", "/"))
    return dst.stat().st_size


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy baijiaan-agent to Aliyun ECS")
    parser.add_argument("--host", required=True, help="ECS public IP or hostname")
    parser.add_argument("--user", default="root")
    parser.add_argument("--key", default=str(pathlib.Path.home() / ".ssh" / "baijiaan_ecs"))
    parser.add_argument("--remote-dir", default="/opt/baijiaan-agent")
    parser.add_argument("--sync-env", action="store_true", help="Also upload local .env securely (chmod 600)")
    args = parser.parse_args()

    if args.remote_dir != "/opt/baijiaan-agent":
        parser.error("Unexpected application directory")
    target = f"{args.user}@{args.host}"
    with tempfile.TemporaryDirectory() as td:
        archive = pathlib.Path(td) / "baijiaan-deploy.tar.gz"
        size = build_archive(archive)
        print(f"[1/4] Packaged clean archive ({size} bytes)")

        print(f"[2/4] Uploading archive to {target}...")
        run(["scp", "-i", args.key, str(archive), f"{target}:{args.remote_dir}/baijiaan-deploy.tar.gz"])

        if args.sync_env:
            print("[2.5/4] Syncing .env securely (chmod 600)...")
            run(["scp", "-i", args.key, str(REPO_ROOT / ".env"), f"{target}:{args.remote_dir}/.env"])

    print("[3/4] Extracting, updating editable install, and restarting baijiaan.service...")
    remote_bash = f"""set -e
mkdir -p {args.remote_dir}/data {args.remote_dir}/logs
tar -xzf {args.remote_dir}/baijiaan-deploy.tar.gz -C {args.remote_dir}
rm -f {args.remote_dir}/baijiaan-deploy.tar.gz
if [ -f {args.remote_dir}/.env ]; then
  sed -i 's/\\r$//' {args.remote_dir}/.env
  chmod 600 {args.remote_dir}/.env
fi
cd {args.remote_dir}
if [ ! -x .venv/bin/python ]; then
  /root/.local/bin/uv venv .venv --python 3.12
  /root/.local/bin/uv pip install --python .venv/bin/python \
    --index-url http://mirrors.cloud.aliyuncs.com/pypi/simple/ \
    --allow-insecure-host mirrors.cloud.aliyuncs.com \
    -e . "openjiuwen==0.1.21"
fi
systemctl restart baijiaan
sleep 6
systemctl is-active baijiaan
"""
    run(["ssh", "-i", args.key, target, "bash -s"], input_text=remote_bash)

    print("[4/4] Verifying public /health endpoint...")
    health_url = f"http://{args.host}:8000/health"
    for attempt in range(1, 7):
        try:
            r = httpx.get(health_url, trust_env=False, timeout=8.0)
            if r.is_success:
                print("DEPLOY_OK ->", r.json())
                return
        except Exception:
            pass
        time.sleep(2)
    print("ERROR: /health did not respond in time", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
