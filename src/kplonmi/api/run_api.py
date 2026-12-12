#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 09:13:18 2026

@author: hounsousamuel
"""

import sys
import time
from kplonmi.api.main_api import app
from kplonmi.api.state import start, stop
from kplonmi.configs.config import API_HOST, API_PORT
from kplonmi.utils.signal_manager import signal_manager

class DebugRun:
    app = None

def run():
    thread, server = start(app, host=API_HOST, port=API_PORT)
    thread.start()
    time.sleep(2)
    DebugRun.app = app
    
    def signal_handler(sig, frame):
        print('Signal envoyé : ', sig)
        server.should_exit = True
        stop(thread, 2)
        sys.exit(0)
        
    signal_manager(signal_handler)
    
    print('API lancé à : ', time.ctime())
    start_time = time.time()
    
    while True:
        try:
            time.sleep(1)
            elapsed = time.time() - start_time
            print(
                f'API lancé depuis :  {elapsed:.2f} {"seconde" if elapsed < 2 else "secondes"} ({elapsed / 60 :.2f} {"minute" if elapsed / 60 < 2 else "minutes"})',
                end="\r"
            )
            
        except KeyboardInterrupt:
            print('Interruption , sortie !')
            break
        
        except Exception:
            break
        
    print('Fermeture API à : ', time.ctime())
    
    return app
    
if __name__ == '__main__':
    run()
    
