#!/usr/bin/env python3
"""CLI fina sobre flow_lexa.modo_audio (convivencia dictado/llamada/Lexa).

Uso:
  voz_modo_audio.py tomar lexa [escuchando|pensando|hablando]
  voz_modo_audio.py soltar lexa
  voz_modo_audio.py puede lexa
  voz_modo_audio.py esperar-dictado [segundos]
  voz_modo_audio.py marcar-lexa [inicio] [fin]
  voz_modo_audio.py resumen
"""
from __future__ import annotations

import os
import sys
import time


def _boot():
    root = (os.environ.get("LEXA_AGENT_ROOT") or "").strip()
    if not root:
        # voice/bin → lexa-agent
        aqui = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        if os.path.isdir(os.path.join(aqui, "app", "flow_lexa")):
            root = aqui
    if not root:
        # Instalado en ~/.local/bin (o Hyprland sin la variable): repo vivo de Lexa.
        try:
            with open(os.path.expanduser("~/.config/voz/repo"), encoding="utf-8") as f:
                guardada = f.read().strip()
        except OSError:
            guardada = ""
        for casa in (guardada, os.path.expanduser("~/lexa-agent")):
            if casa and os.path.isdir(os.path.join(casa, "app", "flow_lexa")):
                root = casa
                break
    if root:
        app = os.path.join(root, "app")
        if app not in sys.path:
            sys.path.insert(0, app)
    from flow_lexa import modo_audio  # noqa: E402
    return modo_audio


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    m = _boot()
    cmd = argv[0]
    if cmd == "tomar":
        modo = argv[1] if len(argv) > 1 else m.MODO_LEXA
        fase = argv[2] if len(argv) > 2 else m.FASE_ESCUCHANDO
        try:
            m.tomar(modo, fase=fase if modo == m.MODO_LEXA else None)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 1
        return 0
    if cmd == "soltar":
        modo = argv[1] if len(argv) > 1 else m.MODO_LEXA
        m.soltar(modo)
        return 0
    if cmd == "puede":
        modo = argv[1] if len(argv) > 1 else m.MODO_LEXA
        ok, aviso = m.puede_tomar(modo)
        if aviso:
            print(aviso)
        return 0 if ok else 1
    if cmd == "esperar-dictado":
        t = float(argv[1]) if len(argv) > 1 else m.ESPERA_DICTADO_S
        return 0 if m.esperar_dictado(t) else 1
    if cmd == "marcar-lexa":
        t0 = float(argv[1]) if len(argv) > 1 else time.time()
        t1 = float(argv[2]) if len(argv) > 2 else t0
        m.marcar_lexa_en_llamada(t0, t1)
        return 0
    if cmd == "resumen":
        print(m.resumen_ui().get("texto") or "Listo")
        return 0
    if cmd == "limpiar":
        m.limpiar_muertos()
        return 0
    print(f"comando desconocido: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
