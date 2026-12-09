#!/usr/bin/env python3
"""Tests de proveedores de IA en voz_llm con HTTP simulado (sin red). Correr: python3 test_proveedores.py"""
import io, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="test-prov.")
os.environ["LEXA_ENV"] = os.path.join(TMP, ".env")
os.environ["LEXA_BOT_DATA"] = TMP
os.environ["LEXA_SIN_LLAVERO"] = "1"  # nunca el llavero real
for k in list(os.environ):
    if k.startswith("LEXA_IA_") or k == "LEXA_ANTHROPIC_KEY":
        del os.environ[k]
import urllib.request
import voz_llm as v

fallos = []
def ok(nombre, cond, extra=""):
    print(("ok   " if cond else "FALLA"), nombre, "" if cond else extra)
    if not cond: fallos.append(nombre)

def env(**kw):
    for k in list(os.environ):
        if k.startswith("LEXA_IA_") or k == "LEXA_ANTHROPIC_KEY":
            del os.environ[k]
    os.environ.update(kw)

class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): self.close()

visto = {}
def falso_urlopen(respuesta=None, sse=None):
    def f(req, timeout=None):
        visto["url"] = req.full_url
        visto["cab"] = {k.lower(): x for k, x in req.header_items()}
        visto["body"] = json.loads(req.data)
        if sse is not None:
            return Resp(b"".join(("data: " + (l if isinstance(l, str) else json.dumps(l)) + "\n\n").encode() for l in sse))
        return Resp(json.dumps(respuesta).encode())
    urllib.request.urlopen = f

# 1 detección
d = v.detectar_proveedor
ok("detecta sk-ant", d("sk-ant-abc") == "anthropic")
ok("detecta sk-or", d("sk-or-v1-x") == "openrouter")
ok("detecta AIza", d("AIzaSyX") == "gemini")
ok("detecta sk-", d("sk-proj-x") == "openai")
ok("vacío", d("") == "" and d("  ") == "")

# 1b sin nada configurado: ningún proveedor, nada se rompe
env()
c = v.config_ia()
ok("nada: proveedor vacío", c["proveedor"] == "" and c["key"] == "" and v.proveedor_activo() == "")
ok("nada: leer_key vacío", v.leer_key() == "")
ok("nada: modelos no rompen", bool(v.modelo_rapido()) and bool(v.modelo_charla()) and bool(v.modelo_vision()))
try:
    v.consultar_texto("reglas", "hola", modelo=v.modelo_rapido(), registrar=False)
    ok("nada: FaltaKey", False)
except v.FaltaKey as e:
    ok("nada: FaltaKey con mensaje neutro", "LEXA_ANTHROPIC_KEY" not in str(e) and "Gemini" in str(e))
ok("orden: Gemini primero, Claude segundo", v.PROVEEDORES[:2] == ("gemini", "anthropic"))
env(LEXA_IA_PROVEEDOR="ollama")
ok("ollama sin key sigue andando", v.proveedor_activo() == "ollama" and v.leer_key() == v.SIN_CLAVE)

# 2 compat con anthropic
env(LEXA_ANTHROPIC_KEY="sk-ant-vieja")
c = v.config_ia()
ok("compat anthropic", c["proveedor"] == "anthropic" and c["key"] == "sk-ant-vieja" and v.leer_key() == "sk-ant-vieja")
ok("modelos anthropic intactos", v.modelo_rapido() == v.MODELO_HAIKU_DEFAULT and v.modelo_charla() == v.MODELO_SONNET_DEFAULT)

# 3 modelos por proveedor
env(LEXA_IA_PROVEEDOR="gemini", LEXA_IA_KEY="AIzaX")
ok("gemini modelos", v.modelo_rapido() == "gemini-flash-latest" and v.modelo_charla() == "gemini-pro-latest")
env(LEXA_IA_KEY="sk-or-v1-z")
ok("proveedor por clave", v.proveedor_activo() == "openrouter" and v.modelo_charla() == "openai/gpt-5")
env(LEXA_IA_PROVEEDOR="openai", LEXA_IA_KEY="sk-p", LEXA_IA_MODELO="gpt-x")
ok("modelo explícito", v.modelo_rapido() == "gpt-x" == v.modelo_vision())

# 4 traducción ida
body = {
    "model": "gpt-5-mini", "max_tokens": 100,
    "system": [{"type": "text", "text": "Sos Lexa", "cache_control": {"type": "ephemeral"}}],
    "messages": [
        {"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}},
            {"type": "text", "text": "¿qué ves?"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "miro"},
            {"type": "tool_use", "id": "t1", "name": "hora", "input": {"zona": "AR"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": "10:00"}]}]},
    ],
    "tools": [{"name": "hora", "description": "da la hora", "input_schema": {"type": "object", "properties": {"zona": {"type": "string"}}}},
              {"type": "web_search_20250305", "name": "web_search", "max_uses": 3}],
}
o = v._a_openai(body, "openai")
m = o["messages"]
ok("system", m[0] == {"role": "system", "content": "Sos Lexa"} and "cache_control" not in json.dumps(o))
ok("imagen data URI", m[1]["content"][0] == {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}} and m[1]["content"][1]["text"] == "¿qué ves?")
ok("tool_calls", m[2]["tool_calls"][0]["function"] == {"name": "hora", "arguments": json.dumps({"zona": "AR"})} and m[2]["content"] == "miro")
ok("role tool", m[3] == {"role": "tool", "tool_call_id": "t1", "content": "10:00"})
ok("tools→functions sin web_search", len(o["tools"]) == 1 and o["tools"][0]["function"]["parameters"]["properties"]["zona"] and o["tools"][0]["function"]["name"] == "hora")
ok("max_completion_tokens openai", o["max_completion_tokens"] == 100 and "max_tokens" not in o)
ok("max_tokens otros", v._a_openai(body, "ollama")["max_tokens"] == 100)

# 5 vuelta
r = v._de_openai({"choices": [{"message": {"content": "hola", "tool_calls": [
    {"id": "c1", "type": "function", "function": {"name": "hora", "arguments": "{\"zona\": \"UY\"}"}}]},
    "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 7, "completion_tokens": 3}})
ok("vuelta", r["content"] == [{"type": "text", "text": "hola"}, {"type": "tool_use", "id": "c1", "name": "hora", "input": {"zona": "UY"}}]
   and r["stop_reason"] == "tool_use" and r["usage"] == {"input_tokens": 7, "output_tokens": 3})
ok("length→max_tokens", v._de_openai({"choices": [{"message": {"content": "x"}, "finish_reason": "length"}]})["stop_reason"] == "max_tokens")
ok("stop→end_turn", v._de_openai({"choices": [{"message": {"content": "x"}, "finish_reason": "stop"}]})["stop_reason"] == "end_turn")

# 6 consultar end-to-end openai (web_search omitido, gasto)
env(LEXA_IA_PROVEEDOR="openai", LEXA_IA_KEY="sk-proj-1")
falso_urlopen({"choices": [{"message": {"content": "Buenas"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 11, "completion_tokens": 4}})
res = v.consultar("sys", [{"role": "user", "content": "hola"}], web_search=True)
ok("consultar texto", res["texto"] == "Buenas" and res["modelo"] == "gpt-5-mini")
ok("URL y Bearer", visto["url"] == "https://api.openai.com/v1/chat/completions" and visto["cab"]["authorization"] == "Bearer sk-proj-1")
ok("sin web_search ni cache", "tools" not in visto["body"] and "cache_control" not in json.dumps(visto["body"]))
fila = json.loads(open(os.path.join(TMP, "uso.jsonl")).read().splitlines()[-1])
ok("gasto tokens, sin precio → estimado al más caro", fila["input_tokens"] == 11 and fila["output_tokens"] == 4 and fila["usd"] > 0 and fila["usd_ok"] is False and fila.get("precio_estimado") is True, str(fila))

# 7 streaming SSE con tool call
env(LEXA_IA_PROVEEDOR="gemini", LEXA_IA_KEY="AIzaK")
falso_urlopen(sse=[
    {"choices": [{"delta": {"content": "Ho"}}]},
    {"choices": [{"delta": {"content": "la"}}]},
    {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "k1", "function": {"name": "hora", "arguments": "{\"z\":"}}]}}]},
    {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "1}"}}]}, "finish_reason": "tool_calls"}]},
    {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2}},
    "[DONE]"])
trozos = []
r = v._http_flujo_compat({"model": "gemini-2.5-flash", "messages": [{"role": "user", "content": "x"}]}, "AIzaK", 5, trozos.append)
ok("SSE texto", trozos == ["Ho", "la"] and r["content"][0]["text"] == "Hola")
ok("SSE tool", r["content"][1] == {"type": "tool_use", "id": "k1", "name": "hora", "input": {"z": 1}} and r["stop_reason"] == "tool_use")
ok("SSE usage + url gemini", r["usage"] == {"input_tokens": 5, "output_tokens": 2}
   and visto["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions" and visto["body"]["stream"] is True)

# 8 Ollama sin clave
env(LEXA_IA_PROVEEDOR="ollama")
ok("ollama leer_key no vacío", v.leer_key() == v.SIN_CLAVE and v.modelo_rapido() == "llama3.2")
falso_urlopen({"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]})
res = v.consultar("s", [{"role": "user", "content": "hi"}], registrar=False)
ok("ollama sin Authorization", res["texto"] == "ok" and "authorization" not in visto["cab"] and visto["url"] == "http://localhost:11434/v1/chat/completions")
env(LEXA_IA_PROVEEDOR="compatible", LEXA_IA_URL="http://x:1/v1/", LEXA_IA_KEY="k")
v.consultar("s", [{"role": "user", "content": "hi"}], registrar=False)
ok("compatible URL propia", visto["url"] == "http://x:1/v1/chat/completions")

# 9 anthropic sin cambios
env(LEXA_ANTHROPIC_KEY="sk-ant-x")
cap = {}
def pedir(b, k, t):
    cap.update(b=b, k=k); return {"content": [{"type": "text", "text": "hey"}], "stop_reason": "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}}
v._pedir = pedir
res = v.consultar("sys", [{"role": "user", "content": "hola"}], web_search=True, registrar=False)
ok("anthropic: web_search + cache + modelo", cap["b"]["tools"][0]["name"] == "web_search" and cap["b"]["system"][0]["cache_control"] == {"type": "ephemeral"}
   and cap["b"]["model"] == "claude-haiku-5-5" and cap["k"] == "sk-ant-x" and res["texto"] == "hey")

print("\nFALLARON:", fallos) if fallos else print("\nTodo OK")
sys.exit(1 if fallos else 0)
