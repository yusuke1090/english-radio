#!/bin/sh
# 曲作り（tools/songs.py）を、PC が重くならないように動かす: 優先度を下げ、メモリは5GBまで
# 例: tools/songs.sh            まだない曲を全部作る
#     tools/songs.sh --check    できた曲がどう聞こえるかを書き出す
cd "$(dirname "$0")/.." || exit 1
exec systemd-run --user --scope --quiet -p MemoryMax=5G -p MemorySwapMax=0 \
  nice -n 19 ionice -c 3 env PYTHONUNBUFFERED=1 \
  "$HOME/.local/share/ace-step-1.5/.venv/bin/python" tools/songs.py "$@"
