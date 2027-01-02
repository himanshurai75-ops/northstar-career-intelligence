"""Northstar v1.0 Windows launcher for an existing, configured installation."""
import ctypes
from backend.northstar.local_runtime import PORT, ORIGIN, configure
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from http.client import HTTPConnection, HTTPException

ROOT=Path(__file__).resolve().parent
LOCAL=ROOT/'.local'
LOG=LOCAL/'startup.log'


def probe(port):
    conn=HTTPConnection('127.0.0.1',port,timeout=2)
    try:
        for endpoint,status,field,value in [
                ('/health',200,'version','1.0'),
                ('/api/v1/analytics',401,'detail','Sign in again'),
                ('/ready',200,'status','ready')]:
            conn.request('GET',endpoint)
            response=conn.getresponse()
            data=json.loads(response.read(4096))
            if endpoint=='/health' and not data.get('apify_search'):
                return False
            if response.status!=status or data.get(field)!=value:
                return False
        return True
    except (OSError,ValueError,HTTPException,AttributeError):
        return False
    finally:
        conn.close()


def find_board():
    return ORIGIN+'/' if probe(PORT) else None


def start():
    python=ROOT/'.venv'/'Scripts'/'python.exe'
    for path in [python,ROOT/'launch.py',LOCAL/'development'/'private.json',
                 LOCAL/'development'/'data'/'PG_VERSION']:
        if not path.is_file():
            raise RuntimeError('Existing installation missing '+str(path))
    env=os.environ.copy()
    env['PATH']=str(ROOT/'pgsql'/'bin')+os.pathsep+env['PATH']
    with LOG.open('ab') as log:
        return subprocess.Popen([str(python),'-u',str(ROOT/'launch.py'),'start'],
            cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW)


def ready():
    deadline=time.monotonic()+120
    with (LOCAL/'startup.lock').open('a+b') as lock:
        while True:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError:
                if time.monotonic()>deadline:
                    raise TimeoutError('Another start is still in progress.')
                time.sleep(1)
        url=find_board()
        if url:
            return url
        import socket
        with socket.socket() as sock:
            try:
                sock.bind(('127.0.0.1',PORT))
            except OSError as exc:
                raise RuntimeError('Port 8102 is occupied by an older board or another app. No second server started.') from exc
        child=start()
        while time.monotonic()<deadline:
            time.sleep(1)
            url=find_board()
            if url:
                return url
            if child.poll() is not None:
                raise RuntimeError('Northstar stopped during startup.')
        raise TimeoutError('Northstar did not become ready within two minutes.')


if __name__=='__main__':
    configure()
    try:
        url=ready()
        if '--background' not in sys.argv:
            os.startfile('https://northstar-career-intelligence-cloud.vercel.app/#overview')
    except Exception as exc:
        try:
            with LOG.open('a',encoding='utf8') as out:
                print(time.ctime(),file=out)
                traceback.print_exc(file=out)
        finally:
            ctypes.windll.user32.MessageBoxW(None,('Port 8102 is already in use. The existing service was left running.' if 'Port 8102 is occupied' in str(exc) else 'Northstar could not open. Check '+str(LOG)),
                                             'Northstar Career Intelligence',16)
