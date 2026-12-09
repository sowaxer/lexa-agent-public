#!/usr/bin/env python3
"""Audio de Lexa sin ffmpeg (raw s16le 16 kHz mono).

  voz_audio.py poll RAW SEG_SILENCIO UMBRAL_RMS SEG_FINALES CHUNK_WAV DEBUG_LOG [SEG_PAUSA SEG_CORTO [SEG_GRACIA]]
      Si los últimos SEG_SILENCIO segundos son silencio imprime SILENCIO (con SEG_GRACIA: si todavía no hubo
      voz, recién cuando el audio llega a SEG_GRACIA segundos).
      Si no, escribe los últimos SEG_FINALES segundos normalizados en CHUNK_WAV e imprime
      "CHUNK 1" (el pedazo es todo el audio) o "CHUNK 0".
      Con SEG_PAUSA y SEG_CORTO imprime "CHUNK c PAUSA CORTO DURACION" y solo escribe CHUNK_WAV si PAUSA=1:
      PAUSA=1 si ya hubo voz y los últimos SEG_PAUSA segundos son silencio; CORTO=1 lo mismo con SEG_CORTO.
  voz_audio.py full RAW COPIA_WAV [NORMALIZADO_WAV]
      Guarda el audio tal cual en COPIA_WAV y, si se pide, la versión normalizada.
"""
import math
import sys
import wave
from array import array

RATE = 16000


def leer(path):
    a = array("h")
    with open(path, "rb") as f:
        d = f.read()
    a.frombytes(d[: len(d) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    return a


def escribir(path, a):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        if sys.byteorder == "big":
            a = array("h", a)
            a.byteswap()
        w.writeframes(a.tobytes())


def normalizar_pico(a):
    """Pico a -1 dBFS (tope +40 dB, como antes con ffmpeg) y 1 s de silencio al principio:
    hyprwhspr descarta la voz que arranca en el segundo 0."""
    pico = max(max(a), -min(a)) if a else 0
    max_db = 20 * math.log10(pico / 32768) if pico else -91.0
    k = 10 ** (min(40.0, -1.0 - max_db) / 20)
    b = array("h", bytes(2 * RATE))
    b.extend(max(-32768, min(32767, round(x * k))) for x in a)
    return b


def hay_voz(a, umbral):
    """Hubo voz: algún tramo de 0,1 s con RMS de 3 veces el umbral de silencio (ruidos sueltos llegan a 400)."""
    paso = RATE // 10
    return any(sum(x * x for x in a[k:k + paso]) / paso >= (3 * float(umbral)) ** 2
               for k in range(0, len(a) - paso + 1, paso))


def main():
    modo = sys.argv[1]
    if modo == "poll":
        raw, seg_sil, umbral, seg_fin, chunk_wav, debug_log = sys.argv[2:8]
        a = leer(raw)
        n_sil = int(float(seg_sil) * RATE)
        gracia = float(sys.argv[10]) if len(sys.argv) > 10 else 0
        if len(a) >= n_sil:
            fin = a[-n_sil:]
            rms = math.sqrt(sum(x * x for x in fin) / len(fin))
            with open(debug_log, "a") as f:
                f.write(f"[rms] ultimos{seg_sil}s={rms:.1f} umbral={float(umbral):.0f}\n")
            # Gracia al arrancar: mientras no hubo voz, el silencio corta recién a los SEG_GRACIA segundos.
            if rms < float(umbral) and not (len(a) < gracia * RATE and not hay_voz(a, umbral)):
                print("SILENCIO")
                return
        n_fin = int(float(seg_fin) * RATE)
        completo = 1 if len(a) <= n_fin else 0
        if len(sys.argv) > 9:
            def callado(seg):
                n = int(float(seg) * RATE)
                return len(a) >= n and math.sqrt(sum(x * x for x in a[-n:]) / n) < float(umbral)
            hubo_voz = hay_voz(a, umbral)
            pausa = 1 if hubo_voz and callado(sys.argv[8]) else 0
            corto = 1 if hubo_voz and callado(sys.argv[9]) else 0
            if pausa:
                escribir(chunk_wav, normalizar_pico(a[-n_fin:]))
            print(f"CHUNK {completo} {pausa} {corto} {len(a) / RATE:.1f}")
            return
        escribir(chunk_wav, normalizar_pico(a[-n_fin:]))
        print("CHUNK 1" if completo else "CHUNK 0")
    elif modo == "full":
        a = leer(sys.argv[2])
        escribir(sys.argv[3], a)
        if len(sys.argv) > 4:
            escribir(sys.argv[4], normalizar_pico(a))
    else:
        sys.exit(f"modo desconocido: {modo}")


if __name__ == "__main__":
    main()
