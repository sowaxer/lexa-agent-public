# Texto compartido del dictado: normalizar y corregir (diccionario + fuzzy).
# Lo usa el dictado y Lexa (voz_clave lo reexporta). Sin dependencias de Lexa.
import difflib
import re
import unicodedata

VOCABULARIO = [
    "proton", "mail", "youtube", "google", "workspace", "escritorio",
    "kitty", "librewolf", "chrome", "claude", "brave", "discord", "gmail",
]
UMBRAL_VOCAB = 0.8
# Palabras comunes que se parecen a una del vocabulario y no son mal oídas: "recomendame" no es "recordame".
_NO_APROXIMAR = ("recomend", "recomiend")
_RE_WORKSPACE = re.compile(r"(?<!\w)(?:work|world|wall|walls)\s*(?:space|spice|pace)s?(?!\w)")


def normalizar(s):
    s = s.lower()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]", "", s)
    return " ".join(s.split())


def corregir(texto, correcciones_path):
    import voz_dictado
    reglas = {}
    vocab = list(VOCABULARIO)
    for path in voz_dictado.rutas_correccion(correcciones_path):
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.lstrip().startswith("#") or "=" not in line:
                        continue
                    malas, bien = line.split("=", 1)
                    bien_n = normalizar(bien)
                    for w in bien_n.split():
                        if len(w) >= 4 and w not in vocab:
                            vocab.append(w)
                    for mal in malas.split("|"):
                        mal = normalizar(mal)
                        if mal:
                            reglas[mal] = bien_n  # el diccionario, leído último, pisa
        except FileNotFoundError:
            pass
    for mal, bien in sorted(reglas.items(), key=lambda r: -len(r[0])):
        texto = re.sub(r"(?<!\w)" + re.escape(mal) + r"(?!\w)", bien, texto)
    texto = _RE_WORKSPACE.sub("workspace", texto)

    palabras = []
    for w in texto.split():
        if len(w) >= 4 and w not in vocab and not w.startswith(_NO_APROXIMAR):
            match = difflib.get_close_matches(w, vocab, n=1, cutoff=UMBRAL_VOCAB)
            if match:
                w = match[0]
        palabras.append(w)
    return " ".join(palabras)
