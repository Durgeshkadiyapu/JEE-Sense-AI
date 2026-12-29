"""Run from frontend after building. The real catalog is read-only. Attempts use a temporary DB."""
from pathlib import Path
import os, socket, sys, tempfile, threading, time, subprocess
import uvicorn

web=Path(__file__).resolve().parent
root=web.parent
sys.path.insert(0,str(root))
from app.api.v1.endpoints import mock
from app.main import app

from contextlib import ExitStack
with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
    fake=Path(tmp)/'output'/'source_question_bank'
    fake.mkdir(parents=True)
    # Shadow only database access, keeping the live catalog and image checks.
    import sqlite3
    from types import SimpleNamespace
    def isolated_connect(path,**kwargs):
        return sqlite3.connect(fake/"local_attempts.sqlite3", **kwargs)
    mock.sqlite3=SimpleNamespace(connect=isolated_connect)
    from app.api.v1.endpoints import simulator
    simulator.sweep=lambda:None
    simulator.sweep_accounts=lambda:None
    accounts="--accounts" in sys.argv
    if accounts:
        sys.path.insert(0,str(root/"tests"))
        from student_fixture import temporary_schema
        stack.enter_context(temporary_schema())
    sock=socket.socket()
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='warning'))
    thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:break
            time.sleep(.1)
        assert server.started
        subprocess.run(['node','checks/dashboard.mjs' if '--dashboard' in sys.argv else 'checks/journey.mjs' if '--journey' in sys.argv else ('checks/accounts.mjs' if accounts else 'checks/smoke.mjs')],cwd=web,check=True,env=dict(os.environ,JEE_ISOLATED='1',TEST_HOST=f'http://127.0.0.1:{port}'))
    finally:
        server.should_exit=True
        thread.join(10)

