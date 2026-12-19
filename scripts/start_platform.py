"""
JEE SENSE AI — Full-Stack Platform Launcher.
Launches the FastAPI backend and Streamlit dashboard together.
Usage:
    python scripts/start_platform.py --api-only
    python scripts/start_platform.py --ui-only
    python scripts/start_platform.py (runs both)
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def start_backend():
    print("[*] Starting FastAPI Backend on http://127.0.0.1:8000 ...")
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
        cwd=str(PROJECT_ROOT)
    )


def start_frontend():
    print("[*] Starting Streamlit Dashboard on http://127.0.0.1:8501 ...")
    return subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app/ui/dashboard.py", "--server.port", "8501", "--server.headless", "true"],
        cwd=str(PROJECT_ROOT)
    )


def main():
    parser = argparse.ArgumentParser(description="Launch JEE Sense AI Platform")
    parser.add_argument("--api-only", action="store_true", help="Launch only FastAPI backend")
    parser.add_argument("--ui-only", action="store_true", help="Launch only Streamlit dashboard")
    args = parser.parse_args()

    processes = []
    try:
        if args.api_only:
            p = start_backend()
            processes.append(p)
            p.wait()
        elif args.ui_only:
            p = start_frontend()
            processes.append(p)
            p.wait()
        else:
            p_api = start_backend()
            processes.append(p_api)
            time.sleep(2)
            p_ui = start_frontend()
            processes.append(p_ui)
            print("\n" + "=" * 70)
            print("🚀 JEE SENSE AI PLATFORM IS LIVE!")
            print("   FastAPI Swagger Docs: http://127.0.0.1:8000/docs")
            print("   Interactive Dashboard: http://127.0.0.1:8501")
            print("=" * 70 + "\n")
            p_ui.wait()
    except KeyboardInterrupt:
        print("\n[!] Shutting down platform...")
        for p in processes:
            p.terminate()


if __name__ == "__main__":
    main()
