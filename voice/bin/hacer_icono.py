#!/usr/bin/env python3
"""Genera el ícono oficial: Nudo lavanda sobre cuadrado negro. Uso: hacer_icono.py SALIDA.png TAMAÑO"""
import math, sys, cairo
sal, z = sys.argv[1], int(sys.argv[2])
A, B = (205/255, 190/255, 250/255), (111/255, 100/255, 214/255)
sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, z, z); c = cairo.Context(sf); c.scale(z/100, z/100)
r = 22.5
c.new_sub_path(); c.arc(100-r, r, r, -math.pi/2, 0); c.arc(100-r, 100-r, r, 0, math.pi/2); c.arc(r, 100-r, r, math.pi/2, math.pi); c.arc(r, r, r, math.pi, 1.5*math.pi); c.close_path()
c.set_source_rgb(0, 0, 0); c.fill()
c.set_operator(cairo.OPERATOR_ADD); c.set_line_width(max(.43, 55/z))
S = 27
for s in range(S):
    u, of = s/S, s/S*2*math.pi
    c.set_source_rgba(*(A[i]+(B[i]-A[i])*u for i in range(3)), .5)
    for i in range(151):
        t = i/150*2*math.pi; q = .86+.38*math.cos(3*t)+.23*math.cos(of+t*3)
        x, y = 50+q*math.cos(2*t)*23.5, 50+q*math.sin(2*t)*23.5
        c.line_to(x, y) if i else c.move_to(x, y)
    c.stroke()
sf.write_to_png(sal)
