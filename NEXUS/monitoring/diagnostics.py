"""Collects non-secret runtime diagnostics."""
import platform
import sys
def runtime_info():
    return {"python": sys.version.split()[0], "platform": platform.platform()}
