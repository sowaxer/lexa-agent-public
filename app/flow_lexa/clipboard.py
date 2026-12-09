"""Copiar con wl-copy (o FLOW_LEXA_WL_COPY en tests). Sin stub, los tests no tocan el clipboard real."""
import os
import subprocess

from flow_lexa.paths import es_test, wl_copy_cmd


def copiar(texto):
    cmd = wl_copy_cmd()
    if es_test() and not os.environ.get("FLOW_LEXA_WL_COPY"):
        return False
    try:
        r = subprocess.run(
            [cmd],
            input=(texto or "").encode("utf-8"),
            timeout=3,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
