@echo off
setlocal
cd /d "%~dp0"
echo Open http://127.0.0.1:18480/demo/ after startup. Ctrl+C stops the demo.
uv run --frozen --python 3.12 python scripts/serve_stage.py
if errorlevel 1 pause
