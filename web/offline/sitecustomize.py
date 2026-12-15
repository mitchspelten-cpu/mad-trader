"""Regression guard, also inherited by CLI subprocesses. Asyncio needs local socket pairs."""
import os
import socket
import sys


def offline(event, args):
    if event.startswith("socket."):
        if event == "socket.__new__" and args[1] == socket.AF_UNIX:
            return
        os.write(2, b"Network operation blocked in offline regression suite\n")
        os._exit(88)


sys.addaudithook(offline)
