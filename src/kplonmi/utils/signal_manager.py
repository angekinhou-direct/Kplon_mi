#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 09:38:57 2026

@author: hounsousamuel
"""


import sys, signal, threading

def signal_manager(func, *args, **kwargs):
    def function(sig, frame):
        func(sig, frame, *args, **kwargs)
        # os.kill(os.getpid(), 9)
        # os._exit(0)
        sys.exit(0)
    
    def make_chained(ancien):
        # "ancien" est capturé ici, une fois pour toutes, AVANT le remplacement
        def chained(sig, frame):
            # 1. on exécute l'ancien handler s'il existe et si c'est callable
            #    (signal.SIG_DFL et signal.SIG_IGN ne sont pas "callable")
            #    ⚠️ le handler par défaut de Python lève KeyboardInterrupt,
            #    donc on protège l'appel pour ne pas casser la chaîne
            if callable(ancien):
                try:
                    ancien(sig, frame)
                except BaseException as e:
                    print(f"(ancien handler a levé {e!r}, on continue quand même)")

            # 2. puis on exécute le nouveau
            function(sig, frame)

        return chained

    if threading.current_thread() is threading.main_thread():
        for sig in (
            [signal.SIGINT, signal.SIGTERM]
            + ([signal.SIGQUIT] if sys.platform != "win32" else [])
        ):
            ancien = signal.getsignal(sig)   # on lit l'ancien AVANT
            signal.signal(sig, make_chained(ancien))  # puis on remplace