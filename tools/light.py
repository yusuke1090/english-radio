"""重い処理で PC（VS Code）が落ちないようにする。

import して ensure() を呼ぶと、そのスクリプトを自分で動かし直す:
優先度を最低にし（nice 19・ionice idle）、メモリは5GBまで（超えたらこの処理だけが止まり、VS Code は守られる）。
メモリ15GBのこの PC で、曲作りが7〜8GB使って VS Code が落ちたことがあるため。
"""
import os
import shutil
import sys

LIMIT = "5G"


def ensure(limit=LIMIT):
    if os.environ.get("ER_LIGHT") == "1":
        return
    os.environ["ER_LIGHT"] = "1"
    os.environ["PYTHONUNBUFFERED"] = "1"
    cmd = [sys.executable, *sys.argv]
    if shutil.which("systemd-run"):
        cmd = ["systemd-run", "--user", "--scope", "--quiet", "-p", f"MemoryMax={limit}", "-p", "MemorySwapMax=0",
               "nice", "-n", "19", "ionice", "-c", "3", *cmd]
        os.execvp(cmd[0], cmd)
    os.nice(19)  # systemd-run がなければ優先度だけ下げる
