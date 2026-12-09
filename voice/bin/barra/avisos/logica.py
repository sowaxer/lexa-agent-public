"""Lógica pura de los avisos: cola, apilado, caducidad, urgencia, acciones, No molestar. Sin GTK, sin D-Bus, sin
relojes propios (el tiempo entra por tick/ahora: así se prueba con tiempo falso).

Flujo: Notify -> Gestor.notificar -> historial (siempre) -> si no hay DND (o es crítico) entra a `activos`
(máx. MAX_ACTIVOS, el más nuevo primero) o a la `cola` FIFO. La vista dibuja `activos`. Un menú abierto o el puntero
encima congelan los vencimientos; con un menú abierto el aviso espera (no se muestra) y entra al cerrarlo."""
import html
import json
import re
import threading
import time

from .historial import Historial, escribir_config, leer_config

MOTIVO_VENCIO, MOTIVO_USUARIO, MOTIVO_CERRADO = 1, 2, 3     # NotificationClosed (especificación 1.2)
MS_CORTO, MS_LARGO, MS_BOTONES = 4500, 8000, 8000          # vencimiento por tipo (expire_timeout -1)
MAX_ACTIVOS = 4
LARGO_DESDE = 60            # caracteres de cuerpo desde los cuales el aviso es "largo"
_ETIQUETAS = re.compile(r"</?(?:b|i|u|a|img|span|br)\b[^>]*>", re.I)


def texto_plano(s):
    """El cuerpo puede traer marcado mínimo de la especificación (<b>, <i>, <u>, <a>, <img>): se quita."""
    from ..fuentes.menus import _EMOJI
    t = html.unescape(_ETIQUETAS.sub("", str(s or "")))
    return "\n".join(re.sub(r"[ \t]{2,}(?=\S)", "  ", _EMOJI.sub("", l)).rstrip() for l in t.split("\n")).strip()   # sin emojis (pedido de diseño)


def parsear_acciones(lista):
    """['clave','Etiqueta','clave2','Etiqueta2'] -> [(clave, etiqueta)]. Un número impar descarta la cola suelta."""
    lista = [str(x) for x in (lista or [])]
    return [(lista[i], lista[i + 1]) for i in range(0, len(lista) - 1, 2)]


def urgencia_de(hints):
    """Byte `urgency` de los hints (0 baja, 1 normal, 2 crítica). Cualquier valor raro -> 1."""
    try:
        u = int((hints or {}).get("urgency", 1))
    except (TypeError, ValueError):
        return 1
    return u if u in (0, 1, 2) else 1


def tipo_de(cuerpo, botones):
    if botones:
        return "botones"
    if "\n" in cuerpo or len(cuerpo) > LARGO_DESDE:
        return "largo"
    return "corto"


def duracion_ms(expire, tipo, urgencia):
    """Milisegundos de vida, o None si no vence. expire>0 se respeta; 0 = no vence; -1 = el del tipo
    (críticos sin vencer, como pide la especificación para urgency=2)."""
    if expire > 0:
        return int(expire)
    if expire == 0 or urgencia == 2:
        return None
    return {"corto": MS_CORTO, "largo": MS_LARGO, "botones": MS_BOTONES}[tipo]


class Aviso:
    __slots__ = ("id", "app", "icono", "titulo", "cuerpo", "acciones", "urgencia", "tipo", "dur", "restante", "ts")

    def __init__(self, id_, app, icono, titulo, cuerpo, acciones, urgencia, expire, ts):
        self.id, self.app, self.icono, self.titulo, self.cuerpo = id_, app, icono, titulo, cuerpo
        self.acciones = acciones                                    # incluye "default" (clic en la tarjeta)
        self.urgencia, self.ts = urgencia, ts
        self.tipo = tipo_de(cuerpo, self.botones())
        ms = duracion_ms(expire, self.tipo, urgencia)
        self.dur = None if ms is None else ms / 1000.0
        self.restante = self.dur

    def botones(self):
        """Acciones que se dibujan como botón (la clave 'default' es el clic en la tarjeta)."""
        return [a for a in self.acciones if a[0] != "default"][:3]

    def a_dict(self):
        return {"id": self.id, "app": self.app, "icono": self.icono, "titulo": self.titulo, "cuerpo": self.cuerpo,
                "acciones": [list(a) for a in self.acciones], "urgencia": self.urgencia, "tipo": self.tipo,
                "dur": self.dur, "restante": self.restante, "ts": self.ts}


TITULOS_ISLA = ("Dictado",)        # avisos que no abren tarjeta: se dicen en una línea de la isla (el ticker fijo)
SEG_LINEA = 4


class Gestor:
    def __init__(self, historial=None, ruta_config=None, reloj=time.time, emitir_cerrado=None, emitir_accion=None,
                 al_cambiar=None):
        self.hist = historial or Historial()
        self.ruta_config = ruta_config
        self.reloj = reloj
        self.emitir_cerrado = emitir_cerrado or (lambda i, m: None)
        self.emitir_accion = emitir_accion or (lambda i, k: None)
        self.al_cambiar = al_cambiar or (lambda: None)
        self.linea = ""
        self._l = threading.RLock()
        cfg = leer_config(ruta_config)
        self.dnd = bool(cfg.get("dnd", False))
        self.silenciados = int(cfg.get("silenciados", 0)) if self.dnd else 0
        self.activos, self.cola = [], []
        self.menu_abierto = False
        self.puntero = False
        self.expandido = False
        self._sig = self.hist.ultimo_id() + 1

    # ------------------------------------------------------------ entrada
    def _buscar(self, id_):
        for lista in (self.activos, self.cola):
            for i, a in enumerate(lista):
                if a.id == id_:
                    return lista, i
        return None, -1

    def notificar(self, app="", replaces_id=0, icono="", titulo="", cuerpo="", acciones=(), hints=None, expire=-1):
        """Implementa Notify. Devuelve el id (u32 creciente). Siempre va al historial; se muestra salvo DND
        (los críticos se muestran igual)."""
        with self._l:
            hints = hints or {}
            urg = urgencia_de(hints)
            acc = parsear_acciones(acciones)
            lista, pos = self._buscar(int(replaces_id)) if replaces_id else (None, -1)
            id_ = int(replaces_id) if pos >= 0 else self._sig
            if pos < 0:
                self._sig += 1
            if not icono:                                    # sin app_icon: el .desktop o la imagen que mandó en los hints
                icono = str(hints.get("desktop-entry") or hints.get("image-path") or hints.get("image_path") or "")
            a = Aviso(id_, str(app)[:80], str(icono or ""), str(titulo or "").strip(), texto_plano(cuerpo), acc, urg,
                      int(expire), self.reloj())
            if a.titulo in TITULOS_ISLA:                    # sin tarjeta: el texto sale de la isla dinámica, unos segundos
                self.linea = a.cuerpo
                self.al_cambiar()
                return id_
            self.hist.agregar({"id": id_, "app": a.app, "icono": a.icono, "titulo": a.titulo, "cuerpo": a.cuerpo,
                               "ts": a.ts, "leido": False, "acciones": a.acciones})
            if pos >= 0:
                lista[pos] = a                              # reemplazo en el lugar (mismo id, tiempo reiniciado)
            elif self.dnd and urg < 2:
                self.silenciados += 1
                escribir_config({"silenciados": self.silenciados}, self.ruta_config)
            elif len(self.activos) < MAX_ACTIVOS:
                self.activos.insert(0, a)
            else:
                self.cola.append(a)
        self.al_cambiar()
        return id_

    # ------------------------------------------------------------ salida
    def cerrar(self, id_, motivo=MOTIVO_USUARIO):
        """Cierra un aviso activo o en cola. Devuelve True si existía. Emite NotificationClosed."""
        with self._l:
            lista, pos = self._buscar(id_)
            if pos < 0:
                return False
            lista.pop(pos)
            self._promover()
        self.emitir_cerrado(id_, motivo)
        self.al_cambiar()
        return True

    def cerrar_todos(self, motivo=MOTIVO_USUARIO):
        with self._l:
            ids = [a.id for a in self.activos] + [a.id for a in self.cola]
            self.activos, self.cola = [], []
            self.expandido = False
        for i in ids:
            self.emitir_cerrado(i, motivo)
        if ids:
            self.al_cambiar()
        return len(ids)

    def cerrar_visible(self):
        """El aviso del tope (el más nuevo). Devuelve su id o None."""
        with self._l:
            i = self.activos[0].id if self.activos else None
        if i is not None:
            self.cerrar(i, MOTIVO_USUARIO)
        return i

    def invocar(self, id_, clave):
        """Clic en un botón (o en la tarjeta: clave 'default'): ActionInvoked y el aviso se cierra (motivo 2)."""
        with self._l:
            lista, pos = self._buscar(id_)
            if pos < 0 or clave not in [a[0] for a in lista[pos].acciones]:
                return False
        self.hist.marcar_leidos(id_)
        self.emitir_accion(id_, clave)
        self.cerrar(id_, MOTIVO_USUARIO)
        return True

    def tarjeta(self, id_):
        """Clic en el cuerpo de una tarjeta: acción 'default' si la tiene; si no, solo se descarta."""
        with self._l:
            lista, pos = self._buscar(id_)
            if pos < 0:
                return False
            tiene = any(a[0] == "default" for a in lista[pos].acciones)
        return self.invocar(id_, "default") if tiene else self.cerrar(id_, MOTIVO_USUARIO)

    def _promover(self):
        while self.cola and len(self.activos) < MAX_ACTIVOS:
            self.activos.insert(0, self.cola.pop(0))
        if len(self.activos) <= 1:
            self.expandido = False
        if not self.activos:
            self.puntero = False            # sin aviso no hay nada bajo el puntero

    # ------------------------------------------------------------ tiempo
    def congelado(self):
        return self.menu_abierto or self.puntero

    def tick(self, dt):
        """Avanza dt segundos los vencimientos de lo que se está mostrando. Devuelve los ids vencidos."""
        with self._l:
            if self.congelado() or not self.activos or dt <= 0:
                return []
            vencidos = []
            for a in self.activos:
                if a.restante is not None:
                    a.restante -= dt
                    if a.restante <= 0:
                        vencidos.append(a.id)
            hay_largo = any(a.tipo == "largo" for a in self.activos)
        for i in vencidos:
            self.cerrar(i, MOTIVO_VENCIO)
        if not vencidos and hay_largo:
            self.al_cambiar()                              # la barra `vence` se redibuja
        return vencidos

    def proximo_vencimiento(self):
        """Segundos hasta que venza el próximo aviso mostrado (None si ninguno vence o está congelado)."""
        with self._l:
            if self.congelado():
                return None
            r = [a.restante for a in self.activos if a.restante is not None]
            return max(0.0, min(r)) if r else None

    # ------------------------------------------------------------ presentación
    def set_menu_abierto(self, v):
        with self._l:
            if self.menu_abierto == bool(v):
                return
            self.menu_abierto = bool(v)
        self.al_cambiar()

    def pausar(self, v):
        """El puntero está (o no) sobre el aviso: pausa los vencimientos."""
        with self._l:
            if self.puntero == bool(v):
                return
            self.puntero = bool(v)
        self.al_cambiar()

    def expandir(self, v=True):
        with self._l:
            self.expandido = bool(v) and len(self.activos) > 1
        self.al_cambiar()

    def visibles(self):
        """Avisos a dibujar ahora ([] mientras haya un menú abierto: el menú tiene prioridad)."""
        with self._l:
            return [] if self.menu_abierto else list(self.activos)

    def escena(self):
        """('corto'|'largo'|'botones'|'pila'|'pila_abierta', [dict de aviso]) o None."""
        v = self.visibles()
        if not v:
            return None
        if len(v) == 1:
            return v[0].tipo, [v[0].a_dict()]
        return ("pila_abierta" if self.expandido else "pila"), [a.a_dict() for a in v]

    # ------------------------------------------------------------ No molestar y estado
    def set_dnd(self, v):
        v = bool(v)
        with self._l:
            if v == self.dnd:
                return False
            self.dnd = v
            if not v:
                self.silenciados = 0
            escribir_config({"dnd": v, "silenciados": self.silenciados}, self.ruta_config)
        self.al_cambiar()
        return True

    def marcar_leidos(self, id_=None):
        n = self.hist.marcar_leidos(id_)
        if n:
            self.al_cambiar()
        return n

    def borrar(self, id_=None):
        n = self.hist.borrar(id_)
        if n:
            self.al_cambiar()
        return n

    def abrir_menu_avisos(self):
        """Abrir el menú Avisos marca todo como leído (apaga el badge)."""
        return self.marcar_leidos()

    def limpiar_linea(self):
        if self.linea:
            self.linea = ""
            self.al_cambiar()

    def estado(self):
        """Claves que se vuelcan al estado de la barra (voz-barra-ctl estado)."""
        nl = self.hist.no_leidos()
        return {"linea_isla": self.linea, "avisos": nl, "no_leidos": nl, "silenciados": self.silenciados, "dnd": self.dnd}


def ticker_dnd(est):
    """Renglón del ticker con No molestar activo; None si no aplica."""
    if est.get("dnd"):
        n = int(est.get("silenciados", 0))
        return f"No molestar · {n} aviso{'' if n == 1 else 's'} guardado{'' if n == 1 else 's'}"
    return None


# ---------------------------------------------------------------- órdenes de voz-barra-ctl
def comando(g, args):
    """Órdenes `historial ...` y `cerrar-aviso ...` del socket de control (hilo seguro). Devuelve una línea."""
    if not args:
        return "error: orden vacía"
    o, r = args[0], args[1:]
    if o == "historial":
        if not r or r[0].isdigit():
            n = int(r[0]) if r else 20
            return json.dumps(g.hist.recientes(min(n, 300)), ensure_ascii=False, separators=(",", ":"))
        if r[0] == "borrar" and len(r) <= 2 and (len(r) == 1 or r[1].isdigit()):
            return "ok " + str(g.borrar(int(r[1]) if len(r) == 2 else None))
        if r[0] == "leidos" and len(r) == 1:
            return "ok " + str(g.marcar_leidos())
        return "error: historial [N] | historial borrar [id] | historial leidos"
    if o == "cerrar-aviso":
        if not r:
            i = g.cerrar_visible()
            return "ok " + str(i) if i is not None else "error: no hay avisos visibles"
        if r[0] == "todos" and len(r) == 1:
            return "ok " + str(g.cerrar_todos())
        if len(r) == 1 and r[0].isdigit():
            return "ok" if g.cerrar(int(r[0]), MOTIVO_USUARIO) else "error: no existe el aviso " + r[0]
        return "error: cerrar-aviso [id|todos]"
    return "error: orden desconocida"
