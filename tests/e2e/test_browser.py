"""Chrome smoke test with real HTTP, JWT, SQLite and PDF. Stub Temporal and inference."""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from websockets.sync.client import connect


def wait(check):
    for _ in range(150):
        if check():
            return
        time.sleep(0.1)
    raise AssertionError("Browser condition timed out")


def browser(base, folder, password, context):
    executable = (os.getenv("CHROME_PATH") or shutil.which("google-chrome") or
                  shutil.which("chromium") or r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    profile = folder / "chrome"
    process = subprocess.Popen([executable, "--headless", "--no-first-run", "--disable-background-networking",
                                "--user-data-dir=" + str(profile), "--remote-debugging-port=0", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = profile / "DevToolsActivePort"
        wait(port_file.exists)
        port = int(port_file.read_text().splitlines()[0])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json") as response:
            page = next(p for p in json.load(response) if p["type"] == "page")
        with connect(page["webSocketDebuggerUrl"]) as ws:
            def call(method, **params):
                ws.send(json.dumps(dict(id=1, method=method, params=params)))
                while True:
                    response = json.loads(ws.recv(timeout=10))
                    if response.get("id") == 1:
                        assert "error" not in response, method
                        return response["result"]

            def js(expression):
                result = call("Runtime.evaluate", expression=expression, returnByValue=True)
                assert "exceptionDetails" not in result
                return result["result"].get("value")

            call("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(folder))
            call("Page.navigate", url=base)
            wait(lambda: js("typeof showReports==='function'"))

            def login():
                js("$('username').value='mehmet'; $('password').value=" + json.dumps(password) +
                   "; $('signin').requestSubmit()")
                wait(lambda: js("!$('workspace').hidden"))

            login()
            js("$('message').value='<img src=x>'; $('composer').requestSubmit()")
            wait(lambda: js("!!document.querySelector('#messages .line strong')"))
            assert js("!document.querySelector('#messages img')")
            js("$('reportTab').click()")
            wait(lambda: js("!!document.querySelector('.pending')"))
            assert js("$('cards').textContent.includes('murat')")
            for width in [1366, 768, 390, 320]:
                call("Emulation.setDeviceMetricsOverride", width=width, height=840, deviceScaleFactor=1, mobile=False)
                assert js("document.body.scrollWidth<=innerWidth && $('reports').scrollWidth<=$('reports').clientWidth")
            js("document.querySelector('.pending button').click()")
            assert js("$('decision').open && document.activeElement.id==='cancel'")
            for kind in ["keyDown", "keyUp"]:
                call("Input.dispatchKeyEvent", type=kind, key="Escape", windowsVirtualKeyCode=27)
            wait(lambda: js("!$('decision').open"))
            js("document.querySelector('.pending button').click(); $('confirm').click()")
            wait(lambda: js("!!document.querySelector('.FINALIZING')"))
            assert js("!document.querySelector('.card .primary')")
            context["status"] = "FINALIZATION_FAILED"
            wait(lambda: js("!!document.querySelector('.FINALIZATION_FAILED')"))
            js("document.querySelector('.card button').click()")
            wait(lambda: js("$('preview').open && $('pdf').src.startsWith('blob:')"))
            js("$('save').click()")
            wait(lambda: bool(list(folder.glob("*.pdf"))))
            assert next(folder.glob("*.pdf")).read_bytes().startswith(b"%PDF")
            js("$('closePdf').click()")
            assert js("session.urls.size===0 && !localStorage.length && !sessionStorage.length")
            js("$('logout').click()")
            assert js("session===null && !$('cards').children.length")
            login()
            js("session.token='invalid'; $('reportTab').click()")
            wait(lambda: js("session===null && $('loginError').textContent.includes('expired')"))
            call("Browser.close")
            print("PASS login, safe chat, polling, responsive cards, modal, blob preview, download, logout and 401")
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        folder = Path(directory)
        os.environ.update(JWT_SECRET_KEY=secrets.token_hex(32), LOG_LEVEL="WARNING",
                          DATABASE_URL="sqlite:///" + (folder / "browser.db").as_posix())
        import api
        from database import engine
        from scripts import seed_db
        from scripts.init_db import init_db
        from report_service import build_stock_report
        from report_generator import generate_stock_report_pdf

        init_db()
        password = secrets.token_urlsafe(20)
        with patch.object(seed_db, "getpass", return_value=password):
            seed_db.seed_countries()
            seed_db.seed_warehouses()
            seed_db.seed_users()
        report_id = "stock-report-" + str(uuid4())
        api.create_report_record(report_id, 1, 1, 30)
        report = build_stock_report("TR-IST-001", 30, [])
        generate_stock_report_pdf(report, str(folder / "reports" / (report_id + ".pdf")))
        context = {"warehouse_code": "TR-IST-001", "status": "PENDING_APPROVAL"}

        async def decide(**kwargs):
            assert kwargs["approved"] and kwargs["report_id"] == report_id
            context["status"] = "FINALIZING"

        with socket.socket() as sock, patch.object(api, "__file__", str(folder / "api.py")), \
             patch.object(api, "run_agent", return_value="**Safe** <img src=x>"), \
             patch.object(api.temporal_client, "get_report_context", return_value=context), \
             patch.object(api.temporal_client, "submit_report_approval", decide):
            sock.bind(("127.0.0.1", 0))
            server = uvicorn.Server(uvicorn.Config(api.app, log_level="warning", access_log=False))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                wait(lambda: server.started)
                browser(f"http://127.0.0.1:{sock.getsockname()[1]}/", folder, password, context)
            finally:
                server.should_exit = True
                thread.join(10)
                engine.dispose()


if __name__ == "__main__":
    main()
