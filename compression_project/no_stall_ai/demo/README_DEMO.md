# NoStall AI Demo Bundle

This bundle lets you launch the FastAPI server and Streamlit dashboard without typing CLI commands.

## Quick Start

1. Ensure Python 3.10+ is installed on the machine.
2. Unzip the project and open the `demo` folder.
3. Choose the launcher for your platform:
   - **Windows**: double-click `start_demo.bat`.
   - **macOS**: double-click `start_demo.command` (you may need to run `chmod +x start_demo.command` once).
   - **Linux**: run `start_demo.sh` from a terminal (`chmod +x start_demo.sh` may be required).

The first run creates an isolated virtual environment in `demo/.venv`, installs required packages, and then starts:
- `uvicorn` (FastAPI server) at `http://127.0.0.1:8000`
- Streamlit dashboard at `http://127.0.0.1:8501`

A browser tab opens automatically. Press `Ctrl+C` in the launcher window to stop the demo.

## Files

- `start_demo.py` – orchestrates environment setup and process launch.
- `start_demo.bat` / `.command` / `.sh` – convenience wrappers per platform.
- `requirements-demo.txt` – pinned demo dependencies installed into `.venv`.

## Notes

- Subsequent runs reuse the existing `.venv`, so startup is much faster.
- If you need to refresh dependencies, delete the `demo/.venv` folder and rerun the launcher.
- The demo installs the project in editable mode (`pip install -e .`), so code changes in the repo are reflected immediately in the running demo.
