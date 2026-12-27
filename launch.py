"""Local Windows entry point for the portable distribution."""
import socket,threading,webbrowser,os
from pathlib import Path
import uvicorn
from datasurvive.web import api

def main():
    os.chdir(Path(__file__).resolve().parent)
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
        url=f'http://127.0.0.1:{port}/'
        print('DataSurvive',url,'Keep this window open. Press Ctrl+C to stop.',flush=True)
        if '--no-browser' not in __import__('sys').argv:
            threading.Timer(1,webbrowser.open,args=(url,)).start()
        uvicorn.Server(uvicorn.Config(api,host='127.0.0.1',port=port)).run(sockets=[s])
if __name__=='__main__': main()
