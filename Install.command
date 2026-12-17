#!/bin/zsh -f
set -eu
cd -- "$(dirname -- "$0")"
if ! /usr/bin/xcrun --find python3 >/dev/null 2>&1; then
    echo "Install Apple's Command Line Tools with xcode-select --install, then try again."
    exit 1
fi
exec /usr/bin/python3 -I -B tools/install.py "$@"
