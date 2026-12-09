"""Tacha claves y tokens de un texto antes de que salga hacia una API.
Solo reconoce formatos inconfundibles: una palabra común nunca debe quedar tachada."""
import re

_MARCA = "[clave tachada]"

_PATRONES = [re.compile(p) for p in (
    r"\bsk-[A-Za-z0-9_-]{20,}",           # Anthropic, OpenAI, OpenRouter
    r"\bgsk_[A-Za-z0-9]{20,}",            # Groq
    r"\bxai-[A-Za-z0-9]{20,}",            # xAI
    r"\bAIza[A-Za-z0-9_-]{30,}",          # Google, Gemini
    r"\bGOCSPX-[A-Za-z0-9_-]{20,}",       # secreto de cliente de Google
    r"\bya29\.[A-Za-z0-9_-]{20,}",        # token de acceso de Google
    r"\bgh[pousr]_[A-Za-z0-9]{36,}",      # GitHub
    r"\bgithub_pat_[A-Za-z0-9_]{20,}",    # GitHub
    r"\bAKIA[0-9A-Z]{16}\b",              # AWS
    r"\bxox[abprs]-[A-Za-z0-9-]{10,}",    # Slack
    r"\bBearer\s+[A-Za-z0-9_\-.]{20,}",   # cabecera de autorización
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",  # llave privada
    r"(?i)\b(?:password|passwd|contrase[nñ]a|secret|token|api[_-]?key)\s*[=:]\s*\S{8,}",  # clave=valor
)]


def tachar(texto):
    """Devuelve el texto con cada clave reemplazada; lo que no es texto pasa igual."""
    if not isinstance(texto, str) or not texto:
        return texto
    for p in _PATRONES:
        texto = p.sub(_MARCA, texto)
    return texto
