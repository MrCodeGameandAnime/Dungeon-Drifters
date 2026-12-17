"""CPython reference host for the N0 wire protocol, not a gameplay implementation."""

import sys
from pathlib import Path

native = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(native / "python"))
sys.path.insert(0, str(native.parent / "src"))

from dd_native_bridge import dispatch

for line in sys.stdin:
    print("DD_NATIVE_RESPONSE|" + dispatch(line), flush=True)
