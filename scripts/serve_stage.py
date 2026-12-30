"""Start the three-screen demo in a clean, loopback-only environment."""
import argparse
import logging
import os
from pathlib import Path
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description="百家安三端联动")
    parser.add_argument("--port", type=int, default=18480, choices=None)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("请选择 1024 到 65535 的可用端口")
    root = Path(__file__).resolve().parents[1]
    if not (root / "frontend/stage/index.html").is_file():
        parser.error("缺少 frontend/stage，需使用完整源码仓库")
    sys.path.insert(0, str(root / "src"))
    for name in list(os.environ):
        if name.startswith(("BAIJIAAN_", "LLM_", "FEISHU_", "HA_", "DASHSCOPE_", "OPENAI_")):
            del os.environ[name]
    previous = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="baijiaan-stage-") as folder:
        os.environ.update(
            PYTHON_DOTENV_DISABLED="1",
            BAIJIAAN_MODE="sim",
            BAIJIAAN_DB_PATH=str(Path(folder) / "stage.sqlite3"),
            BAIJIAAN_RATE_LIMIT_PER_MIN="500",
            BAIJIAAN_FRONTEND_DIR="frontend/stage",
            LLM_API_BASE="http://127.0.0.1:1",
        )
        try:
            os.chdir(folder)
            logging.disable(logging.INFO)
            import uvicorn
            from baijiaan.api.app import app

            print(f"百家安三端联动  http://127.0.0.1:{args.port}/demo/", flush=True)
            uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False,
                        proxy_headers=False, timeout_graceful_shutdown=3)
        finally:
            logging.shutdown()
            os.chdir(previous)


if __name__ == "__main__":
    main()
