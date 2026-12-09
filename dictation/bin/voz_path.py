#!/usr/bin/env python3
# sys.path para scripts del repo: este bin/ + ~/.local/bin real (hypr-dicta: voz_aviso, voz_texto, …).
# Usa pwd (no expanduser): los tests cambian HOME a un temp.
import os
import sys


def ensure():
    aqui = os.path.dirname(os.path.abspath(__file__))
    if aqui not in sys.path:
        sys.path.insert(0, aqui)
    try:
        import pwd
        local = os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".local", "bin")
    except Exception:
        local = os.path.expanduser("~/.local/bin")
    hermano = os.path.normpath(os.path.join(aqui, "..", "..", "dictation", "bin"))  # módulos de dictation en el mismo repo
    if os.path.isdir(hermano) and hermano not in sys.path:
        sys.path.insert(sys.path.index(aqui) + 1, hermano)
    if local not in sys.path:
        # Después de este bin/: una copia vieja instalada ahí no puede tapar el módulo del repo.
        sys.path.insert(sys.path.index(aqui) + 1, local)


ensure()
