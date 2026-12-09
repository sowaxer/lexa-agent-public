"""Vidrio classy semitransparente: Figtree (+ Adwaita Sans), radios y paleta.

ESCALA_FUENTE agranda tipografía, paddings y anchos mínimos (1.2 = +20 %).
Los radios de la maqueta (ventana 24, tarjetas 12) no se escalan.
CONTENIDO_MAX ~1600: el contenido usa todo el ancho con márgenes laterales.
Tema oscuro: clase window.flow-lexa.tema-oscuro (y flow-pildora.tema-oscuro).
"""

ESCALA_FUENTE = 1.2
RADIO_VENTANA = 24
CONTENIDO_MAX = 1600
MARGEN_LATERAL = 48
SEPARACION_PAGINA = 20
RADIO_BOTON = 8
RADIO_TARJETA = 12
FUENTE = '"Figtree", "Adwaita Sans", "Cantarell", sans-serif'

_PROVIDER = None


def px(n):
    """Pixeles a escala, redondeados (14 → 17 con 1.2)."""
    return int(round(float(n) * ESCALA_FUENTE))


def _css_hablantes():
    from flow_lexa.hablantes import css_hablantes
    return css_hablantes()


def _css_oscuro(p=px, radio=RADIO_VENTANA):
    """Overrides de vidrio oscuro bajo window.flow-lexa.tema-oscuro."""
    o = "window.flow-lexa.tema-oscuro"
    return f"""
{o} {{
    background-color: rgba(7, 9, 11, 0.84);
}}
{o} toolbarview,
{o} toastoverlay,
{o} box.cuerpo-ventana,
{o} box.cuerpo-ventana > stack,
{o} box.cuerpo-ventana > overlay,
{o} box.cuerpo-ventana > overlay > stack,
{o} scrolledwindow.pagina {{
    background: transparent;
    background-color: transparent;
}}
{o} box.lado {{
    background-color: rgba(4, 5, 7, 0.60);
    border-right: 1px solid rgba(255, 255, 255, 0.10);
    box-shadow: inset -1px 0 0 rgba(0, 0, 0, 0.35);
}}
{o} label.marca,
{o} label.titulo-pagina,
{o} label.titulo-grande,
{o} .titulo-grande,
{o} label.titulo-seccion,
{o} .titulo-seccion,
{o} label.numero,
{o} label.cuenta-regresiva-num,
{o} label.cuerpo,
{o} .cuerpo,
{o} label.cuerpo-dictado,
{o} .cuerpo-dictado,
{o} label.fila-titulo,
{o} .fila-titulo,
{o} label.vacio-tit,
{o} .vacio-tit,
{o} label.md-h2,
{o} .md-h2,
{o} label.md-li,
{o} .md-li,
{o} label.md-p,
{o} .md-p,
{o} label.grupo-dia,
{o} .grupo-dia,
{o} label.en-min,
{o} .en-min,
{o} label.aviso-deshacer-txt,
{o} .aviso-deshacer-txt,
{o} label.uso-gasto-val,
{o} label.kbd,
{o} .kbd {{
    color: #f5f5f7;
}}
{o} label.fecha-saludo,
{o} .fecha-saludo,
{o} label.sub-pagina,
{o} .sub-pagina,
{o} label.unidad,
{o} label.etiqueta,
{o} label.meta,
{o} .meta,
{o} label.vacio,
{o} .vacio,
{o} label.fila-preview,
{o} .fila-preview,
{o} label.fila-meta,
{o} .fila-meta,
{o} label.estado-anillo,
{o} label.privacidad,
{o} .privacidad,
{o} label.hecho,
{o} .hecho,
{o} label.paso-pendiente,
{o} .paso-pendiente,
{o} label.aviso-hora,
{o} .aviso-hora,
{o} label.prio-p2,
{o} .prio-p2,
{o} expander.mas-opciones title,
{o} expander.mas-opciones > title,
{o} image.aviso-campana {{
    color: #a1a1a6;
}}
{o} label.prio-p3,
{o} .prio-p3 {{
    color: #8e8e93;
}}
{o} image.ico-bloque {{
    color: #c7c7cc;
}}
{o} list.barra-lado label.nav,
{o} list.barra-lado image {{
    color: #c7c7cc;
}}
{o} list.barra-lado row:selected label.nav,
{o} list.barra-lado row:selected image {{
    color: #f5f5f7;
}}
{o} list.barra-lado row:hover {{
    background: rgba(255, 255, 255, 0.05);
}}
{o} box.indicador-nav {{
    background-color: rgba(22, 24, 26, 0.96);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.35);
}}
{o} box.tarjeta, {o} box.tarjeta-kpi,
{o} box.tarjeta-kpi, {o} box.tarjeta {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07),
                0 0 0 1px rgba(255, 255, 255, 0.06),
                0 2px 6px rgba(0, 0, 0, 0.45),
                0 18px 40px rgba(0, 0, 0, 0.50);
}}
{o} box.tarjeta:hover, {o} box.tarjeta-kpi:hover {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09),
                0 0 0 1px rgba(255, 255, 255, 0.09),
                0 3px 8px rgba(0, 0, 0, 0.50),
                0 22px 46px rgba(0, 0, 0, 0.55);
}}
{o} box.tarjeta.clickable:hover {{
    background-color: rgba(22, 24, 26, 0.96);
}}
{o} box.cuenta-regresiva {{
    background-color: rgba(205, 190, 250, 0.08);
}}
{o} box.cuenta-regresiva.urgente {{
    background-color: rgba(255, 107, 120, 0.16);
}}
{o} progressbar.barra-evento trough {{
    background-color: rgba(255, 255, 255, 0.12);
}}
{o} progressbar.barra-evento progress {{
    background-color: #f2f2f4;
}}
{o} label.delta-sube {{
    color: #78bd99;
}}
{o} label.delta-baja {{
    color: #ff8f80;
}}
{o} dialog.alert floating-sheet dimming {{
    background-color: rgba(0, 0, 0, 0.50);
}}
{o} dialog.alert sheet {{
    background-color: rgba(10, 11, 13, 0.97);
    color: #f2f2f4;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.10),
                0 28px 60px rgba(0, 0, 0, 0.55);
}}
{o} dialog.alert sheet label {{
    color: #f2f2f4;
}}
{o} dialog.alert sheet label.body {{
    color: #a8abb4;
}}
{o} dialog.alert sheet entry {{
    background-color: rgba(255, 255, 255, 0.07);
    color: #f2f2f4;
    border-color: rgba(255, 255, 255, 0.12);
}}
{o} dialog.alert sheet entry:focus-within {{
    background-color: rgba(255, 255, 255, 0.11);
    border-color: rgba(205, 190, 250, 0.75);
}}
{o} dialog.alert sheet entry text {{
    color: #f2f2f4;
}}
{o} dialog.alert sheet button {{
    background-color: rgba(255, 255, 255, 0.09);
    color: #f2f2f4;
}}
{o} dialog.alert sheet button:hover {{
    background-color: rgba(255, 255, 255, 0.15);
}}
{o} dialog.alert sheet button.suggested {{
    background-color: #f2f2f4;
    color: #1d1d1f;
}}
{o} dialog.alert sheet button.suggested label {{
    color: #1d1d1f;
}}
{o} dialog.alert sheet button.suggested:hover {{
    background-color: #ffffff;
}}
{o} dialog.alert sheet button.destructive {{
    background-color: rgba(255, 107, 120, 0.16);
}}
{o} dialog.alert sheet button.destructive label {{
    color: #ff7a87;
}}
{o} box.chip-meta,
{o} box.tarjeta-ayuda-voz,
{o} box.evento-cal-celda,
{o} label.kbd,
{o} .kbd {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} box.tarjeta-ayuda-voz {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07),
                0 0 0 1px rgba(255, 255, 255, 0.06),
                0 12px 28px rgba(0, 0, 0, 0.45);
}}
{o} label.tecla-f12, {o} .tecla-f12 {{
    background: rgba(255, 255, 255, 0.12);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14),
                0 2px 0 rgba(0, 0, 0, 0.35);
}}
{o} button.item-menu,
{o} menubutton.item-menu > button {{
    color: #f5f5f7;
}}
{o} button.item-menu:hover,
{o} menubutton.item-menu > button:hover {{
    background: rgba(255, 255, 255, 0.08);
}}
{o} button.item-menu label,
{o} menubutton.item-menu > button label {{
    color: #f5f5f7;
}}
{o} button.item-menu image,
{o} menubutton.item-menu > button image {{
    color: #a1a1a6;
}}
{o} menubutton.combo-vidrio > button {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.30);
}}
{o} menubutton.combo-vidrio > button label,
{o} menubutton.combo-vidrio > button image {{
    color: #f5f5f7;
}}
{o} box.sep {{
    background-color: rgba(255, 255, 255, 0.12);
}}
{o} entry, {o} search, {o} spinbutton {{
    background: rgba(16, 17, 19, 0.90);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 2px rgba(0, 0, 0, 0.25);
}}
{o} entry:focus, {o} entry:focus-visible,
{o} search:focus, {o} search:focus-visible,
{o} spinbutton:focus, {o} spinbutton:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} textview, {o} textview > text {{
    color: #f5f5f7;
}}
{o} box.caja-campo {{
    background: rgba(16, 17, 19, 0.90);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12);
}}
{o} box.caja-campo:focus-within {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} checkbutton, {o} radiobutton {{
    color: #f5f5f7;
}}
{o} checkbutton check, {o} radiobutton radio {{
    border: 2px solid #8e8e93;
    background: rgba(16, 17, 19, 0.90);
}}
{o} checkbutton check:checked, {o} radiobutton radio:checked {{
    background: #f5f5f7;
    border-color: #f5f5f7;
    color: #1d1d1f;
}}
{o} checkbutton:focus-visible check, {o} radiobutton:focus-visible radio {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} button.boton-vidrio {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.30);
}}
{o} button.boton-ghost {{
    color: #f5f5f7;
}}
{o} button.boton-vidrio:hover, {o} button.boton-vidrio:focus {{
    background: rgba(32, 34, 37, 0.94);
}}
{o} button.boton-ghost:hover, {o} button.boton-ghost:focus {{
    background: rgba(255, 255, 255, 0.08);
}}
{o} button.boton-vidrio:focus-visible, {o} button.boton-ghost:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} button.boton-icono {{
    color: #a1a1a6;
}}
{o} button.boton-icono:hover, {o} button.boton-icono:focus {{
    background: rgba(255, 255, 255, 0.08);
    color: #f5f5f7;
}}
{o} button.boton-principal {{
    background: #f5f5f7;
    background-image: linear-gradient(180deg, #ffffff 0%, #e8e8ed 100%);
    color: #1d1d1f;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 4px 12px rgba(0, 0, 0, 0.35);
}}
{o} button.boton-principal:hover, {o} button.boton-principal:focus {{
    background: #ffffff;
    background-image: linear-gradient(180deg, #ffffff 0%, #f0f0f5 100%);
}}
{o} button.boton-principal:active {{
    background: #d1d1d6;
    background-image: none;
}}
{o} button.boton-principal.boton-grande:active {{
    transform: scale(0.96);
    transition: transform 90ms ease-out;
}}
button.boton-principal:focus-visible {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 2px #f5f5f7, 0 0 0 4px rgba(245, 245, 247, 0.30);
}}
{o} button.boton-principal:disabled,
{o} button.boton-principal:disabled:hover,
{o} button.boton-principal:disabled label {{
    background: #f5f5f7;
    background-image: none;
    color: #1d1d1f;
}}
{o} box.lado-llamadas {{
    background-color: rgba(4, 5, 7, 0.42);
    border-right: 1px solid rgba(255, 255, 255, 0.10);
    box-shadow: inset -1px 0 0 rgba(0, 0, 0, 0.35);
}}
{o} list.lista-llamadas row:hover {{
    background: rgba(255, 255, 255, 0.06);
}}
{o} list.lista-llamadas row:selected,
{o} list.lista-llamadas row:selected:hover,
{o} list.lista-llamadas row:selected:focus {{
    background: rgba(22, 24, 26, 0.96);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10),
                0 0 0 1px rgba(255, 255, 255, 0.14),
                0 2px 8px rgba(0, 0, 0, 0.28);
}}
{o} box.ico-tipo-grab {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} box.ico-tipo-grab image {{ color: #a1a1a6; }}
{o} box.ico-grabar-mic {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} box.ico-grabar-mic image {{ color: #f5f5f7; }}
{o} label.grabar-tit, {o} .grabar-tit {{ color: #f5f5f7; }}
{o} label.grabar-sub, {o} .grabar-sub {{ color: #a1a1a6; }}
{o} label.enlace-nota-txt, {o} .enlace-nota-txt {{ color: #a1a1a6; }}
{o} button.enlace-nota image {{ color: #a1a1a6; }}
{o} label.grupo-dia, {o} .grupo-dia {{ color: #a1a1a6; }}
{o} box.bloque-md {{
    background: rgba(12, 13, 15, 0.95);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}}
{o} label.fila-ajustes-sub, {o} .fila-ajustes-sub {{ color: #a1a1a6; }}
{o} expander.mas-opciones title,
{o} expander.mas-opciones > title,
{o} expander.mas-opciones title label,
{o} expander.mas-opciones arrow {{
    color: #f5f5f7;
    opacity: 1;
}}
{o} button.boton-hora {{
    background: rgba(32, 34, 37, 0.94);
    color: #f5f5f7;
}}
{o} entry.campo-compacto {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
}}
{o} label.unidad-ctrl {{ color: #a1a1a6; }}
{o} box.detalle-notas {{
    background-color: rgba(3, 4, 5, 0.90);
    background-image: linear-gradient(180deg, rgba(12, 13, 15, 0.95) 0%,
                                      rgba(3, 4, 5, 0.90) 100%);
}}
{o} box.stat-lexa {{
    border-left: 1px solid rgba(255, 255, 255, 0.12);
}}
{o} label.barra-chip {{ background: rgba(21, 19, 31, 0.16); color: #15131f; }}
{o} entry.barra-campo {{
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.14);
    color: #f1f0f6;
}}
{o} entry.barra-campo:focus-within {{ border-color: #CDBEFA; }}
{o} box.panel-lexa {{
    background-color: rgba(24, 22, 36, 0.98);
    border: 1px solid rgba(205, 190, 250, 0.28);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}}
{o} button.boton-principal.boton-acceso {{
    background-color: #CDBEFA;
    background-image: none;
    box-shadow: none;
    color: #15131f;
}}
{o} button.boton-principal.boton-acceso label {{
    color: #15131f;
}}
{o} box.punto-orden.orden-local {{ background-color: #CDBEFA; }}
{o} box.punto-orden.orden-ia {{ background-color: #9C8FE8; }}
{o} box.punto-orden.orden-aprendido {{ background-color: #6F64D6; }}
{o} box.punto-orden.orden-fallo {{ background-color: #6f7480; }}
{o} box.heroe-lexa,
{o} box.tarjeta-hist {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.10);
}}
{o} box.nivel-audio,
{o} box.barra-gasto {{
    background: rgba(255, 255, 255, 0.12);
}}
{o} box.barra-gasto-lleno,
{o} box.punto-estado.activo {{
    background: #f5f5f7;
}}
{o} box.fila-tarea:hover {{
    background: rgba(205, 190, 250, 0.07);
}}
{o} box.chip-sync {{
    background: rgba(255, 255, 255, 0.08);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 6px 14px rgba(0, 0, 0, 0.22);
}}
{o} box.punto-sync {{
    background: #78BD99;
}}
{o} button.boton-mini {{
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.35), 0 8px 18px rgba(0, 0, 0, 0.25);
}}
{o} box.tarea-card {{
    background: rgba(255, 255, 255, 0.07);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 10px 24px rgba(0, 0, 0, 0.22);
}}
{o} box.tarea-card:hover {{
    background: rgba(255, 255, 255, 0.11);
}}
{o} label.chip-fecha {{
    color: #CDBEFA;
    background: rgba(205, 190, 250, 0.14);
}}
{o} box.segmento {{
    background: rgba(255, 255, 255, 0.07);
}}
{o} box.segmento button.chip {{
    background: transparent;
    color: #a3aab3;
}}
{o} box.segmento button.chip.activo {{
    background: rgba(205, 190, 250, 0.18);
    color: #CDBEFA;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30);
}}
{o} box.hoy-fila.proximo {{
    background: rgba(205, 190, 250, 0.12);
}}
{o} box.tarjeta-hist {{
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 8px 22px rgba(0, 0, 0, 0.22);
}}
{o} box.chip-fecha-hist {{
    background: rgba(205, 190, 250, 0.14);
}}
{o} box.chip-fecha-hist label {{
    color: #CDBEFA;
}}
{o} box.uso-gasto-fila:hover {{
    background: rgba(205, 190, 250, 0.12);
}}
{o} label.hoy-hora {{
    color: #CDBEFA;
}}
{o} label.hoy-badge {{
    color: #CDBEFA;
    background: rgba(205, 190, 250, 0.14);
}}
{o} box.grilla-semana {{
    background-color: rgba(6, 7, 8, 0.94);
}}
{o} box.col-dia-cal {{
    border-left: 1px solid rgba(255, 255, 255, 0.08);
}}
{o} box.evento-cal-celda {{
    background: rgba(255, 255, 255, 0.07);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 8px 22px rgba(0, 0, 0, 0.22);
}}
{o} box.evento-cal-celda label.hora-evento {{
    color: #CDBEFA;
}}
{o} box.col-dia-cal.col-hoy {{
    background: linear-gradient(180deg, rgba(205, 190, 250, 0.10) 0%, rgba(205, 190, 250, 0) 70%);
    border-top: 2px solid #CDBEFA;
}}
{o} entry.titulo-doc {{
    color: #f5f5f7;
}}
{o} box.caja-mis-notas {{
    background: rgba(12, 13, 15, 0.95);
}}
{o} menubutton.menu-mas > button {{
    color: #f5f5f7;
    background: rgba(255, 255, 255, 0.10);
}}
{o} menubutton.menu-mas > button:hover {{
    background: rgba(255, 255, 255, 0.16);
}}
{o} list.lista-ajustes row:hover {{
    background: rgba(255, 255, 255, 0.05);
}}
{o} list.lista-ajustes row:selected, {o} list.lista-ajustes row:selected:hover {{
    background: rgba(255, 255, 255, 0.14);
}}
{o} box.ajustes-lado {{
    background: transparent;
    box-shadow: none;
}}
{o} list.lista-ajustes row:hover {{
    background: rgba(255, 255, 255, 0.05);
}}
{o} list.lista-ajustes row:selected {{
    background: rgba(22, 24, 26, 0.96);
    box-shadow: none;
}}
{o} list.lista-ajustes row:focus-visible {{
    outline: 2px solid rgba(255, 255, 255, 0.5);
    outline-offset: -2px;
}}
{o} list.lista-ajustes image {{
    color: #c7c7cc;
    opacity: 1;
}}
{o} list.lista-ajustes row:selected image {{
    color: #f5f5f7;
}}
{o} list.lista-ajustes label.cuerpo {{
    color: #f5f5f7;
}}
{o} box.check, {o} button.check-boton {{
    border: 2px solid #8e8e93;
    background: rgba(16, 17, 19, 0.90);
}}
{o} button.check-boton:hover, {o} button.check-boton:focus {{
    background: rgba(205, 190, 250, 0.12);
    border-color: #CDBEFA;
}}
{o} box.check.hecho, {o} button.check-boton.hecho, {o} button.check-boton.hecho:hover {{
    background: #CDBEFA;
    border: none;
}}
{o} button.check-boton.hecho:active {{
    background: #d1d1d6;
}}
{o} label.check-ok, {o} image.check-ok {{
    color: #1d1d1f;
}}
{o} dropdown.combo-vidrio > button,
{o} dropdown.combo-vidrio > button.combo,
{o} dropdown.combo-vidrio > button.toggle,
{o} dropdown.combo-vidrio > button:hover,
{o} dropdown.combo-vidrio > button:active,
{o} dropdown.combo-vidrio > button:checked,
{o} dropdown.combo-vidrio > button:focus,
{o} dropdown.combo-vidrio > button:focus-visible,
{o} dropdown.combo-vidrio > button:disabled,
{o} dropdown.combo-vidrio > button:backdrop {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.30);
}}
{o} dropdown.combo-vidrio > button:hover,
{o} dropdown.combo-vidrio > button:checked,
{o} dropdown.combo-vidrio > button:focus,
{o} dropdown.combo-vidrio > button:focus-visible {{
    background: rgba(32, 34, 37, 0.94);
}}
{o} dropdown.combo-vidrio > button:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} dropdown.combo-vidrio > button label,
{o} dropdown.combo-vidrio > button image,
{o} dropdown.combo-vidrio > button arrow {{
    color: #f5f5f7;
}}
{o} popover, {o} popover.background, {o} popover.menu, {o} dropdown popover {{
    background-color: rgba(12, 13, 15, 0.95);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 10px 28px rgba(0, 0, 0, 0.40);
}}
{o} popover > contents, {o} popover.background > contents,
{o} popover.menu > contents, {o} dropdown popover > contents {{
    color: #f5f5f7;
}}
{o} popover listview row, {o} popover.menu listview row,
{o} dropdown popover listview row {{
    color: #f5f5f7;
}}
{o} popover listview row:selected,
{o} popover.menu listview row:selected,
{o} dropdown popover listview row:selected,
{o} popover listview row:hover,
{o} popover.menu listview row:hover,
{o} dropdown popover listview row:hover {{
    background: rgba(255, 255, 255, 0.10);
    color: #f5f5f7;
}}
{o} popover listview row image, {o} dropdown popover listview row image {{
    color: #f5f5f7;
}}
{o} box.aviso-deshacer {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 8px 22px rgba(0, 0, 0, 0.35);
}}
{o} box.buscar-fondo {{
    background: rgba(0, 0, 0, 0.45);
}}
{o} box.buscar-vidrio {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 18px 40px rgba(0, 0, 0, 0.40);
}}
{o} list.lista-buscar row:hover,
{o} list.lista-buscar row:selected {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} button.chip {{
    background: rgba(255, 255, 255, 0.10);
    color: #c7c7cc;
}}
{o} button.chip:hover {{
    background: rgba(255, 255, 255, 0.14);
}}
{o} button.chip.activo {{
    background: #f5f5f7;
    color: #1d1d1f;
}}
{o} box.fila-tarea.sel {{
    background: rgba(255, 255, 255, 0.08);
}}
{o} box.fila-tarea.vencida {{
    background: rgba(255, 69, 58, 0.16);
}}
{o} box.fila-tarea.vencida.sel {{
    background: rgba(255, 69, 58, 0.24);
}}
box.tarea-card {{
    background: rgba(255, 255, 255, 0.80);
    border-radius: 16px;
    padding: {p(22)}px {p(24)}px;
    min-height: {p(52)}px;
    box-shadow: 0 1px 2px rgba(15, 42, 30, 0.08), 0 10px 24px rgba(15, 42, 30, 0.08);
}}
box.tarea-card:hover {{
    background: rgba(255, 255, 255, 0.95);
}}
box.tarea-card.vencida {{
    background: rgba(255, 255, 255, 0.80);
    box-shadow: inset 0 0 0 1px rgba(196, 61, 75, 0.35),
                0 10px 24px rgba(15, 42, 30, 0.08);
}}
box.segmento {{
    background: rgba(15, 42, 30, 0.08);
    border-radius: 14px;
    padding: {p(4)}px;
}}
box.segmento button.chip {{
    background: transparent;
    background-image: none;
    box-shadow: none;
    color: #4a5066;
    min-height: 0;
    padding: {p(8)}px {p(26)}px;
    font-size: {p(14)}px;
    border-radius: 10px;
}}
box.segmento button.chip.activo {{
    background: #ffffff;
    color: #0F2A1E;
    font-weight: 400;
    box-shadow: 0 1px 2px rgba(15, 42, 30, 0.16), 0 6px 14px rgba(15, 42, 30, 0.12);
}}
box.fila-chips.segmento button.chip {{
    padding: {p(8)}px {p(10)}px;
}}
label.titulo-tarea {{
    font-size: {p(17)}px;
    font-weight: 500;
}}
label.chip-fecha {{
    color: #0F2A1E;
    background: rgba(15, 42, 30, 0.09);
    border-radius: 999px;
    padding: 1px {p(10)}px;
    font-weight: 400;
}}
{o} button.keycap, {o} label.keycap {{
    background: rgba(22, 24, 26, 0.96);
    background-image: linear-gradient(180deg, rgba(72,72,76,0.90) 0%,
                                      rgba(44,44,48,0.80) 100%);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14),
                0 2px 0 rgba(0, 0, 0, 0.35);
}}
{o} button.keycap:hover, {o} button.keycap:focus {{
    background: rgba(70, 73, 75, 0.95);
}}
{o} label.fila-ajustes-tit, {o} .fila-ajustes-tit {{ color: #f5f5f7; }}
{o} label.fila-ajustes-sub, {o} .fila-ajustes-sub {{ color: #a1a1a6; }}
{o} box.fila-ajustes image.fila-ajustes-icono {{ color: #a1a1a6; }}
{o} label.alerta, {o} .alerta {{
    color: #ff8a9a;
}}
{o} label.cerebro-ok, {o} .cerebro-ok,
{o} label.paso-ok, {o} .paso-ok {{
    color: #6fcf97;
}}
/* Rojo de peligro con contraste >= 3.5:1 sobre fondo oscuro. */
{o} button.boton-peligro,
{o} button.boton-peligro label,
{o} label.vencida, {o} .vencida,
{o} label.prio-p1, {o} .prio-p1,
{o} label.menu-peligro, {o} .menu-peligro,
{o} button.item-menu-peligro label,
{o} button.item-menu-peligro image {{
    color: #ff8a9a;
}}
"""


def _css_movimiento():
    """Movimiento fino: levantar al pasar, hundir al apretar, fundidos suaves.

    Solo transform/transition: no cambia tamaños ni posiciones de reposo.
    Va antes de _css_oscuro (las sombras oscuras siguen ganando).
    """
    curva = "cubic-bezier(0.22, 1, 0.36, 1)"
    return f"""
@keyframes bloque-entra-b {{
    from {{ opacity: 0; transform: translateY(14px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}
box.entra-bloque-b, flowbox.entra-bloque-b {{
    animation: bloque-entra-b 250ms ease-out both;
}}
box.tarjeta, box.tarjeta-kpi, box.heroe-lexa, box.tarjeta-hist,
box.tarjeta-ayuda-voz, box.tarea-card {{
    transition: transform 240ms {curva}, box-shadow 240ms ease-out,
                background-color 200ms ease-out, opacity 200ms ease-out;
}}
box.tarjeta:hover, box.tarjeta-kpi:hover, box.heroe-lexa:hover,
box.tarjeta-hist:hover, box.tarjeta-ayuda-voz:hover, box.tarea-card:hover {{
    transform: translateY(-2px);
}}
button.boton-vidrio,
button.boton-ghost,
button.boton-icono,
button.boton-mini,
button.boton-principal {{
    transition: transform 200ms {curva}, box-shadow 200ms ease-out,
                background-color 180ms ease-out, background 180ms ease-out,
                color 180ms ease-out;
}}
button.boton-vidrio:hover, button.boton-principal:hover, button.boton-mini:hover {{
    transform: translateY(-1px);
}}
button.boton-vidrio:active,
button.boton-ghost:active,
button.boton-icono:active,
button.boton-mini:active,
button.boton-principal:active {{
    transform: scale(0.96);
    transition-duration: 90ms;
}}
list.barra-lado row box.fila-nav {{
    transition: transform 220ms {curva};
}}
list.barra-lado row:hover box.fila-nav {{
    transform: translateX(3px);
}}
list.barra-lado row:selected box.fila-nav {{
    transform: translateX(0);
}}
list.barra-lado row, list.barra-lado row image, list.barra-lado row label.nav {{
    transition: background 180ms ease-out, color 180ms ease-out;
}}
box.segmento button.chip {{
    transition: background-color 220ms ease-out, color 220ms ease-out,
                box-shadow 220ms ease-out, transform 200ms {curva};
}}
box.segmento button.chip:hover {{
    transform: translateY(-1px);
}}
box.segmento button.chip:active {{
    transform: scale(0.96);
}}
box.fila-tarea,
box.hoy-fila,
box.fila-ajustes,
list.lista-llamadas row,
button.item-menu {{
    transition: background-color 180ms ease-out, background 180ms ease-out,
                box-shadow 180ms ease-out, transform 200ms {curva};
}}
box.fila-tarea:hover {{
    transform: translateX(2px);
}}
box.chip-meta,
label.chip-fecha,
box.chip-fecha-hist {{
    transition: background-color 200ms ease-out, color 200ms ease-out;
}}
entry, search, spinbutton, box.caja-campo {{
    transition: box-shadow 180ms ease-out, background-color 180ms ease-out;
}}
window.flow-lexa.reducir-movimiento box:hover,
window.flow-lexa.reducir-movimiento button:hover,
window.flow-lexa.reducir-movimiento button:active,
window.flow-lexa.reducir-movimiento list.barra-lado row:hover box.fila-nav {{
    transform: none;
}}
window.flow-lexa.reducir-movimiento box.entra-bloque-b,
window.flow-lexa.reducir-movimiento flowbox.entra-bloque-b {{
    animation: none;
    opacity: 1;
    transform: none;
}}
"""


def _css_ventana(p=px, radio=RADIO_VENTANA):
    return f"""
window.flow-lexa, window.flow-lexa * {{
    font-family: {FUENTE};
    letter-spacing: -0.15px;
    font-weight: 450;
}}
window.flow-lexa {{
    background-color: rgba(255, 255, 255, 0.72);
    border-radius: {radio}px;
}}
window.flow-lexa.csd {{
    border-radius: {radio}px;
}}
window.flow-lexa toolbarview,
window.flow-lexa toastoverlay,
box.cuerpo-ventana {{
    background: transparent;
    border-radius: {radio}px;
}}
box.cuerpo-ventana > stack,
box.cuerpo-ventana > overlay,
box.cuerpo-ventana > overlay > stack {{
    border-top-right-radius: {radio}px;
    border-bottom-right-radius: {radio}px;
    background-color: transparent;
}}
window.flow-lexa headerbar {{
    background: transparent;
    box-shadow: none;
    border: none;
    min-height: 0;
    padding: 0;
}}
window.flow-lexa headerbar:backdrop {{
    background: transparent;
}}
window.flow-lexa headerbar windowtitle {{
    opacity: 0;
    min-height: 0;
    font-size: 0;
}}
box.lado {{
    background-color: rgba(240, 242, 246, 0.72);
    border-right: 1px solid rgba(255, 255, 255, 0.55);
    box-shadow: inset -1px 0 0 rgba(16, 18, 27, 0.08);
    padding: {p(14)}px {p(12)}px {p(12)}px;
    min-width: {p(248)}px;
    border-top-left-radius: {radio}px;
    border-bottom-left-radius: {radio}px;
}}
label.marca {{
    color: #1d1d1f;
    font-weight: 600;
    font-size: {p(16)}px;
    letter-spacing: -0.3px;
}}
list.barra-lado {{
    background: transparent;
    margin-top: {p(4)}px;
}}
list.barra-lado row {{
    border-radius: 10px;
    margin: 2px 0;
    padding: 0;
    min-height: {p(36)}px;
    background: transparent;
    box-shadow: none;
}}
list.barra-lado row:hover {{
    background: rgba(118, 118, 128, 0.07);
}}
list.barra-lado row:selected:hover {{
    background: transparent;
}}
list.barra-lado row:focus-visible {{
    outline: 2px solid rgba(42, 33, 69, 0.45);
    outline-offset: -2px;
}}
list.barra-lado row:focus,
list.barra-lado row:selected:focus {{
    outline: none;
    border: none;
    box-shadow: none;
}}
list.barra-lado row:selected,
list.barra-lado row:selected:hover,
list.barra-lado row:selected:focus,
list.barra-lado row:selected:focus-visible {{
    background: transparent;
    outline: none;
    border: none;
    box-shadow: none;
}}
box.indicador-nav {{
    background-color: rgba(255, 255, 255, 0.78);
    border-radius: 10px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 1px 3px rgba(16, 18, 27, 0.08);
}}
image.ico-bloque {{
    color: #3a3d45;
    opacity: 1;
}}
box.fila-nav {{
    padding: {p(8)}px {p(14)}px;
    min-height: {p(36)}px;
}}
list.barra-lado label.nav {{
    color: #3a3d45;
    font-size: {p(15)}px;
    font-weight: 450;
}}
list.barra-lado row:selected label.nav {{
    color: #1d1d1f;
    font-weight: 400;
}}
list.barra-lado image {{
    color: #3a3d45;
}}
list.barra-lado row:selected image {{
    color: #1d1d1f;
}}
label.uso-gasto-val {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
}}
scrolledwindow.pagina {{ background: transparent; }}
flowboxchild {{ padding: 0; }}
box.pagina {{
    padding: {p(28)}px {p(MARGEN_LATERAL)}px {p(44)}px;
    margin: 0;
}}
label.titulo-pagina {{
    color: #1d1d1f;
    font-weight: 400;
    font-size: {p(32)}px;
    margin: 0;
    padding: 0;
    letter-spacing: -0.6px;
}}
label.titulo-grande, .titulo-grande {{
    color: #1d1d1f;
    font-weight: 400;
    font-size: {p(32)}px;
    letter-spacing: -0.6px;
}}
label.fecha-saludo, .fecha-saludo {{
    color: #5f6168;
    font-size: {p(14)}px;
    font-weight: 450;
}}
label.sub-pagina, .sub-pagina {{
    color: #5f6168;
    font-size: {p(14)}px;
    font-weight: 600;
}}
label.titulo-seccion, .titulo-seccion {{
    color: #1d1d1f;
    font-size: {p(19)}px;
    font-weight: 600;
    letter-spacing: -0.35px;
}}
box.tarjeta, box.tarjeta-kpi {{
    background-color: rgba(255, 255, 255, 0.60);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.90) 0%,
                                      rgba(255, 255, 255, 0.52) 100%);
    border: none;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.75),
                0 0 0 1px rgba(30, 38, 90, 0.06),
                0 2px 6px rgba(30, 38, 90, 0.08),
                0 18px 40px rgba(30, 38, 90, 0.10);
    border-radius: {RADIO_TARJETA}px;
    transition: opacity 200ms ease-out, transform 200ms ease-out,
                box-shadow 200ms ease-out;
}}
box.tarjeta.clickable:hover {{
    background-color: rgba(255, 255, 255, 0.78);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 1px rgba(30, 38, 90, 0.08),
                0 3px 8px rgba(30, 38, 90, 0.10),
                0 22px 46px rgba(30, 38, 90, 0.12);
}}
box.tarjeta-kpi {{
    border-radius: {RADIO_TARJETA}px;
    padding: {p(14)}px {p(18)}px {p(10)}px;
    border-bottom: none;
    background-color: rgba(255, 255, 255, 0.60);
    min-height: {p(80)}px;
}}
box.tarjeta {{
    border-radius: {RADIO_TARJETA}px;
    padding: {p(18)}px {p(18)}px;
    border-bottom: none;
    background-color: rgba(255, 255, 255, 0.60);
}}
label.numero {{
    color: #1d1d1f;
    font-weight: 500;
    font-size: {p(36)}px;
    letter-spacing: -1px;
    font-feature-settings: "tnum";
}}
box.tarjeta-kpi label.numero {{
    font-size: {p(30)}px;
}}
label.unidad {{
    color: #5f6168;
    font-size: {p(15)}px;
    font-weight: 450;
    letter-spacing: -0.2px;
}}
label.etiqueta {{
    color: #5f6168;
    font-size: {p(13)}px;
    font-weight: 500;
}}
label.meta, .meta {{ color: #5f6168; font-size: {p(13)}px; font-weight: 450; }}
label.cuerpo, .cuerpo {{ color: #1d1d1f; font-size: {p(15)}px; font-weight: 450; }}
label.cuerpo-dictado, .cuerpo-dictado {{ color: #1d1d1f; font-size: {p(15)}px; font-weight: 450; }}
label.vacio, .vacio {{ color: #5f6168; font-size: {p(15)}px; font-weight: 450; }}
box.chip-fecha-hist {{
    background: rgba(42, 33, 69, 0.09);
}}
box.chip-fecha-hist label {{
    color: #2A2145;
    font-weight: 400;
}}
box.sep {{ background-color: rgba(16, 18, 27, 0.10); min-height: 1px; }}
entry, search, spinbutton {{
    border-radius: 12px;
    min-height: {p(44)}px;
    background: rgba(255, 255, 255, 0.72);
    border: none;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 2px rgba(16, 18, 27, 0.06);
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 450;
    padding: 0 {p(14)}px;
}}
entry:focus, entry:focus-visible, search:focus, search:focus-visible,
spinbutton:focus, spinbutton:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
    outline: none;
}}
entry:disabled, search:disabled, spinbutton:disabled {{
    opacity: 0.45;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.10);
}}
textview, textview > text {{
    background: transparent;
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 450;
    padding: 0;
}}
box.caja-campo {{
    border-radius: 12px;
    min-height: {p(80)}px;
    background: rgba(255, 255, 255, 0.70);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.60),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 2px rgba(16, 18, 27, 0.06);
    padding: {p(8)}px {p(12)}px;
}}
box.caja-campo:focus-within {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
checkbutton, radiobutton {{
    min-height: {p(40)}px;
    font-size: {p(14)}px;
    color: #1d1d1f;
}}
checkbutton check, radiobutton radio {{
    min-width: {p(22)}px;
    min-height: {p(22)}px;
    border: 2px solid #7c818c;
    background: rgba(255, 255, 255, 0.80);
    box-shadow: none;
}}
checkbutton check:checked, radiobutton radio:checked {{
    background: #1d1d1f;
    border-color: #1d1d1f;
    color: #ffffff;
}}
checkbutton:focus-visible check, radiobutton:focus-visible radio {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
button.boton-vidrio {{
    background: rgba(255, 255, 255, 0.72);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.92) 0%,
                                      rgba(255,255,255,0.62) 100%);
    color: #1d1d1f;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-height: {p(44)}px;
    padding: 0 {p(14)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85),
                0 0 0 1px rgba(16, 18, 27, 0.12),
                0 1px 3px rgba(16, 18, 27, 0.06);
    outline: none;
    font-weight: 400;
    font-size: {p(15)}px;
    transition: opacity 180ms ease-out, background 180ms ease-out,
                box-shadow 180ms ease-out, transform 180ms ease-out;
}}
button.boton-ghost {{
    background: transparent;
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-height: {p(44)}px;
    padding: 0 {p(14)}px;
    box-shadow: none;
    outline: none;
    font-weight: 400;
    font-size: {p(15)}px;
    transition: opacity 220ms ease-out, background 220ms ease-out;
}}
button.boton-vidrio:hover, button.boton-vidrio:focus {{
    background: rgba(255, 255, 255, 0.92);
    background-image: linear-gradient(180deg, #ffffff 0%,
                                      rgba(255,255,255,0.78) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 2px 6px rgba(16, 18, 27, 0.08);
    transform: translateY(-1px);
}}
button.boton-ghost:hover, button.boton-ghost:focus {{
    background: rgba(16, 18, 27, 0.06);
    box-shadow: none;
}}
button.boton-vidrio:active {{
    background: rgba(236, 238, 242, 0.90);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.12);
    transform: translateY(0);
}}
button.boton-ghost:active {{
    background: rgba(16, 18, 27, 0.10);
    box-shadow: none;
    transform: none;
}}
button.boton-vidrio:focus-visible, button.boton-ghost:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
button.boton-vidrio:disabled, button.boton-ghost:disabled {{
    opacity: 0.45;
    box-shadow: none;
}}
button.boton-icono {{
    background: transparent;
    background-image: none;
    color: #6e6e73;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-width: {p(32)}px;
    min-height: {p(32)}px;
    padding: 0;
    box-shadow: none;
    outline: none;
    transition: opacity 200ms ease-out, background 200ms ease-out;
}}
button.boton-icono:hover, button.boton-icono:focus {{
    background: rgba(16, 18, 27, 0.06);
    color: #1d1d1f;
}}
button.boton-principal {{
    background: #1c1c1e;
    background-image: linear-gradient(180deg, #2c2c2e 0%, #1c1c1e 100%);
    color: #FFFFFF;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-height: {p(44)}px;
    padding: 0 {p(20)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18),
                0 4px 12px rgba(16, 18, 27, 0.22);
    outline: none;
    font-weight: 400;
    font-size: {p(15)}px;
    transition: opacity 180ms ease-out, background 180ms ease-out,
                box-shadow 180ms ease-out, transform 180ms ease-out;
}}
button.boton-principal.boton-grande {{
    min-height: {p(52)}px;
    padding: 0 {p(28)}px;
    font-size: {p(16)}px;
}}
button.boton-principal:hover, button.boton-principal:focus {{
    background: #2c2c2e;
    background-image: linear-gradient(180deg, #3a3a3c 0%, #2c2c2e 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22),
                0 6px 14px rgba(16, 18, 27, 0.26);
    transform: translateY(-1px);
}}
button.boton-principal:active {{
    background: #000000;
    background-image: linear-gradient(180deg, #1c1c1e 0%, #000000 100%);
    transform: translateY(0);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10),
                0 2px 6px rgba(16, 18, 27, 0.18);
}}
button.boton-principal:focus-visible {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18),
                0 0 0 2px #1d1d1f, 0 0 0 4px rgba(29, 29, 31, 0.25);
}}
button.boton-principal:disabled,
button.boton-principal:disabled:hover,
button.boton-principal:disabled label {{
    background: #1c1c1e;
    background-image: linear-gradient(180deg, #2c2c2e 0%, #1c1c1e 100%);
    color: #ffffff;
    opacity: 0.50;
    box-shadow: none;
    transform: none;
}}
button.boton-peligro {{
    color: #c43d4b;
}}
button.boton-peligro label {{
    color: #c43d4b;
}}
@keyframes pulso-rojo {{
    0% {{ opacity: 1.0; }}
    100% {{ opacity: 1.0; }}
    50% {{ opacity: 0.42; }}
}}
box.punto-rojo {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    background-color: #e5352b;
    border-radius: 999px;
}}
box.punto-rojo.pulso {{
    animation: pulso-rojo 1400ms ease-in-out infinite;
}}
@keyframes entra-item {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}
row.item-entra, box.item-entra {{
    animation: entra-item 220ms ease-out both;
}}
@keyframes bloque-entra {{
    from {{ opacity: 0; transform: translateY(14px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}
box.entra-bloque, flowbox.entra-bloque {{
    animation: bloque-entra 250ms ease-out both;
}}
.entra-d1 {{ animation-delay: 40ms; }}
.entra-d2 {{ animation-delay: 80ms; }}
.entra-d3 {{ animation-delay: 120ms; }}
.entra-d4 {{ animation-delay: 160ms; }}
.entra-d5 {{ animation-delay: 200ms; }}
.entra-d6 {{ animation-delay: 240ms; }}
@keyframes dialogo-entra {{
    from {{ opacity: 0; transform: scale(0.97); }}
    to {{ opacity: 1; transform: scale(1); }}
}}
box.overlay-dialogo {{
    animation: dialogo-entra 180ms ease-out both;
}}
box.buscar-vidrio {{
    animation: dialogo-entra 180ms ease-out both;
}}
box.uso-gasto-fila {{
    padding: {p(10)}px {p(14)}px;
    margin: 0 {p(8)}px {p(4)}px;
    border-radius: 12px;
    background: transparent;
    transition: background 120ms ease;
}}
box.uso-gasto-fila:hover {{
    background: rgba(42, 33, 69, 0.08);
}}
label.cuenta-regresiva-num {{
    color: #1d1d1f;
    font-size: {p(19)}px;
    font-weight: 500;
    letter-spacing: -0.4px;
}}
box.cuenta-regresiva {{
    padding: {p(8)}px {p(12)}px;
    margin-bottom: {p(4)}px;
    border-radius: {p(14)}px;
    background-color: rgba(42, 33, 69, 0.07);
    transition: background-color 400ms ease-out;
}}
box.cuenta-regresiva.urgente {{
    background-color: rgba(229, 53, 43, 0.10);
}}
progressbar.barra-evento trough {{
    min-height: {p(6)}px;
    border-radius: 999px;
    background-color: rgba(16, 18, 27, 0.10);
}}
progressbar.barra-evento progress {{
    min-height: {p(6)}px;
    border-radius: 999px;
    background-color: #1d1d1f;
    background-image: none;
    transition: all 600ms ease-out;
}}
label.delta-sube {{
    color: #1f4d36;
}}
label.delta-baja {{
    color: #b3402f;
}}
dialog.alert floating-sheet dimming {{
    background-color: rgba(20, 24, 56, 0.30);
}}
dialog.alert sheet {{
    background-color: rgba(252, 252, 254, 0.97);
    background-image: none;
    color: #1d1d1f;
    border-radius: {p(22)}px;
    border: none;
    box-shadow: 0 0 0 1px rgba(30, 38, 90, 0.07),
                0 4px 10px rgba(30, 38, 90, 0.10),
                0 28px 60px rgba(30, 38, 90, 0.22);
}}
dialog.alert sheet label {{
    color: #1d1d1f;
}}
dialog.alert sheet label.heading,
dialog.alert sheet .title-2 {{
    font-weight: 600;
    font-size: {p(18)}px;
    letter-spacing: -0.2px;
}}
dialog.alert sheet label.body {{
    color: #5f6168;
}}
dialog.alert sheet entry {{
    background-color: rgba(16, 18, 27, 0.05);
    background-image: none;
    color: #1d1d1f;
    border-radius: {p(12)}px;
    border: 1px solid rgba(16, 18, 27, 0.10);
    box-shadow: none;
    min-height: {p(42)}px;
    padding: 0 {p(12)}px;
    transition: border-color 160ms ease-out, background-color 160ms ease-out;
}}
dialog.alert sheet entry:focus-within {{
    background-color: #ffffff;
    border-color: rgba(74, 91, 208, 0.65);
}}
dialog.alert sheet entry text {{
    color: #1d1d1f;
}}
dialog.alert sheet button {{
    background-color: rgba(16, 18, 27, 0.06);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: {p(12)}px;
    min-height: {p(42)}px;
    box-shadow: none;
    font-weight: 400;
    transition: background-color 160ms ease-out, transform 120ms ease-out;
}}
dialog.alert sheet button:hover {{
    background-color: rgba(16, 18, 27, 0.11);
}}
dialog.alert sheet button:active {{
    transform: scale(0.97);
}}
dialog.alert sheet button.suggested {{
    background-color: #1d1d1f;
    color: #ffffff;
}}
dialog.alert sheet button.suggested label {{
    color: #ffffff;
}}
dialog.alert sheet button.suggested:hover {{
    background-color: #2c2c2e;
}}
dialog.alert sheet button.destructive {{
    background-color: rgba(196, 61, 75, 0.12);
    color: #c43d4b;
}}
dialog.alert sheet button.destructive label {{
    color: #c43d4b;
}}
box.pila-avisos {{
    background: transparent;
}}
box.estado-anillo {{
    padding: {p(12)}px 0;
}}
label.estado-anillo {{
    color: #5f6168;
    font-size: {p(14)}px;
}}
drawingarea.interruptor, widget.interruptor {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    outline: none;
    min-width: {p(52) + 8}px;
    min-height: {p(30) + 8}px;
    padding: 0;
}}
drawingarea.interruptor:focus, drawingarea.interruptor:focus-visible,
widget.interruptor:focus, widget.interruptor:focus-visible {{
    outline: none;
    box-shadow: none;
}}
box.fila-interruptor {{
    min-height: {p(44)}px;
    padding: {p(4)}px 0;
}}
box.lado-llamadas {{
    background-color: rgba(240, 242, 246, 0.58);
    border-right: 1px solid rgba(255, 255, 255, 0.50);
    box-shadow: inset -1px 0 0 rgba(16, 18, 27, 0.08);
    padding: {p(12)}px;
    min-width: {p(300)}px;
    border-top-right-radius: 0;
}}
list.lista-llamadas {{
    background: transparent;
}}
list.lista-llamadas row {{
    border-radius: {RADIO_TARJETA}px;
    margin: 2px 0;
    padding: 0;
    background: transparent;
}}
list.lista-llamadas row:hover {{
    background: rgba(255, 255, 255, 0.45);
}}
list.lista-llamadas row:focus,
list.lista-llamadas row:focus-visible {{
    outline: none;
    box-shadow: none;
}}
list.lista-llamadas row {{
    transition: background 160ms ease-out, box-shadow 160ms ease-out,
                transform 160ms ease-out;
}}
list.lista-llamadas row:selected,
list.lista-llamadas row:selected:hover,
list.lista-llamadas row:selected:focus {{
    outline: none;
    background: rgba(255, 255, 255, 0.92);
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.14), 0 8px 20px rgba(42, 33, 69, 0.12);
}}
box.ico-tipo-grab {{
    min-width: {p(32)}px;
    min-height: {p(32)}px;
    border-radius: 999px;
    background: rgba(16, 18, 27, 0.06);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.55);
}}
box.ico-tipo-grab image {{
    color: #6e6e73;
}}
box.ico-grabar-mic {{
    min-width: {p(40)}px;
    min-height: {p(40)}px;
    border-radius: 999px;
    background: rgba(16, 18, 27, 0.06);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.55);
}}
box.ico-grabar-mic image {{
    color: #1d1d1f;
}}
box.bloque-md {{
    background: rgba(255, 255, 255, 0.60);
    border-radius: 12px;
    padding: {p(14)}px {p(16)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.08), 0 8px 20px rgba(42, 33, 69, 0.07);
}}
box.bloque-md-cuerpo {{
    padding-top: {p(4)}px;
}}
box.notas-lexa-bloques {{
    padding-top: {p(8)}px;
}}
box.seccion-lexa {{
    padding-top: {p(18)}px;
}}
box.panel-sin-voz {{
    padding: {p(24)}px {p(16)}px;
    min-height: {p(160)}px;
}}
button.enlace-nota {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: {p(2)}px 0;
    min-height: 0;
    opacity: 0.78;
}}
button.enlace-nota:hover {{
    opacity: 1;
    background: transparent;
}}
label.enlace-nota-txt, .enlace-nota-txt {{
    color: #5f6168;
    font-size: {p(13)}px;
    font-weight: 450;
}}
button.enlace-nota image {{
    color: #6e6e73;
}}
label.grabar-tit, .grabar-tit {{
    color: #1d1d1f;
    font-size: {p(16)}px;
    font-weight: 400;
    letter-spacing: -0.2px;
}}
label.grabar-sub, .grabar-sub {{
    color: #6e6e73;
    font-size: {p(13)}px;
    font-weight: 450;
}}
list.lista-llamadas row.grupo-header {{
    background: transparent;
    margin-top: {p(6)}px;
    margin-bottom: 0;
    padding: 0;
}}
list.lista-llamadas row.grupo-header:first-child {{
    margin-top: 0;
}}
list.lista-llamadas row.grupo-header:hover,
list.lista-llamadas row.grupo-header:selected {{
    background: transparent;
    box-shadow: none;
}}
list.lista-llamadas row.grupo-header box.fila-llamada {{
    min-height: 0;
    padding: {p(6)}px {p(14)}px {p(2)}px;
}}
box.fila-llamada {{
    padding: {p(10)}px {p(14)}px;
    min-height: {p(56)}px;
}}
label.fila-titulo, .fila-titulo {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 500;
    letter-spacing: -0.15px;
}}
label.fila-preview, .fila-preview {{
    color: #5f6168;
    font-size: {p(12)}px;
    font-weight: 450;
}}
label.fila-meta, .fila-meta {{
    color: #6e6e73;
    font-size: {p(11)}px;
    font-weight: 450;
    font-feature-settings: "tnum";
}}
box.detalle-notas {{
    background-color: rgba(255, 255, 255, 0.55);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.70) 0%,
                                      rgba(255, 255, 255, 0.48) 100%);
}}
box.tarjeta-ayuda-voz {{
    background-color: rgba(255, 255, 255, 0.55);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.72) 0%,
                                      rgba(248, 249, 251, 0.50) 100%);
    border-radius: {RADIO_TARJETA}px;
    padding: {p(12)}px {p(14)}px;
    min-height: {p(48)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.08);
}}
label.tecla-f12, .tecla-f12 {{
    background: rgba(16, 18, 27, 0.08);
    color: #1d1d1f;
    font-size: {p(13)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
    letter-spacing: 0.02em;
    border-radius: 8px;
    padding: {p(6)}px {p(10)}px;
    min-width: {p(36)}px;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.14),
                0 2px 0 rgba(16, 18, 27, 0.10);
}}
box.tarjeta-grabar {{
    padding: {p(14)}px {p(16)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 10px 26px rgba(16, 18, 27, 0.09),
                0 2px 4px rgba(16, 18, 27, 0.05);
}}
box.tarjeta-inicio-heroe {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 12px 28px rgba(16, 18, 27, 0.09);
}}
box.tarjeta-inicio-agenda {{
    background-image: linear-gradient(165deg, rgba(255, 255, 255, 0.92) 0%,
                                      rgba(248, 249, 252, 0.55) 100%);
}}
box.tarjeta-inicio-tareas {{
    background-image: linear-gradient(195deg, rgba(255, 255, 255, 0.88) 0%,
                                      rgba(252, 252, 254, 0.50) 100%);
}}
box.tarjeta-inicio-gasto {{
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%,
                                      rgba(245, 246, 248, 0.58) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.80),
                0 0 0 1px rgba(16, 18, 27, 0.09),
                0 6px 18px rgba(16, 18, 27, 0.06);
}}
box.heroe-lexa {{
    background-color: rgba(255, 255, 255, 0.62);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%,
                                      rgba(255, 255, 255, 0.55) 100%);
    border-radius: {RADIO_TARJETA}px;
    padding: {p(18)}px {p(24)}px;
    box-shadow: 0 0 0 1px rgba(42, 33, 69, 0.06),
                0 2px 6px rgba(42, 33, 69, 0.07),
                0 12px 28px rgba(42, 33, 69, 0.08);
}}
box.tarjeta-hist {{
    background-color: rgba(255, 255, 255, 0.72);
    border-radius: {RADIO_TARJETA}px;
    padding: {p(14)}px {p(16)}px;
    margin-bottom: {p(10)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.08), 0 8px 22px rgba(42, 33, 69, 0.07);
    min-height: {p(72)}px;
}}
box.chip-meta {{
    background: rgba(16, 18, 27, 0.06);
    border-radius: 999px;
    padding: {p(4)}px {p(10)}px;
    min-height: {p(28)}px;
}}
box.nivel-audio {{
    min-height: {p(8)}px;
    background: rgba(16, 18, 27, 0.10);
    border-radius: 999px;
}}
box.nivel-audio-lleno {{
    min-height: {p(8)}px;
    background: #e5352b;
    border-radius: 999px;
}}
box.hoy-fila {{
    padding: {p(5)}px {p(10)}px;
    border-radius: 10px;
}}
box.hoy-fila.proximo {{
    background: rgba(42, 33, 69, 0.08);
}}
box.hoy-fila.pasado {{
    opacity: 0.5;
}}
label.hoy-hora {{
    color: #2A2145;
    font-weight: 400;
}}
label.hoy-badge {{
    color: #2A2145;
    background: rgba(42, 33, 69, 0.10);
    border-radius: 999px;
    padding: 1px 10px;
    font-weight: 400;
}}
button.boton-mini {{
    min-height: 0;
    padding: {p(6)}px {p(14)}px;
    font-size: {p(13)}px;
    border-radius: 10px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.16), 0 8px 18px rgba(42, 33, 69, 0.14);
}}
box.chip-sync {{
    background: rgba(255, 255, 255, 0.72);
    border-radius: 999px;
    padding: {p(5)}px {p(12)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.10), 0 6px 14px rgba(42, 33, 69, 0.08);
}}
box.punto-sync {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    border-radius: 999px;
    background: #1F4D36;
}}
box.grilla-semana {{
    background-color: rgba(255, 255, 255, 0.58);
}}
box.col-dia-cal {{
    border-left: 1px solid rgba(16, 18, 27, 0.08);
    padding: {p(6)}px {p(6)}px;
    min-width: {p(120)}px;
}}
box.evento-cal-celda {{
    background: rgba(255, 255, 255, 0.78);
    border-radius: 10px;
    padding: {p(8)}px {p(10)}px;
    margin-bottom: {p(6)}px;
    min-height: {p(36)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.08), 0 8px 22px rgba(42, 33, 69, 0.07);
}}
box.evento-cal-celda label.hora-evento {{
    color: #2A2145;
    font-weight: 400;
}}
box.evento-cal-celda.evento-pasado {{
    opacity: 0.55;
}}
box.evento-cal-celda box.acc-evento {{
    opacity: 0;
}}
box.evento-cal-celda box.acc-evento button {{
    min-height: 0;
    min-width: 0;
    padding: {p(2)}px {p(5)}px;
}}
box.evento-cal-celda:hover box.acc-evento,
box.evento-cal-celda:focus-within box.acc-evento {{
    opacity: 1;
}}
box.col-dia-cal.col-hoy {{
    background: linear-gradient(180deg, rgba(42, 33, 69, 0.07) 0%, rgba(42, 33, 69, 0) 70%);
    border-top: 2px solid #2A2145;
}}
box.doc-notas {{
    padding: {p(28)}px {p(36)}px {p(40)}px;
}}
entry.titulo-doc {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    color: #1d1d1f;
    font-weight: 400;
    font-size: {p(26)}px;
    letter-spacing: -0.45px;
    padding: 0;
    min-height: {p(40)}px;
}}
entry.titulo-doc:focus, entry.titulo-doc:focus-visible {{
    box-shadow: none;
    outline: none;
}}
box.meta-doc {{
    padding: {p(2)}px 0 {p(6)}px;
}}
box.barra-doc {{
    padding: {p(8)}px 0 {p(14)}px;
}}
box.seccion-doc {{
    padding: {p(14)}px 0 {p(8)}px;
}}
box.seccion-mis-notas {{
    padding: {p(2)}px 0 {p(4)}px;
}}
label.md-h2, .md-h2 {{
    color: #6e6e73;
    font-size: {p(12)}px;
    font-weight: 600;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    margin-top: 0;
}}
label.md-li, .md-li {{
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 450;
    padding-left: {p(4)}px;
}}
label.md-p, .md-p {{
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 450;
}}
box.vacio-amigable {{
    padding: {p(48)}px {p(24)}px;
}}
label.vacio-tit, .vacio-tit {{
    color: #1d1d1f;
    font-size: {p(16)}px;
    font-weight: 400;
    letter-spacing: -0.25px;
}}
box.caja-mis-notas {{
    min-height: {p(100)}px;
    background: rgba(248, 249, 251, 0.62);
}}
/* GTK4: MenuButton es el nodo menubutton con un button adentro. */
menubutton.menu-mas > button {{
    min-width: {p(36)}px;
    min-height: {p(36)}px;
    padding: 0;
    color: #3a3a3c;
    font-weight: 400;
    background: rgba(118, 118, 128, 0.12);
    border: none;
    box-shadow: none;
}}
menubutton.menu-mas > button:hover {{
    background: rgba(118, 118, 128, 0.22);
}}
label.menu-peligro, .menu-peligro {{
    color: #c43d4b;
}}
box.punto-orden {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    border-radius: 999px;
    background-color: #8e93a0;
}}
box.punto-orden.orden-local {{ background-color: #2A2145; }}
box.punto-orden.orden-ia {{ background-color: #6F64D6; }}
box.punto-orden.orden-aprendido {{ background-color: #A99CE8; }}
box.punto-orden.orden-fallo {{ background-color: #9a9ea9; }}
box.stat-lexa {{
    padding: {p(4)}px {p(20)}px;
    border-left: 1px solid rgba(42, 33, 69, 0.09);
}}
label.barra-chip {{
    font-size: {p(11)}px;
    font-weight: 600;
    padding: {p(1)}px {p(7)}px;
    min-height: 0;
    border-radius: {p(6)}px;
    background: rgba(255, 255, 255, 0.22);
}}
entry.barra-campo {{
    min-height: {p(32)}px;
    padding: 0 {p(12)}px;
    border-radius: {p(10)}px;
    background-color: rgba(42, 33, 69, 0.05);
    border: 1px solid rgba(42, 33, 69, 0.14);
    box-shadow: none;
}}
entry.barra-campo:focus-within {{ border-color: #6F64D6; }}
box.panel-lexa {{
    padding: {p(12)}px {p(16)}px;
    border-radius: {p(14)}px;
    background-color: #ffffff;
    border: 1px solid rgba(42, 33, 69, 0.16);
    box-shadow: 0 8px 24px rgba(42, 33, 69, 0.18);
}}
button.boton-principal.boton-acceso {{
    min-height: {p(32)}px;
    padding: 0 {p(14)}px;
    border-radius: {p(10)}px;
    font-size: {p(14)}px;
    background-color: #2A2145;
    background-image: none;
    box-shadow: none;
}}
box.centro-lexa {{
    padding: {p(4)}px {p(8)}px {p(4)}px 0;
}}
box.fila-hover-acc button.boton-icono,
box.fila-hover-acc menubutton.menu-mas {{
    opacity: 0;
    transition: opacity 200ms ease-out;
}}
box.fila-hover-acc:hover button.boton-icono,
box.fila-hover-acc:hover menubutton.menu-mas,
box.fila-hover-acc:focus-within button.boton-icono,
box.fila-hover-acc:focus-within menubutton.menu-mas {{
    opacity: 1;
}}
box.ajustes-lado {{
    min-width: {p(200)}px;
    padding: {p(20)}px {p(8)}px {p(16)}px {p(32)}px;
    background: transparent;
    box-shadow: none;
}}
list.lista-ajustes {{
    background: transparent;
}}
list.lista-ajustes row {{
    border-radius: {RADIO_BOTON}px;
    padding: 0;
    min-height: {p(38)}px;
    background: transparent;
}}
list.lista-ajustes row:hover {{
    background: rgba(118, 118, 128, 0.07);
}}
list.lista-ajustes row:selected, list.lista-ajustes row:selected:hover {{
    background: rgba(255, 255, 255, 0.82);
    box-shadow: none;
}}
list.lista-ajustes row:focus, list.lista-ajustes row:selected:focus {{
    outline: none;
    box-shadow: none;
}}
list.lista-ajustes row:focus-visible {{
    outline: 2px solid rgba(42, 33, 69, 0.45);
    outline-offset: -2px;
}}
list.lista-ajustes row:selected label.cuerpo {{
    font-weight: 400;
}}
box.fila-ajuste-cat {{
    padding: {p(8)}px {p(14)}px;
    min-height: {p(38)}px;
}}
list.lista-ajustes image {{
    color: #3a3d45;
    -gtk-icon-style: symbolic;
    opacity: 1;
}}
list.lista-ajustes row:selected image {{
    color: #1d1d1f;
}}
list.lista-ajustes label.cuerpo {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 400;
}}

box.check, button.check-boton {{
    min-width: {p(24)}px;
    min-height: {p(24)}px;
    padding: 0;
    border-radius: 999px;
    border: 1.5px solid rgba(42, 33, 69, 0.45);
    background: rgba(255, 255, 255, 0.80);
    background-image: none;
    box-shadow: none;
    outline: none;
}}
button.check-boton:hover, button.check-boton:focus {{
    background: rgba(42, 33, 69, 0.08);
    background-image: none;
    border-color: #2A2145;
}}
button.check-boton:active {{
    background: rgba(16, 18, 27, 0.16);
    background-image: none;
}}
button.check-boton:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
box.check.hecho, button.check-boton.hecho, button.check-boton.hecho:hover {{
    background: #2A2145;
    background-image: none;
    border: none;
}}
button.check-boton.hecho:active {{
    background: #000000;
    background-image: none;
}}
button.boton-grabar {{
    min-width: 0;
    padding: 0 {p(18)}px;
}}
label.check-ok, image.check-ok {{
    color: #ffffff;
    font-size: {p(11)}px;
    font-weight: 400;
}}
label.hecho, .hecho {{
    color: #5f6168;
}}
dropdown, combobox {{
    background: none;
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
    font-size: {p(14)}px;
    border-radius: 999px;
    outline: none;
}}
dropdown.combo-vidrio,
dropdown.combo-vidrio:hover,
dropdown.combo-vidrio:focus,
dropdown.combo-vidrio:focus-visible,
dropdown.combo-vidrio:backdrop,
dropdown.combo-vidrio:disabled {{
    background: none;
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
    outline: none;
}}
dropdown.combo-vidrio > button,
dropdown.combo-vidrio > button.combo,
dropdown.combo-vidrio > button.toggle,
dropdown.combo-vidrio > button:hover,
dropdown.combo-vidrio > button:active,
dropdown.combo-vidrio > button:checked,
dropdown.combo-vidrio > button:focus,
dropdown.combo-vidrio > button:focus-visible,
dropdown.combo-vidrio > button:disabled,
dropdown.combo-vidrio > button:backdrop {{
    background: rgba(255, 255, 255, 0.72);
    background-image: none;
    color: #1d1d1f;
    opacity: 1;
    border: none;
    border-radius: 999px;
    min-height: {p(40)}px;
    min-width: 0;
    margin: 0;
    padding: 0 {p(14)}px 0 {p(16)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 3px rgba(16, 18, 27, 0.08);
    outline: none;
    font-weight: 400;
    font-size: {p(14)}px;
}}
dropdown.combo-vidrio > button:hover,
dropdown.combo-vidrio > button:checked,
dropdown.combo-vidrio > button:focus,
dropdown.combo-vidrio > button:focus-visible {{
    background: rgba(255, 255, 255, 0.90);
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.20),
                0 2px 6px rgba(16, 18, 27, 0.10);
}}
dropdown.combo-vidrio > button:active {{
    background: rgba(236, 238, 242, 0.90);
}}
dropdown.combo-vidrio > button:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
dropdown.combo-vidrio > button:disabled {{
    opacity: 0.45;
}}
dropdown.combo-vidrio > button > box {{
    background: none;
    box-shadow: none;
    border: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
}}
dropdown.combo-vidrio > button label,
dropdown.combo-vidrio > button image,
dropdown.combo-vidrio > button arrow {{
    color: #1d1d1f;
    opacity: 1;
    margin: 0;
}}
dropdown.combo-vidrio > button arrow,
dropdown.combo-vidrio > button image {{
    margin-left: {p(4)}px;
}}
menubutton.combo-vidrio {{
    background: none;
    background-color: transparent;
    border: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
    outline: none;
}}
menubutton.combo-vidrio > button {{
    background: rgba(255, 255, 255, 0.72);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 999px;
    min-height: {p(40)}px;
    min-width: 0;
    margin: 0;
    padding: 0 {p(14)}px 0 {p(16)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 3px rgba(16, 18, 27, 0.08);
    outline: none;
    font-weight: 400;
    font-size: {p(14)}px;
}}
menubutton.combo-vidrio > button:hover,
menubutton.combo-vidrio > button:checked {{
    background: rgba(255, 255, 255, 0.90);
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.20),
                0 2px 6px rgba(16, 18, 27, 0.10);
}}
menubutton.combo-vidrio > button label,
menubutton.combo-vidrio > button image {{
    color: #1d1d1f;
}}
button.item-menu,
menubutton.item-menu > button {{
    background: transparent;
    background-image: none;
    border: none;
    border-radius: 8px;
    box-shadow: none;
    padding: {p(8)}px {p(10)}px;
    min-height: {p(36)}px;
    min-width: {p(200)}px;
    margin: 0;
    font-weight: 400;
    font-size: {p(13)}px;
    color: #1d1d1f;
}}
button.item-menu:hover,
menubutton.item-menu > button:hover {{
    background: rgba(16, 18, 27, 0.08);
}}
button.item-menu-peligro:hover {{
    background: rgba(196, 61, 75, 0.10);
}}
button.item-menu label,
menubutton.item-menu > button label {{
    color: #1d1d1f;
}}
button.item-menu image,
menubutton.item-menu > button image {{
    color: #5f6168;
}}
button.item-menu-peligro label,
button.item-menu-peligro image {{
    color: #c43d4b;
}}
popover.menu-plano > contents {{
    padding: 6px;
    min-width: {p(220)}px;
}}
popover, popover.background, popover.menu, dropdown popover {{
    background-color: rgba(255, 255, 255, 0.88);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 14px;
    padding: 0;
    margin: 0;
    outline: none;
    min-width: 0;
    min-height: 0;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 10px 28px rgba(16, 18, 27, 0.14);
}}
popover > arrow, popover.background > arrow, popover.menu > arrow,
dropdown popover > arrow {{
    background: none;
    background-color: transparent;
    border: none;
    box-shadow: none;
    min-width: 0;
    min-height: 0;
    margin: 0;
    padding: 0;
}}
popover > contents, popover.background > contents, popover.menu > contents,
dropdown popover > contents {{
    background-color: transparent;
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 14px;
    padding: 6px;
    margin: 0;
    min-width: 0;
    min-height: 0;
    box-shadow: none;
}}
popover scrolledwindow, dropdown popover scrolledwindow,
popover overshoot, popover undershoot {{
    background: none;
    background-color: transparent;
    box-shadow: none;
    border: none;
    padding: 0;
    margin: 0;
    min-width: 0;
    min-height: 0;
}}
popover listview, popover.menu listview, dropdown popover listview {{
    background: transparent;
    padding: 0;
    margin: 0;
    min-width: 0;
}}
popover listview row, popover.menu listview row, dropdown popover listview row {{
    color: #1d1d1f;
    border-radius: 10px;
    padding: 0 {p(12)}px;
    min-height: 40px;
    background: transparent;
}}
popover listview row:selected,
popover.menu listview row:selected,
dropdown popover listview row:selected,
popover listview row:hover,
popover.menu listview row:hover,
dropdown popover listview row:hover {{
    background: rgba(16, 18, 27, 0.08);
    color: #1d1d1f;
}}
popover listview row image, dropdown popover listview row image {{
    color: #1d1d1f;
    min-width: 16px;
}}
box.intervencion.busca-fila {{
    box-shadow: 0 0 0 2px #ffc14a;
}}
label.cerebro-ok, .cerebro-ok {{
    color: #2d6a4f;
    font-size: {p(13)}px;
    font-weight: 400;
}}
box.intervencion {{
    padding: {p(8)}px {p(10)}px {p(8)}px {p(8)}px;
    border-radius: 12px;
    margin-top: {p(6)}px;
}}
box.barra-habla {{
    min-width: 3px;
    min-height: {p(28)}px;
    border-radius: 99px;
}}
label.quien-habla, .quien-habla {{
    font-size: {p(12)}px;
    font-weight: 400;
}}
box.aviso-deshacer {{
    background-color: rgba(255, 255, 255, 0.78);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%,
                                      rgba(255, 255, 255, 0.65) 100%);
    border: none;
    border-radius: 999px;
    padding: {p(8)}px {p(8)}px {p(8)}px {p(18)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 8px 22px rgba(16, 18, 27, 0.12);
}}
label.aviso-deshacer-txt, .aviso-deshacer-txt {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 400;
}}
box.buscar-fondo {{
    background: rgba(16, 18, 27, 0.28);
}}
box.buscar-vidrio {{
    background-color: rgba(255, 255, 255, 0.78);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%,
                                      rgba(255, 255, 255, 0.62) 100%);
    border-radius: 20px;
    padding: {p(14)}px {p(16)}px {p(10)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 18px 40px rgba(16, 18, 27, 0.18);
}}
box.overlay-dialogo {{
    padding: {p(18)}px {p(18)}px {p(16)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 18px 40px rgba(16, 18, 27, 0.16);
}}
list.lista-buscar {{
    background: transparent;
    margin-top: {p(8)}px;
}}
list.lista-buscar row {{
    border-radius: 10px;
    padding: 0;
    min-height: 0;
    background: transparent;
}}
list.lista-buscar row:hover,
list.lista-buscar row:selected {{
    background: rgba(118, 118, 128, 0.12);
}}
box.fila-buscar {{
    padding: {p(8)}px {p(10)}px;
}}
label.kbd, .kbd {{
    font-size: {p(12)}px;
    font-weight: 400;
    color: #1d1d1f;
    background: rgba(16, 18, 27, 0.06);
    border-radius: 6px;
    padding: {p(4)}px {p(8)}px;
}}
box.estado-lexa {{
    padding: {p(2)}px 0;
}}
box.punto-estado {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    background-color: #8d919b;
    border-radius: 999px;
}}
box.punto-estado.activo {{
    background-color: #2f9e44;
}}
box.punto-estado.ok, box.punto-estado.verde {{
    background-color: #2f9e44;
}}
box.punto-estado.aviso, box.punto-estado.amarillo {{
    background-color: #e6a700;
}}
box.punto-estado.inactivo, box.punto-estado.rojo, box.punto-estado.mal {{
    background-color: #e5352b;
}}
box.punto-estado.escuchando {{
    background-color: #6F64D6;
}}
box.switcher-vidrio {{
    margin-bottom: {p(4)}px;
}}
label.privacidad, .privacidad {{
    color: #5c5f66;
    font-size: {p(12)}px;
}}
box.fila-estado-sistema {{
    padding: {p(6)}px 0;
}}
box.barra-gasto {{
    min-height: {p(8)}px;
    background: rgba(16, 18, 27, 0.10);
    border-radius: 999px;
}}
box.barra-gasto-lleno {{
    min-height: {p(8)}px;
    background: #1d1d1f;
    border-radius: 999px;
}}
box.barra-gasto.alerta box.barra-gasto-lleno {{
    background: #e5352b;
}}
box.barra-gasto.aviso box.barra-gasto-lleno {{
    background: #8d919b;
}}
label.alerta, .alerta {{
    color: #8b2942;
    font-size: {p(13)}px;
    font-weight: 400;
}}
box.fila-estado {{
    padding: {p(2)}px 0;
}}
button.chip {{
    background: rgba(16, 18, 27, 0.06);
    background-image: none;
    color: #4a4d55;
    border: none;
    border-radius: 999px;
    min-height: {p(40)}px;
    min-width: {p(88)}px;
    padding: 0 {p(16)}px;
    font-size: {p(14)}px;
    font-weight: 400;
    box-shadow: none;
}}
button.chip:hover {{
    background: rgba(16, 18, 27, 0.10);
}}
button.chip.activo {{
    background: #1d1d1f;
    color: #ffffff;
}}
box.fila-chips {{
    padding: {p(4)}px 0 {p(2)}px;
}}
expander.mas-opciones {{
    min-height: {p(40)}px;
    margin-top: {p(6)}px;
    color: #1d1d1f;
}}
expander.mas-opciones title,
expander.mas-opciones > title,
expander.mas-opciones title label {{
    color: #1d1d1f;
    font-size: {p(13)}px;
    font-weight: 400;
    opacity: 1;
}}
expander.mas-opciones arrow {{
    color: #6e6e73;
    min-width: {p(16)}px;
    min-height: {p(16)}px;
    opacity: 1;
    -gtk-icon-size: {p(14)}px;
}}
box.cuerpo-avanzado {{
    padding: {p(8)}px 0 {p(4)}px;
}}
button.boton-hora {{
    min-height: {p(32)}px;
    min-width: {p(64)}px;
    padding: 0 {p(10)}px;
    font-feature-settings: "tnum";
    font-weight: 400;
    font-size: {p(13)}px;
}}
box.ctrl-unidad {{
    min-height: {p(32)}px;
}}
entry.campo-compacto {{
    min-height: {p(32)}px;
    min-width: {p(44)}px;
    padding: 0 {p(8)}px;
    font-feature-settings: "tnum";
    font-weight: 400;
}}
label.unidad-ctrl, .unidad-ctrl {{
    color: #6e6e73;
    font-size: {p(13)}px;
    font-weight: 400;
}}
label.aviso-hora, .aviso-hora {{
    color: #5f6168;
    font-size: {p(12)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
}}
image.aviso-campana {{
    color: #5f6168;
}}
dropdown.combo-aviso {{
    min-width: {p(152)}px;
}}
box.fila-tarea {{
    border-radius: 12px;
    padding: {p(8)}px {p(10)}px;
    transition: background 120ms ease;
}}
box.fila-tarea:hover {{
    background: rgba(42, 33, 69, 0.045);
}}
box.fila-tarea.sel {{
    background: rgba(16, 18, 27, 0.06);
}}
box.fila-tarea.vencida {{
    background: rgba(255, 59, 48, 0.08);
}}
box.fila-tarea.vencida.sel {{
    background: rgba(255, 59, 48, 0.14);
}}
box.fila-tarea.tarea-card.vencida {{
    background: rgba(255, 255, 255, 0.80);
}}
box.fila-tarea.tarea-card.vencida:hover {{
    background: rgba(255, 255, 255, 0.95);
}}
label.vencida, .vencida {{
    color: #c43d4b;
    font-size: {p(12)}px;
    font-weight: 400;
}}
label.grupo-dia, .grupo-dia {{
    color: #6e6e73;
    font-size: {p(11)}px;
    font-weight: 400;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: {p(2)}px 0 0;
}}
box.punto-proyecto {{
    min-width: 10px;
    min-height: 10px;
    border-radius: 999px;
    background: #5B8DEF;
}}
label.prio-p1, .prio-p1 {{ color: #c43d4b; font-size: {p(12)}px; font-weight: 400; }}
label.prio-p2, .prio-p2 {{ color: #5f6168; font-size: {p(12)}px; font-weight: 400; }}
label.prio-p3, .prio-p3 {{ color: #6e6e73; font-size: {p(12)}px; font-weight: 400; }}
box.panel-detalle {{
    padding-top: {p(8)}px;
}}
box.tarjeta-hoy {{
    padding: {p(22)}px {p(24)}px;
}}
box.bloque-hoy {{
    padding: {p(4)}px 0;
}}
box.fila-hoy-acc {{
    min-height: {p(40)}px;
}}
button.boton-hoy {{
    min-height: {p(40)}px;
}}
label.paso-ok, .paso-ok {{
    color: #2d6a4f;
    font-size: {p(12)}px;
    font-weight: 400;
}}
label.paso-pendiente, .paso-pendiente {{
    color: #5f6168;
    font-size: {p(12)}px;
    font-weight: 400;
}}
box.paso {{
    padding: {p(4)}px 0;
}}
label.en-min, .en-min {{
    color: #1d1d1f;
    font-size: {p(12)}px;
    font-weight: 400;
}}
box.tarjeta-hoy label.etiqueta {{
    margin-top: {p(4)}px;
}}
box.top-pedido {{
    padding: {p(4)}px 0;
}}
window.flow-lexa.reducir-movimiento box.tarjeta,
window.flow-lexa.reducir-movimiento box.tarjeta-kpi,
window.flow-lexa.reducir-movimiento button.boton-vidrio,
window.flow-lexa.reducir-movimiento button.boton-principal,
window.flow-lexa.reducir-movimiento list.lista-llamadas row {{
    transition: none;
}}
window.flow-lexa.reducir-movimiento box.tarjeta:hover,
window.flow-lexa.reducir-movimiento box.tarjeta-kpi:hover {{
    transform: none;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.75),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 8px 22px rgba(16, 18, 27, 0.07);
}}
window.flow-lexa.reducir-movimiento button.boton-vidrio:hover,
window.flow-lexa.reducir-movimiento button.boton-principal:hover,
window.flow-lexa.reducir-movimiento button.boton-vidrio:active,
window.flow-lexa.reducir-movimiento button.boton-principal:active {{
    transform: none;
}}
window.flow-lexa.reducir-movimiento box.punto-rojo.pulso,
window.flow-lexa.reducir-movimiento box.punto-estado.escuchando,
window.flow-lexa.reducir-movimiento row.item-entra,
window.flow-lexa.reducir-movimiento box.item-entra,
window.flow-lexa.reducir-movimiento box.entra-bloque,
window.flow-lexa.reducir-movimiento flowbox.entra-bloque,
window.flow-lexa.reducir-movimiento box.overlay-dialogo,
window.flow-lexa.reducir-movimiento box.buscar-vidrio {{
    animation: none;
    opacity: 1;
    transform: none;
}}
box.fila-ajustes {{
    min-height: {p(47)}px;
    padding: {p(4)}px {p(2)}px;
}}
box.fila-ajustes image.fila-ajustes-icono {{
    color: #6e6e73;
    min-width: {p(22)}px;
}}
label.fila-ajustes-tit, .fila-ajustes-tit {{
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 500;
}}
label.fila-ajustes-sub, .fila-ajustes-sub {{
    color: #6e6e73;
    font-size: {p(12)}px;
    font-weight: 450;
    opacity: 1;
}}
button.keycap, label.keycap {{
    background: rgba(255, 255, 255, 0.88);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.95) 0%,
                                      rgba(236,238,242,0.85) 100%);
    color: #1d1d1f;
    font-size: {p(13)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
    border: none;
    border-radius: 8px;
    min-height: {p(32)}px;
    min-width: {p(36)}px;
    padding: {p(4)}px {p(10)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 2px 0 rgba(16, 18, 27, 0.10),
                0 1px 2px rgba(16, 18, 27, 0.06);
}}
button.keycap:hover, button.keycap:focus {{
    background: #ffffff;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95),
                0 0 0 1px rgba(16, 18, 27, 0.20),
                0 2px 0 rgba(16, 18, 27, 0.12);
}}
button.keycap:active {{
    background: rgba(236, 238, 242, 0.95);
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.14);
}}
box.fila-atajo {{
    min-height: {p(47)}px;
    padding: {p(4)}px 0;
}}
spinbutton.hora-compacta {{
    min-width: {p(56)}px;
}}

{_css_movimiento()}
{_css_oscuro(p, radio)}

/* Un solo fondo: la barra usa el mismo de la ventana; arriba, tarjetas sólidas. */
window.flow-lexa box.lado {{
    background-color: transparent;
    border-right: 1px solid rgba(16, 18, 27, 0.10);
    box-shadow: none;
}}
window.flow-lexa box.lado label.meta {{
    color: #3a3d45;
}}
window.flow-lexa box.indicador-nav {{
    background-color: rgba(255, 255, 255, 0.92);
    box-shadow: 0 1px 2px rgba(16, 18, 27, 0.10);
}}
window.flow-lexa box.tarjeta, window.flow-lexa box.tarjeta-kpi,
window.flow-lexa box.heroe-lexa, window.flow-lexa box.tarjeta-hist,
window.flow-lexa box.tarjeta-ayuda-voz, window.flow-lexa box.tarea-card {{
    background-color: rgba(255, 255, 255, 0.92);
    background-image: none;
    box-shadow: 0 1px 2px rgba(16, 18, 27, 0.10);
}}
window.flow-lexa box.tarjeta.clickable:hover {{
    background-color: rgba(255, 255, 255, 0.97);
    box-shadow: 0 1px 3px rgba(16, 18, 27, 0.14);
}}
window.flow-lexa.tema-oscuro box.lado {{
    border-right: 1px solid rgba(255, 255, 255, 0.10);
}}
window.flow-lexa.tema-oscuro box.lado label.meta {{
    color: #c7c7cc;
}}
window.flow-lexa.tema-oscuro box.indicador-nav,
window.flow-lexa.tema-oscuro box.tarjeta, window.flow-lexa.tema-oscuro box.tarjeta-kpi,
window.flow-lexa.tema-oscuro box.heroe-lexa, window.flow-lexa.tema-oscuro box.tarjeta-hist,
window.flow-lexa.tema-oscuro box.tarjeta-ayuda-voz, window.flow-lexa.tema-oscuro box.tarea-card {{
    background-color: rgba(18, 19, 22, 0.92);
    background-image: none;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.06);
}}
window.flow-lexa.tema-oscuro box.tarjeta.clickable:hover {{
    background-color: rgba(26, 27, 31, 0.96);
}}

/* Se ve dónde está el teclado. */
window.flow-lexa box.cuerpo-ventana stack button:focus-visible,
window.flow-lexa box.cuerpo-ventana stack dropdown:focus-visible,
window.flow-lexa box.cuerpo-ventana stack widget.interruptor:focus-visible,
window.flow-lexa box.cuerpo-ventana stack drawingarea.interruptor:focus-visible,
window.flow-lexa box.cuerpo-ventana stack row:focus-visible,
window.flow-lexa box.cuerpo-ventana stack flowboxchild:focus-visible {{
    outline: 2px solid #2A2145;
    outline-offset: 1px;
}}
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack button:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack dropdown:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack widget.interruptor:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack drawingarea.interruptor:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack row:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack flowboxchild:focus-visible {{
    outline-color: #CDBEFA;
}}
{_css_hablantes()}
"""


def _css_pildora(p=px):
    return f"""
window.flow-pildora, window.flow-pildora * {{
    font-family: {FUENTE};
    letter-spacing: -0.15px;
    font-weight: 450;
}}
window.flow-pildora {{
    background-color: transparent;
    background-image: none;
    box-shadow: none;
}}
box.pildora {{
    background-color: rgba(244, 245, 248, 0.72);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.70) 0%,
                                      rgba(255,255,255,0.25) 100%);
    border: 1px solid rgba(255, 255, 255, 0.90);
    border-radius: 999px;
    padding: {p(12)}px {p(14)}px {p(12)}px {p(22)}px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.90),
                0 0 0 1px rgba(16,18,27,0.08),
                0 16px 40px rgba(0,0,0,0.34);
    transition: opacity 220ms ease;
}}
@keyframes pulso-rojo {{
    0% {{ opacity: 1.0; }}
    100% {{ opacity: 1.0; }}
    50% {{ opacity: 0.42; }}
}}
box.punto-rojo {{
    min-width: {p(10)}px; min-height: {p(10)}px;
    background-color: #e5352b;
    border-radius: 999px;
    animation: pulso-rojo 1400ms ease-in-out infinite;
}}
window.flow-pildora.reducir-movimiento box.punto-rojo {{
    animation: none;
    opacity: 1;
}}
window.flow-pildora.reducir-movimiento box.pildora {{
    transition: none;
}}
label.titulo-pildora {{ color: #1d1d1f; font-size: {p(14)}px; font-weight: 400; }}
label.aviso-pildora {{ color: #4a4d55; font-size: {p(12)}px; }}
button.boton-detener {{
    background: #1d1d1f;
    background-image: none;
    color: #FFFFFF;
    border: none;
    border-radius: 999px;
    min-height: {max(36, p(40))}px;
    min-width: 36px;
    padding: 0 {p(18)}px;
    box-shadow: none;
    outline: none;
    font-weight: 400;
    font-size: {p(13.5)}px;
}}
button.boton-detener:hover, button.boton-detener:focus {{
    background: #2c2c2e;
}}
button.boton-detener:active {{
    background: #000000;
}}
button.boton-detener:focus-visible {{
    box-shadow: 0 0 0 2px #ffffff, 0 0 0 4px #1d1d1f;
}}
button.boton-esconder {{
    background: rgba(255, 255, 255, 0.78);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 999px;
    min-width: {max(36, p(32))}px;
    min-height: {max(36, p(32))}px;
    padding: 0 {p(10)}px;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.14);
    outline: none;
    font-weight: 400;
    font-size: {p(16)}px;
}}
button.boton-esconder:hover, button.boton-esconder:focus {{
    background: #ffffff;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.22);
}}
button.boton-esconder:active {{
    background: rgba(236, 238, 242, 0.96);
}}
button.boton-esconder:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
box.pildora.mini {{
    padding: {p(8)}px {p(10)}px {p(8)}px {p(14)}px;
}}
label.tiempo-mini {{ color: #1d1d1f; font-size: {p(13)}px; font-weight: 400; }}
button.boton-detener.mini, button.boton-detener.mini:hover {{
    min-height: {max(36, p(28))}px;
    padding: 0 {p(12)}px;
    font-size: {p(12)}px;
}}
window.flow-pildora.tema-oscuro box.pildora {{
    background-color: rgba(36, 36, 40, 0.78);
    background-image: linear-gradient(180deg, rgba(58,58,62,0.75) 0%,
                                      rgba(28,28,30,0.55) 100%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.12),
                0 0 0 1px rgba(0,0,0,0.35),
                0 16px 40px rgba(0,0,0,0.45);
}}
window.flow-pildora.tema-oscuro label.titulo-pildora,
window.flow-pildora.tema-oscuro label.tiempo-mini {{
    color: #f5f5f7;
}}
window.flow-pildora.tema-oscuro label.aviso-pildora {{
    color: #a1a1a6;
}}
window.flow-pildora.tema-oscuro button.boton-detener {{
    background: #f5f5f7;
    color: #1d1d1f;
}}
window.flow-pildora.tema-oscuro button.boton-detener:hover,
window.flow-pildora.tema-oscuro button.boton-detener:focus {{
    background: #ffffff;
}}
window.flow-pildora.tema-oscuro button.boton-detener:active {{
    background: #d1d1d6;
}}
window.flow-pildora.tema-oscuro button.boton-detener:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f, 0 0 0 4px #f5f5f7;
}}
window.flow-pildora.tema-oscuro button.boton-esconder {{
    background: rgba(58, 58, 62, 0.85);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14);
}}
window.flow-pildora.tema-oscuro button.boton-esconder:hover,
window.flow-pildora.tema-oscuro button.boton-esconder:focus {{
    background: rgba(72, 72, 76, 0.95);
}}
window.flow-pildora.tema-oscuro button.boton-esconder:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
"""


CSS = _css_ventana()
CSS_PILDORA = _css_pildora()


def oscuro_activo(Adw):
    """True si StyleManager está en modo oscuro (forzado o sistema)."""
    try:
        return bool(Adw.StyleManager.get_default().get_dark())
    except Exception:
        return False


def aplicar_esquema(Adw, clave):
    """Aplica ColorScheme según tema: claro | oscuro | sistema. Devuelve si está oscuro."""
    clave = clave if clave in ("claro", "oscuro", "sistema") else "sistema"
    try:
        sm = Adw.StyleManager.get_default()
        if clave == "oscuro":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        elif clave == "claro":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
        else:
            sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
        return bool(sm.get_dark())
    except Exception:
        return clave == "oscuro"


def sync_clase_oscuro(widget, oscuro):
    """Agrega/quita tema-oscuro en la ventana (CSS propio)."""
    if widget is None:
        return
    try:
        from flow_lexa import dibujo
        dibujo.set_oscuro(oscuro)
    except Exception:
        pass
    try:
        if oscuro:
            widget.add_css_class("tema-oscuro")
        else:
            widget.remove_css_class("tema-oscuro")
    except Exception:
        pass


def aplicar(Gtk, Gdk):
    global _PROVIDER
    display = Gdk.Display.get_default()
    if display is None:
        raise RuntimeError("sin display")
    provider = Gtk.CssProvider()
    try:
        provider.load_from_string(CSS)
    except AttributeError:
        provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    _PROVIDER = provider
