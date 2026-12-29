"""Loopback-only, silent RC9 integration server. Run with this repository's Python."""

import logging
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    import uvicorn
    from fastapi.responses import FileResponse

    for key in list(os.environ):
        if key.startswith(("BAIJIAAN_", "LLM_", "FEISHU_", "HA_", "DASHSCOPE_", "OPENAI_")):
            del os.environ[key]
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1",
        LLM_API_BASE="http://127.0.0.1:1",
        BAIJIAAN_MODE="sim",
        BAIJIAAN_RATE_LIMIT_PER_MIN="240",
    )
    for build in ("staging", "rc7"):
        if (ROOT / "frontend" / build / "index.html").is_file():
            os.environ["BAIJIAAN_FRONTEND_DIR"] = "frontend/" + build
            break
    sys.path.insert(0, str(ROOT / "src"))
    with tempfile.TemporaryDirectory(prefix="bja-rc9-") as work:
        os.environ["BAIJIAAN_DB_PATH"] = str(Path(work) / "rc9.sqlite3")
        old = Path.cwd()
        os.chdir(work)
        try:
            # Do not persist model traces in the loopback rehearsal.
            logging.disable(logging.INFO)
            from baijiaan.api.app import app
            from baijiaan.config import get_settings

            assert not get_settings().has_real_llm_key and not get_settings().feishu_webhook_url
            files = ROOT / "frontend"

            @app.get("/lab/{filename}", include_in_schema=False)
            async def lab(filename: str):
                from fastapi import HTTPException

                if filename == "baijiaanApi.js":
                    target = files / filename
                elif filename in {"index.html", "examples.js", "fixtures.json"}:
                    target = files / "rc9-kit" / filename
                else:
                    raise HTTPException(404)
                return FileResponse(target, headers={"Cache-Control": "no-store"})

            print("RC9   http://127.0.0.1:18479/lab/index.html", flush=True)
            uvicorn.run(app, host="127.0.0.1", port=18479, access_log=False, log_level="warning", log_config=None)
        finally:
            logging.shutdown()
            os.chdir(old)


if __name__ == "__main__":
    main()
