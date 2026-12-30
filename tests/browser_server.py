"""Disposable loopback fixture for browser.mjs. Run from repository root."""
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["CAREERFORGE_MODE"] = "test"
sys.path.insert(0, str(Path("backend").resolve()))
import uvicorn
from app import app
from database import engine

if engine.url.database != ":memory:":
    raise RuntimeError("Expected disposable SQLite")


class Assets(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=".careerforge-check")

    def log_message(self, *args):
        pass


class Fixture(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets)
        if self.started:
            print("READY", flush=True)


def control():
    for line in sys.stdin:
        if line.strip() == "grant":
            with engine.begin() as db:
                db.exec_driver_sql("INSERT INTO admins SELECT id FROM users WHERE email='manager@example.com'")
            print("GRANTED", flush=True)
        else:
            break
    server.should_exit = True


with ThreadingHTTPServer(("127.0.0.1", 5173), Assets) as assets:
    threading.Thread(target=assets.serve_forever, daemon=True).start()
    server = Fixture(uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="error"))
    threading.Thread(target=control, daemon=True).start()
    try:
        server.run()
    finally:
        assets.shutdown()
        engine.dispose()
        print("STOPPED", flush=True)
