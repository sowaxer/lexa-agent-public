"""Modelo local de transcripción (Parakeet): chequeo, doctor, error claro y descarga inyectada.
Todo con dirs falsos: nunca toca ~/.cache/huggingface ni el venv real de hyprwhspr."""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["FLOW_LEXA_TEST"] = "1"
os.environ.setdefault("FLOW_LEXA_IDIOMA", "es")

CLAVES = ("HOME", "HF_HUB_CACHE", "HF_HOME", "XDG_CACHE_HOME", "FLOW_LEXA_HYPRWHSPR_PYTHON",
          "FLOW_LEXA_FAKE_ASR")


class _Falso:
    def __init__(self, tmp, venv=True, modelo=True):
        self.tmp = Path(tmp)
        self.venv, self.modelo = venv, modelo

    def __enter__(self):
        self.guardado = {k: os.environ.get(k) for k in CLAVES}
        home = self.tmp / "home"
        home.mkdir(exist_ok=True)
        os.environ["HOME"] = str(home)
        for k in ("HF_HOME", "XDG_CACHE_HOME", "FLOW_LEXA_HYPRWHSPR_PYTHON", "FLOW_LEXA_FAKE_ASR"):
            os.environ.pop(k, None)
        os.environ["HF_HUB_CACHE"] = str(self.tmp / "hub")
        from flow_lexa import transcribir
        self.transcribir = transcribir
        transcribir._modelo = None
        if self.venv:
            (home / ".local/share/hyprwhspr/venv" / transcribir.VENV_SITE / "onnx_asr").mkdir(parents=True)
        if self.modelo:
            snap = (self.tmp / "hub" / "models--istupakov--parakeet-tdt-0.6b-v3-onnx"
                    / "snapshots" / "abc")
            snap.mkdir(parents=True)
            for a in transcribir._MODELO_ARCHIVOS:
                (snap / a).write_bytes(b"x")
        return self

    def __exit__(self, *a):
        for k, v in self.guardado.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_estado_modelo():
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t) as f:
            assert f.transcribir.modelo_local_listo() and f.transcribir.modelo_local_estado() == "ok"
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t, modelo=False) as f:
            assert f.transcribir.modelo_local_estado() == "sin_modelo"
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t, venv=False) as f:
            assert f.transcribir.modelo_local_estado() == "sin_venv"


def test_venv_instalador_oficial_nuevo():
    """hyprwhspr oficial >=1.58: sin venv/, el backend vive donde dice current.json (otro Python 3.x)."""
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t, venv=False) as f:
            from flow_lexa import paths
            base = Path(t) / "home/.local/share/hyprwhspr"
            env = base / "environments/backend-abc"
            (env / "bin").mkdir(parents=True)
            (env / "bin/python").write_text("")
            (env / "lib/python3.13/site-packages/onnx_asr").mkdir(parents=True)
            (base / "current.json").write_text(json.dumps({"backend": {"path": str(env)}}))
            assert paths.hyprwhspr_venv_python() == env / "bin/python"
            assert f.transcribir.modelo_local_estado() == "ok"
            (base / "current.json").write_text("{roto")
            assert f.transcribir.modelo_local_estado() == "sin_venv"


def test_venv_respeta_home():
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t):
            from flow_lexa import paths
            assert str(paths.hyprwhspr_venv_python()).startswith(str(Path(t) / "home"))


def test_doctor_marca_modelo():
    from flow_lexa import doctor
    for kw, estado, arreglo in ((dict(modelo=False), "aviso", "modelo_local"),
                                (dict(venv=False, modelo=False), "aviso", None),
                                (dict(), "ok", None)):
        with tempfile.TemporaryDirectory() as t:
            with _Falso(t, **kw):
                out = io.StringIO()
                doctor.cmd_doctor(["--json"], filas=[], audio_fn=lambda: ("ok", "ok"),
                                  run=lambda c: (1, ""), which_fn=lambda n: "/x", out=out)
                it = {i["id"]: i for i in json.loads(out.getvalue())["items"]}["modelo_local"]
                assert it["estado"] == estado and it["arreglo"] == arreglo
                if estado == "aviso" and arreglo:
                    assert "670" in it["detalle"] and "--arreglar" in it["accion"]


def test_grabacion_sin_modelo_da_mensaje_claro():
    from flow_lexa.util import error_humano
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t, modelo=False) as f:
            try:
                f.transcribir._cargar_modelo()
                assert False, "debió fallar"
            except f.transcribir.ModeloLocalFaltante as e:
                msg = error_humano(e)
            assert "Falta el modelo" in msg and "lexa doctor --arreglar" in msg and "670" in msg
            assert "No pude terminar" not in msg


def test_grabacion_con_modelo_no_da_error_de_falta():
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t) as f:
            assert f.transcribir.modelo_local_listo()  # no levanta ModeloLocalFaltante antes de importar


def test_textos_en_es():
    from flow_lexa import textos, textos_en
    for k in ("ERR_MODELO_LOCAL", "ARR_MODELO_OK", "DOC_MODELO", "DOC_MODELO_FALTA",
              "ARRANQUE_MODELO_FALTA", "ARRANQUE_MODELO_BAJAR"):
        assert hasattr(textos, k) and k in textos_en.EN


def test_bajar_modelo_inyectado():
    from flow_lexa import arreglar
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t, modelo=False) as f:
            llamadas = []

            def run(cmd):
                llamadas.append(cmd)
                return 1
            ok, _ = arreglar.ejecutar("modelo_local", run=run)
            assert not ok and llamadas and "onnx_asr" in llamadas[0][-1]

            def run_ok(cmd):  # simula la descarga: deja los archivos
                snap = Path(os.environ["HF_HUB_CACHE"]) / "models--istupakov--parakeet-tdt-0.6b-v3-onnx" / "snapshots" / "z"
                snap.mkdir(parents=True)
                for a in f.transcribir._MODELO_ARCHIVOS:
                    (snap / a).write_bytes(b"x")
                return 0
            ok, _ = arreglar.ejecutar("modelo_local", run=run_ok)
            assert ok and f.transcribir.modelo_local_listo()
            assert arreglar.ejecutar("modelo_local")[0]  # ya está: sin run no baja nada
    with tempfile.TemporaryDirectory() as t:
        with _Falso(t, modelo=False):
            assert arreglar.ejecutar("modelo_local")[0] is False  # modo prueba sin run: no baja
