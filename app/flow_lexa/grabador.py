"""Grabador de llamadas: 2 pistas WAV (mic + sink con capture.sink) con pw-record.
NUNCA arranca solo. Un solo grabador a la vez (lock). Si hyprwhspr está grabando, avisa y no empieza.
"""
import array
import datetime
import fcntl
import math
import os
import signal
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

from flow_lexa.paths import (
    es_test,
    exigir_escritura_ok,
    llamadas_dir,
    recording_status_path,
    runtime_dir,
)
from flow_lexa.transcribir import (
    _wav_silencio,
    _wav_tono,
    borrar_progreso,
    duracion_wav,
    reparar_cabecera_wav,
    wav_incompleto,
)
from flow_lexa import textos as tx

RATE = 16000
# Histórico: ya no bloqueamos llamada+dictado (PipeWire aguanta varios lectores).
AVISO_DICTADO = tx.AVISO_DICTANDO
AVISO_LOCK = tx.AVISO_LOCK
AVISO_CONSENTIMIENTO = tx.AVISO_CONSENT
AVISO_PISTAS = "la pista del sistema no capturó audio distinto del micrófono"
AVISO_PILDORA_MUERTA = tx.AVISO_PILDORA_MUERTA
AVISO_DISCO = tx.POCO_DISCO
AVISO_DISCO_STOP = tx.AVISO_DISCO_STOP
CAPTURE_SINK = "{ stream.capture.sink=true }"
UMBRAL_CORR = 0.95
UMBRAL_RMS_VOZ = 80.0
AVISO_LIBRE = 2 * 1024 * 1024 * 1024
STOP_LIBRE = 500 * 1024 * 1024
MUESTRAS_MAX_S = 60.0

_clock = time.monotonic
_statvfs = os.statvfs


def set_reloj(fn):
    """Reloj inyectable (tests). None restaura time.monotonic."""
    global _clock
    _clock = fn or time.monotonic


def set_disco(fn):
    """statvfs inyectable (tests). None restaura os.statvfs."""
    global _statvfs
    _statvfs = fn or os.statvfs


def espacio_libre(path=None):
    """Bytes libres en el disco de las llamadas. Tests: set_disco."""
    ruta = path or llamadas_dir()
    try:
        Path(ruta).mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    try:
        st = _statvfs(str(ruta))
        return int(st.f_bavail) * int(st.f_frsize)
    except (OSError, AttributeError, TypeError, ValueError):
        return 0


def motivo_corte(elapsed, max_seg, bytes_libres=None):
    """'tope' / 'disco' / None. Reloj y disco inyectables vía los args."""
    try:
        elapsed = float(elapsed or 0)
    except (TypeError, ValueError):
        elapsed = 0.0
    try:
        max_seg = float(max_seg or 0)
    except (TypeError, ValueError):
        max_seg = 0.0
    if max_seg > 0 and elapsed >= max_seg:
        return "tope"
    if bytes_libres is not None:
        try:
            if int(bytes_libres) < STOP_LIBRE:
                return "disco"
        except (TypeError, ValueError):
            pass
    return None


class ErrorGrabacion(RuntimeError):
    pass


def _notify(titulo, cuerpo, urgente=False):
    try:
        cmd = ["notify-send", "-a", "Lexa"]
        if urgente:
            cmd += ["-u", "critical"]
        cmd += [titulo, cuerpo]
        subprocess.run(cmd, timeout=3, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass


def lock_path():
    return runtime_dir() / "grabador.lock"


def pid_path():
    return runtime_dir() / "grabador.pid"


def stop_path():
    return runtime_dir() / "detener"


def sesion_path():
    return runtime_dir() / "sesion_grabacion"


def escribir_sesion(carpeta):
    """Deja la carpeta de la grabación en curso (para el nivel de mic en la UI)."""
    p = sesion_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(carpeta) + "\n", encoding="utf-8")
    except OSError:
        pass


def borrar_sesion():
    try:
        sesion_path().unlink()
    except OSError:
        pass


def leer_sesion():
    try:
        t = sesion_path().read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not t:
        return None
    p = Path(t)
    return p if p.is_dir() else None


def nivel_mic_vivo():
    """Nivel 0..1 del mic mientras graba; None si no hay sesión / no se puede leer."""
    if not esta_grabando():
        return None
    carpeta = leer_sesion()
    if carpeta is None:
        return None
    yo = carpeta / "yo.wav"
    rms = _rms_cola_wav(yo)
    if rms is None:
        return None
    # ~80 = umbral de voz; ~3000 = hablar cerca del mic
    return max(0.0, min(1.0, float(rms) / 3000.0))


def _rms_cola_wav(path, ms=250):
    """RMS de los últimos ms de un WAV en escritura (header puede estar incompleto)."""
    try:
        st = Path(path).stat()
    except OSError:
        return None
    nbytes = max(64, int(RATE * 2 * (float(ms) / 1000.0)))
    if st.st_size < 44 + 32:
        return 0.0
    try:
        with open(path, "rb") as f:
            f.seek(max(44, st.st_size - nbytes))
            raw = f.read()
    except OSError:
        return None
    if len(raw) < 4:
        return 0.0
    if len(raw) % 2:
        raw = raw[:-1]
    muestras = array.array("h")
    try:
        muestras.frombytes(raw)
    except (ValueError, TypeError):
        return None
    if not muestras:
        return 0.0
    acc = 0.0
    for x in muestras:
        acc += x * x
    return math.sqrt(acc / len(muestras))


def _falso():
    return es_test() or os.environ.get("FLOW_LEXA_FAKE_RECORD") == "1"


def dictado_grabando():
    """True si hyprwhspr/dictado está grabando ahora."""
    try:
        t = recording_status_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return t.strip().lower() in ("true", "1", "yes", "grabando")


def _vivo(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def _es_grabador(pid):
    try:
        with open(f"/proc/{int(pid)}/cmdline", "rb") as f:
            raw = f.read()
        cmd = raw.replace(b"\x00", b" ").decode("utf-8", "replace")
        return "flow-lexa" in cmd or "flow_lexa" in cmd
    except (OSError, ValueError, TypeError):
        return False


def leer_pid():
    try:
        t = pid_path().read_text(encoding="utf-8").strip()
        pid = int(t)
        return pid if pid > 0 else None
    except (OSError, ValueError):
        return None


def esta_grabando():
    path = lock_path()
    if not path.exists():
        pid = leer_pid()
        return bool(pid and _vivo(pid) and _es_grabador(pid))
    try:
        fd = os.open(str(path), os.O_RDWR)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    except OSError:
        return False
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _escribir_pid():
    p = pid_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p.parent, 0o700)
    except OSError:
        pass
    p.write_text(str(os.getpid()) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def _borrar_pid_si_mio():
    if leer_pid() == os.getpid():
        try:
            pid_path().unlink()
        except OSError:
            pass
    try:
        stop_path().unlink()
    except OSError:
        pass


def adquirir_lock():
    path = lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    try:
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode())
    except OSError:
        pass
    _escribir_pid()
    return fd


def soltar_lock(fd):
    _borrar_pid_si_mio()
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def sink_default():
    """Nombre del sink por defecto, sin sufijo .monitor."""
    if os.environ.get("FLOW_LEXA_MONITOR"):
        sink = os.environ["FLOW_LEXA_MONITOR"].strip()
        if sink.endswith(".monitor"):
            sink = sink[: -len(".monitor")]
        return sink or None
    try:
        r = subprocess.run(
            ["pactl", "get-default-sink"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        sink = (r.stdout or "").strip()
        if sink:
            if sink.endswith(".monitor"):
                sink = sink[: -len(".monitor")]
            return sink or None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def pw_record_cmd():
    return os.environ.get("FLOW_LEXA_PW_RECORD") or "pw-record"


def _cmd_pista(path, target=None, capture_sink=False):
    cmd = [pw_record_cmd(), "--rate", str(RATE), "--channels", "1", "--format", "s16"]
    if capture_sink:
        cmd += ["-P", CAPTURE_SINK]
    if target:
        cmd += ["--target", target]
    cmd.append(str(path))
    return cmd


def _bin_flow():
    env = os.environ.get("FLOW_LEXA_BIN")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent.parent / "bin" / "flow-lexa"


def _cmd_pildora(t0, max_seg=0, aviso_seg=0):
    cmd = [sys.executable, str(_bin_flow()), "pildora", "--t0", str(t0)]
    if max_seg:
        cmd += ["--max-seg", str(max_seg)]
    if aviso_seg:
        cmd += ["--aviso-seg", str(aviso_seg)]
    return cmd


def _muestras_wav(path, max_seg=MUESTRAS_MAX_S):
    """Hasta `max_seg` segundos (no carga un WAV de 90 min entero)."""
    try:
        with wave.open(str(path), "rb") as w:
            nch = w.getnchannels() or 1
            sw = w.getsampwidth()
            rate = w.getframerate() or RATE
            tope = w.getnframes()
            try:
                max_seg = float(max_seg)
            except (TypeError, ValueError):
                max_seg = MUESTRAS_MAX_S
            if max_seg and max_seg > 0:
                tope = min(tope, int(max_seg * rate))
            raw = w.readframes(max(0, tope))
    except (OSError, wave.Error):
        return array.array("h")
    if sw != 2 or not raw:
        return array.array("h")
    muestras = array.array("h")
    try:
        muestras.frombytes(raw)
    except (ValueError, TypeError):
        return array.array("h")
    if nch > 1:
        muestras = array.array("h", (muestras[i] for i in range(0, len(muestras), nch)))
    return muestras


def rms_wav(path):
    m = _muestras_wav(path)
    if not m:
        return 0.0
    acc = 0.0
    for x in m:
        acc += x * x
    return math.sqrt(acc / len(m))


def _correlacion(a, b):
    n = min(len(a), len(b))
    if n < 1:
        return 0.0
    ma = sum(a) / n
    mb = sum(b) / n
    num = den_a = den_b = 0.0
    for i in range(n):
        da = a[i] - ma
        db = b[i] - mb
        num += da * db
        den_a += da * da
        den_b += db * db
    den = math.sqrt(den_a * den_b)
    if den < 1e-9:
        if den_a < 1e-9 and den_b < 1e-9 and abs(ma - mb) < 1e-6:
            return 1.0
        return 0.0
    return num / den


def pistas_identicas(yo, otra, umbral=UMBRAL_CORR):
    """True si las dos pistas son el mismo audio (muestras iguales o correlación alta)."""
    a = _muestras_wav(yo)
    b = _muestras_wav(otra)
    if not a or not b:
        return False
    n = min(len(a), len(b))
    if n < 1:
        return False
    a, b = a[:n], b[:n]
    if a == b:
        return True
    paso = max(1, n // 480000)
    if paso > 1:
        a = array.array("h", a[::paso])
        b = array.array("h", b[::paso])
    return _correlacion(a, b) >= float(umbral)


def _hay_audio(*paths):
    return any(rms_wav(p) >= UMBRAL_RMS_VOZ for p in paths)


def carpeta_sesion(ahora=None):
    ahora = ahora or datetime.datetime.now()
    dia = ahora.strftime("%Y-%m-%d")
    stamp = ahora.strftime("%H%M%S")
    carpeta = llamadas_dir() / dia / stamp
    exigir_escritura_ok(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(carpeta, 0o700)
        os.chmod(carpeta.parent, 0o700)
        os.chmod(llamadas_dir(), 0o700)
    except OSError:
        pass
    return carpeta


def _arrancar_pw(path, target=None, capture_sink=False):
    cmd = _cmd_pista(path, target, capture_sink=capture_sink)
    log = path.with_suffix(".log")
    try:
        err = open(log, "w", encoding="utf-8")
    except OSError:
        err = subprocess.DEVNULL
    try:
        return subprocess.Popen(
            cmd, stdout=err, stderr=err, stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as e:
        raise ErrorGrabacion(f"no pude arrancar pw-record: {e}") from e


def _parar_proc(p):
    if p is None:
        return
    if p.poll() is not None:
        return
    try:
        p.send_signal(signal.SIGTERM)
    except OSError:
        pass
    try:
        p.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            p.kill()
        except OSError:
            pass
        try:
            p.wait(timeout=1)
        except (subprocess.TimeoutExpired, OSError):
            pass


def _max_seg():
    bruto = os.environ.get("FLOW_LEXA_MAX_SEG")
    if bruto is not None and str(bruto).strip() != "":
        try:
            n = float(bruto)
        except ValueError:
            n = 0.0
        return n if n > 0 else 0.0
    if es_test() or _falso():
        return 0.0
    try:
        from flow_lexa import ajustes
        horas = ajustes.llamada_max_horas()
    except Exception:
        horas = 4.0
    try:
        horas = float(horas or 0)
    except (TypeError, ValueError):
        horas = 4.0
    return horas * 3600.0 if horas > 0 else 0.0


def _aviso_seg():
    bruto = os.environ.get("FLOW_LEXA_AVISO_SEG")
    if bruto is not None and str(bruto).strip() != "":
        try:
            n = float(bruto)
        except ValueError:
            n = 0.0
        return n if n > 0 else 0.0
    try:
        from flow_lexa import ajustes
        horas = ajustes.llamada_aviso_horas()
    except Exception:
        horas = 2.0
    try:
        horas = float(horas or 0)
    except (TypeError, ValueError):
        horas = 2.0
    return horas * 3600.0 if horas > 0 else 0.0


def pedir_detener():
    """Pide parar al grabador (otro proceso): SIGTERM + archivo detener."""
    stop_path().parent.mkdir(parents=True, exist_ok=True)
    try:
        stop_path().write_text("1\n", encoding="utf-8")
    except OSError:
        pass
    pid = leer_pid()
    if pid and pid != os.getpid() and _vivo(pid) and _es_grabador(pid):
        try:
            os.kill(pid, signal.SIGTERM)
            return 0
        except OSError:
            return 1
    return 0 if esta_grabando() is False else 1


def _hay_stop():
    return stop_path().is_file()


def _aviso_pistas(resumen_txt):
    aviso = AVISO_PISTAS[0].upper() + AVISO_PISTAS[1:]
    prev = (resumen_txt or "").strip()
    if not prev:
        return aviso + "."
    if AVISO_PISTAS.lower() in prev.lower():
        return prev
    return aviso + ". " + prev


def _procesar(sesion):
    from flow_lexa import ajustes, calendario, llamadas, resumen, transcribir
    from flow_lexa.util import error_humano
    yo, otra = sesion["yo"], sesion["otra"]
    dur = sesion.get("duracion") or 0
    if not dur:
        dur = max(duracion_wav(yo), duracion_wav(otra))
    cal = calendario.titulo_para(sesion["inicio_iso"])
    lid = llamadas.guardar(
        titulo=cal or "Llamada",
        fecha=sesion["inicio_iso"],
        duracion=int(round(dur)),
        resumen="",
        transcripcion=[],
        audio_yo=yo,
        audio_otra=otra,
        plantilla="reunion",
        estado="transcribiendo",
    )
    try:
        for wav in (yo, otra):
            if wav and Path(wav).is_file() and wav_incompleto(wav):
                reparar_cabecera_wav(wav)
        identicas = pistas_identicas(yo, otra)
        if identicas:
            segs = transcribir.intercalar(
                transcribir.transcribir_pista(yo, transcribir.YO, lid=lid)
            )
        else:
            segs = transcribir.transcribir_llamada(yo, otra, lid=lid)
        if not ajustes.resumir_llamadas_auto():
            # Sin permiso para resumir solo: queda la transcripción, nada sale a la IA.
            llamadas.actualizar_resumen(lid, transcripcion=segs, estado="")
            aviso = tx.LLAMADA_LISTA_SIN_RESUMEN
            if identicas and _hay_audio(yo, otra):
                aviso = _aviso_pistas("") + " " + aviso
            _notify("Lexa", aviso)
            return lid
        llamadas.actualizar_resumen(lid, transcripcion=segs, estado="resumiendo")
        transcribir.escribir_progreso("resumiendo", 0, 0, lid=lid)
        texto = transcribir.como_texto(segs)
        datos = resumen.resumir(texto)
        if identicas and _hay_audio(yo, otra):
            datos["resumen"] = _aviso_pistas(datos.get("resumen") or "")
        titulo = cal or datos.get("titulo") or "Llamada"
        plantilla_ok = datos.get("plantilla") or resumen.plantilla_de_tipo(
            datos.get("tipo")
        )
        llamadas.actualizar_resumen(
            lid,
            titulo=titulo,
            resumen=datos.get("resumen") or "",
            tareas=datos.get("tareas") or [],
            decisiones=datos.get("decisiones") or [],
            plantilla=plantilla_ok,
            transcripcion=segs,
            estado="",
        )
        return lid
    except Exception as e:
        msg = error_humano(e)
        try:
            llamadas.actualizar_resumen(lid, resumen=msg, estado="")
        except Exception:
            pass
        _notify("Lexa", msg)
        return lid
    finally:
        borrar_progreso()


def _arrancar_pildora(t0, max_seg=0, aviso_seg=0):
    try:
        return subprocess.Popen(
            _cmd_pildora(t0, max_seg, aviso_seg),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return None


def _esperar(parar, t0, max_seg, con_pildora=True, aviso_seg=0):
    def senal(_sig, _frm):
        parar.set()

    try:
        signal.signal(signal.SIGTERM, senal)
        signal.signal(signal.SIGINT, senal)
    except ValueError:
        pass

    pildora_proc = None
    if con_pildora and os.environ.get("FLOW_LEXA_SIN_PILDORA") != "1":
        pildora_proc = _arrancar_pildora(t0, max_seg, aviso_seg)
        if pildora_proc is None:
            _notify(tx.GRABAR_TIT_TARJETA, AVISO_CONSENTIMIENTO + ". " + tx.PARA_PARAR,
                    urgente=True)
    elif not _falso():
        _notify(tx.GRABAR_TIT_TARJETA, AVISO_CONSENTIMIENTO + ". " + tx.PARA_PARAR,
                urgente=True)

    aviso_muerte = False
    try:
        while not parar.is_set():
            if _hay_stop():
                parar.set()
                break
            elapsed = _clock() - t0
            libre = espacio_libre()
            motivo = motivo_corte(elapsed, max_seg, libre)
            if motivo == "disco":
                _notify("Lexa", AVISO_DISCO_STOP, urgente=True)
                parar.set()
                break
            if motivo == "tope":
                parar.set()
                break
            if (
                pildora_proc is not None
                and not aviso_muerte
                and pildora_proc.poll() is not None
                and not _hay_stop()
            ):
                aviso_muerte = True
                _notify(tx.GRABAR_TIT_TARJETA, AVISO_PILDORA_MUERTA)
            time.sleep(0.15)
    finally:
        _parar_proc(pildora_proc)


def grabar():
    """Arranca la grabación (bloquea hasta Detener). Nunca se llama solo.

    Convivencia: puede correr junto al dictado (Copilot). No junto a otra llamada.
    """
    from flow_lexa import modo_audio

    libre = espacio_libre()
    if libre < STOP_LIBRE:
        msg = tx.SIN_DISCO
        _notify("Lexa", msg, urgente=True)
        print(msg, file=sys.stderr)
        return 1
    if libre < AVISO_LIBRE:
        _notify("Lexa", AVISO_DISCO)
    ok, aviso = modo_audio.puede_tomar(modo_audio.MODO_LLAMADA)
    if not ok:
        _notify("Lexa", aviso or AVISO_LOCK)
        print(aviso or AVISO_LOCK, file=sys.stderr)
        return 1
    fd = adquirir_lock()
    if fd is None:
        _notify("Lexa", AVISO_LOCK)
        print(AVISO_LOCK, file=sys.stderr)
        return 1
    try:
        modo_audio.tomar(modo_audio.MODO_LLAMADA)
    except ValueError as e:
        soltar_lock(fd)
        _notify("Lexa", str(e))
        print(str(e), file=sys.stderr)
        return 1
    parar = threading.Event()
    procs = []
    sesion = None
    try:
        ahora = datetime.datetime.now().astimezone()
        carpeta = carpeta_sesion(ahora)
        yo = carpeta / "yo.wav"
        otra = carpeta / "otra.wav"
        sesion = {
            "dir": carpeta,
            "yo": yo,
            "otra": otra,
            "inicio_iso": ahora.isoformat(timespec="seconds"),
            "duracion": 0,
        }
        escribir_sesion(carpeta)
        t0 = _clock()
        if _falso():
            segs = _max_seg() or 1.0
            _wav_silencio(yo, segs)
            _wav_tono(otra, segs)
            sesion["duracion"] = segs
        else:
            mic = os.environ.get("FLOW_LEXA_MIC") or None
            sink = sink_default()
            procs.append(_arrancar_pw(yo, mic, capture_sink=False))
            if sink:
                procs.append(_arrancar_pw(otra, sink, capture_sink=True))
            else:
                _wav_silencio(otra, 0.1)
            _esperar(parar, t0, _max_seg(), aviso_seg=_aviso_seg())
            for p in procs:
                _parar_proc(p)
            procs = []
            sesion["duracion"] = max(0.0, _clock() - t0)
            for wav in (yo, otra):
                if wav.is_file() and wav.stat().st_size >= 12 and wav_incompleto(wav):
                    reparar_cabecera_wav(wav)
            if not yo.is_file() or yo.stat().st_size < 44:
                _wav_silencio(yo, max(sesion["duracion"], 0.1))
            if not otra.is_file() or otra.stat().st_size < 44:
                _wav_silencio(otra, max(sesion["duracion"], 0.1))
        if os.environ.get("FLOW_LEXA_SOLO_GRABAR") == "1":
            print(str(yo))
            print(str(otra))
            return 0
        lid = _procesar(sesion)
        print(f"llamada {lid} {yo} {otra}")
        return 0
    except ErrorGrabacion as e:
        print(str(e), file=sys.stderr)
        _notify("Lexa", str(e))
        return 1
    finally:
        borrar_sesion()
        for p in procs:
            _parar_proc(p)
        try:
            from flow_lexa import modo_audio
            modo_audio.soltar(modo_audio.MODO_LLAMADA)
        except Exception:
            pass
        soltar_lock(fd)


def cmd_grabar(_argv=None):
    return grabar()


AVISO_TARJETA_GRABANDO = tx.GRABAR_TIT_TARJETA
AVISO_TARJETA_PROCESANDO = tx.PROCESANDO
_ultimos_avisos = []


def aviso_breve(titulo):
    """Voz-tarjeta corta (no bloquea). En tests solo registra."""
    titulo = str(titulo or "").strip()
    if titulo:
        _ultimos_avisos.append(titulo)
    if es_test() and os.environ.get("FLOW_LEXA_AVISO_REAL") != "1":
        return
    try:
        from flow_lexa import recordatorios
        cmd = recordatorios.argv_tarjeta(
            "aviso", titulo, segundos=3, id_tarjeta="lexa-grab",
        )
        tar = recordatorios.voz_tarjeta_cmd()
        if tar.is_file() and os.access(tar, os.X_OK):
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
            return
    except Exception:
        pass
    _notify("Lexa", titulo)


def cmd_grabacion(_argv=None):
    """Alterna grabación sin abrir la ventana. Para un atajo global.

    Si no hay grabación: arranca con la plantilla por defecto.
    Si hay: la detiene (pasa a procesar).
    Respeta consentimiento (píldora), un solo grabador, y no empieza si el dictado graba.
    """
    if esta_grabando():
        aviso_breve(AVISO_TARJETA_PROCESANDO)
        return cmd_detener()
    # Dictado + llamada: permitido (PipeWire). Solo bloquea otra llamada.
    aviso_breve(AVISO_TARJETA_GRABANDO)
    if _falso() or os.environ.get("FLOW_LEXA_GRABACION_FOREGROUND") == "1":
        return grabar()
    env = os.environ.copy()
    try:
        from flow_lexa import ajustes
        env["FLOW_LEXA_PLANTILLA"] = ajustes.plantilla_default()
    except Exception:
        pass
    try:
        subprocess.Popen(
            [sys.executable, str(_bin_flow()), "grabar"],
            cwd=str(_bin_flow().parent.parent),
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            env=env,
        )
    except OSError as e:
        print(str(e), file=sys.stderr)
        _notify("Lexa", str(e) if str(e) else tx.NO_PUDE_GRABAR)
        return 1
    return 0


def cmd_detener():
    if not esta_grabando() and leer_pid() is None:
        print("No hay grabación en curso.", file=sys.stderr)
        return 1
    pedir_detener()
    for _ in range(20):
        if not esta_grabando():
            return 0
        time.sleep(0.1)
    return 0


def _iso_de_carpeta(carpeta):
    """llamadas/YYYY-MM-DD/HHMMSS → iso local, o ahora."""
    carpeta = Path(carpeta)
    dia, stamp = carpeta.parent.name, carpeta.name
    try:
        dt = datetime.datetime.strptime(dia + stamp, "%Y-%m-%d%H%M%S")
        return dt.astimezone().isoformat(timespec="seconds")
    except ValueError:
        return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def recuperar_incompletas(path=None):
    """Repara WAV sin cerrar y deja las huérfanas como Interrumpida. No borra nada."""
    from flow_lexa import llamadas, transcribir
    lids = []
    root = llamadas_dir()
    grabando = esta_grabando()
    if not grabando:
        for c in list(llamadas.en_proceso(path=path)):
            est = c.get("estado") or ""
            if est in ("transcribiendo", "resumiendo"):
                llamadas.actualizar_resumen(c["id"], estado="interrumpida", path=path)
                lids.append(c["id"])
    conocidos = set()
    for c in llamadas.listar(path=path):
        for k in ("audio_yo", "audio_otra"):
            p = c.get(k)
            if not p:
                continue
            try:
                conocidos.add(str(Path(p).resolve()))
            except OSError:
                conocidos.add(str(p))
    try:
        yos = list(root.glob("*/*/yo.wav")) if root.is_dir() else []
    except OSError:
        yos = []
    for yo in yos:
        carpeta = yo.parent
        otra = carpeta / "otra.wav"
        for wav in (yo, otra):
            if wav.is_file() and wav_incompleto(wav):
                reparar_cabecera_wav(wav)
        try:
            yo_s = str(yo.resolve())
        except OSError:
            yo_s = str(yo)
        if yo_s in conocidos:
            continue
        try:
            tam = yo.stat().st_size
        except OSError:
            tam = 0
        dur = max(
            duracion_wav(yo),
            duracion_wav(otra) if otra.is_file() else 0.0,
        )
        if tam < 1000 and dur < 0.3:
            continue
        lid = llamadas.guardar(
            titulo=tx.LLAMADA_INTERRUMPIDA,
            fecha=_iso_de_carpeta(carpeta),
            duracion=int(round(dur)),
            resumen=tx.GRAB_CORTADA,
            audio_yo=yo,
            audio_otra=otra if otra.is_file() else None,
            estado="interrumpida",
            path=path,
        )
        lids.append(lid)
    return lids


def procesar_incompleta(lid, path=None):
    """Procesa una llamada Interrumpida (transcribe + resume)."""
    from flow_lexa import llamadas
    d = llamadas.obtener(lid, path=path)
    if d is None:
        return None
    yo = d.get("audio_yo")
    otra = d.get("audio_otra")
    if not yo:
        return None
    llamadas.actualizar_resumen(lid, estado="transcribiendo", path=path)
    sesion = {
        "yo": Path(yo),
        "otra": Path(otra) if otra else Path(yo),
        "inicio_iso": d.get("fecha") or datetime.datetime.now().isoformat(timespec="seconds"),
        "duracion": d.get("duracion") or 0,
    }
    # Reusa el id existente: _procesar siempre inserta. Acá transcribimos in-place.
    from flow_lexa import ajustes, resumen, transcribir
    yo_p, otra_p = sesion["yo"], sesion["otra"]
    for wav in (yo_p, otra_p):
        if wav and Path(wav).is_file() and wav_incompleto(wav):
            reparar_cabecera_wav(wav)
    try:
        identicas = pistas_identicas(yo_p, otra_p)
        if identicas:
            segs = transcribir.intercalar(
                transcribir.transcribir_pista(yo_p, transcribir.YO, lid=lid)
            )
        else:
            segs = transcribir.transcribir_llamada(yo_p, otra_p, lid=lid)
        if not ajustes.resumir_llamadas_auto():
            llamadas.actualizar_resumen(lid, transcripcion=segs, estado="", path=path)
            return lid
        llamadas.actualizar_resumen(lid, transcripcion=segs, estado="resumiendo", path=path)
        transcribir.escribir_progreso("resumiendo", 0, 0, lid=lid)
        texto = transcribir.como_texto(segs)
        datos = resumen.resumir(texto)
        plantilla_ok = datos.get("plantilla") or resumen.plantilla_de_tipo(
            datos.get("tipo")
        )
        llamadas.actualizar_resumen(
            lid,
            titulo=datos.get("titulo") or d.get("titulo") or "Llamada",
            resumen=datos.get("resumen") or "",
            tareas=datos.get("tareas") or [],
            decisiones=datos.get("decisiones") or [],
            plantilla=plantilla_ok,
            transcripcion=segs,
            estado="",
            path=path,
        )
        return lid
    except Exception:
        try:
            llamadas.actualizar_resumen(lid, estado="interrumpida", path=path)
        except Exception:
            pass
        return lid
    finally:
        borrar_progreso()
