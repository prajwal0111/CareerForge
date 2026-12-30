"""Local demo launcher. Keep the terminal open while using CareerForge."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from http.client import HTTPConnection

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
URL = "http://127.0.0.1:5173/"
PORTS = (8000, 5173)


def ready(port):
    client = HTTPConnection(HOST, port, timeout=2)
    try:
        client.request("GET", "/")
        response = client.getresponse()
        return response.status == 200 and b"CareerForge" in response.read(4096)
    except OSError:
        return False
    finally:
        client.close()


def main():
    node = shutil.which("node.exe")
    if not node:
        sys.exit("Node.js was not found on PATH.")
    for port in PORTS:
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind((HOST, port))
            except OSError:
                sys.exit(f"Port {port} is unavailable. If CareerForge is already open, visit {URL}")
    os.environ["CAREERFORGE_MODE"] = "test"
    children = []
    try:
        children.append(subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "app:app",
            "--app-dir", "backend", "--host", HOST, "--port", "8000", "--no-access-log"], cwd=ROOT))
        children.append(subprocess.Popen([node, "node_modules/vite/bin/vite.js",
            "--host", HOST, "--port", "5173", "--strictPort"], cwd=ROOT / "react-frontend"))
        deadline = time.monotonic() + 60
        while not all(ready(port) for port in PORTS):
            if any(p.poll() is not None for p in children) or time.monotonic() > deadline:
                sys.exit("CareerForge startup failed. Check the messages above.")
            time.sleep(.4)
        print("CareerForge ready at", URL, flush=True)
        print("Keep this window open. Ctrl+C stops the demo and clears temporary accounts.", flush=True)
        if "--no-browser" not in sys.argv:
            os.startfile(URL)
        while all(p.poll() is None for p in children):
            time.sleep(1)
        sys.exit("A CareerForge server stopped.")
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                child.wait()


if __name__ == "__main__":
    main()
