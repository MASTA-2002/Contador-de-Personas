# -*- coding: utf-8 -*-
"""Genera el informe de proyecto (estilo MDPI) del Contador de Personas
(versión avanzada: YOLOv8+ByteTrack, ReID, MySQL/SQLite, atributos)."""
import os, sqlite3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

BASE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(BASE, "informe_figuras")
os.makedirs(FIG, exist_ok=True)

# ---------------- Datos reales (respaldos SQLite del esquema 'practica') ----------------
def _q(db, sql):
    try:
        c = sqlite3.connect(db); cur = c.cursor(); cur.execute(sql)
        r = cur.fetchall(); c.close(); return r
    except Exception:
        return []

DB1 = os.path.join(BASE, "personas.db")
DB2 = os.path.join(BASE, "personas_backup.db")

sesiones = []
for db in (DB1, DB2):
    sesiones += _q(db, "SELECT Fecha,Hora FROM registro_conteo")
sesiones = [s for s in sesiones if s[0]]
n_sesiones = len(sesiones)
fechas = sorted({s[0] for s in sesiones})
f_min = fechas[0] if fechas else "-"
f_max = fechas[-1] if fechas else "-"
# sesiones por día
por_dia = {}
for f, _ in sesiones:
    por_dia[f] = por_dia.get(f, 0) + 1

personas = _q(DB1, "SELECT ID_Persona,Genero_Aproximado,Edad_Aproximada,Color_Aproximado,Corte_Cabello,Altura_Aproximada FROM personas")
n_personas = len(personas)
entidad_row = _q(DB1, "SELECT ID_Entidad,Nombre FROM entidad")
entidad_nombre = entidad_row[0][1] if entidad_row else "Camara Contador"

AZUL = "#2E75B6"; VERDE = "#1F7A54"; ROJO = "#C0392B"; GRIS = "#5A5A5A"
NARANJA = "#D68910"; MORADO = "#6C3483"
print("Sesiones:", n_sesiones, "Personas:", n_personas, "Rango:", f_min, f_max, "PorDia:", por_dia)

# ================= FIGURA 1: Arquitectura modular / pipeline =================
def fig_arquitectura():
    fig, ax = plt.subplots(figsize=(9.4, 3.6)); ax.set_xlim(0, 12); ax.set_ylim(0, 5); ax.axis("off")
    etapas = [
        (0.1, "Cámara\nUSB / WiFi\n(camara.py)", AZUL),
        (2.05, "Detección +\nseguimiento\nYOLOv8 + ByteTrack", VERDE),
        (4.15, "Re-identificación\nrostro + cuerpo\n(reid.py)", MORADO),
        (6.25, "Análisis de atributos\ngénero · edad · altura\ncolor · cabello", NARANJA),
        (8.5, "Conteo por línea\nhistéresis + cooldown\n(conteo.py)", AZUL),
    ]
    w, h, y = 1.85, 1.5, 2.4
    for x, t, col in etapas:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.10",
                     linewidth=1.5, edgecolor=col, facecolor="white"))
        ax.text(x + w/2, y + h/2, t, ha="center", va="center", fontsize=7.8, color="#222")
    for i in range(len(etapas) - 1):
        x0 = etapas[i][0] + w; x1 = etapas[i+1][0]
        ax.add_patch(FancyArrowPatch((x0, y + h/2), (x1, y + h/2), arrowstyle="-|>",
                     mutation_scale=13, color=GRIS, linewidth=1.3))
    # Base de datos
    xdb = 10.5
    ax.add_patch(FancyBboxPatch((xdb, y), 1.4, h, boxstyle="round,pad=0.03,rounding_size=0.10",
                 linewidth=1.6, edgecolor=ROJO, facecolor="#FDEDEC"))
    ax.text(xdb + 0.7, y + h/2, "Base de datos\nMySQL\n(↘ SQLite)", ha="center", va="center",
            fontsize=7.8, color="#222")
    ax.add_patch(FancyArrowPatch((etapas[-1][0] + w, y + h/2), (xdb, y + h/2), arrowstyle="-|>",
                 mutation_scale=13, color=GRIS, linewidth=1.3))
    # Capa de configuración
    ax.add_patch(FancyBboxPatch((2.05, 0.5), 6.45, 0.8, boxstyle="round,pad=0.03,rounding_size=0.10",
                 linewidth=1.2, edgecolor="#888", facecolor="#F4F6F7", linestyle="--"))
    ax.text(5.27, 0.9, "config.json  —  cámara · detección · conteo · ReID · análisis · base de datos",
            ha="center", va="center", fontsize=7.6, color="#555", style="italic")
    plt.tight_layout(); p = os.path.join(FIG, "fig1_arquitectura.png")
    fig.savefig(p, dpi=200, bbox_inches="tight"); plt.close(fig); return p

# ================= FIGURA 2: Modelo Entidad-Relación (BD 'practica') =================
def fig_er():
    fig, ax = plt.subplots(figsize=(9.2, 4.4)); ax.set_xlim(0, 12); ax.set_ylim(0, 9); ax.axis("off")
    def tabla(x, y, titulo, campos, col):
        wt, hf = 3.5, 0.52; ht = hf * (len(campos) + 1)
        ax.add_patch(Rectangle((x, y - ht), wt, ht, fill=False, edgecolor=col, linewidth=1.6))
        ax.add_patch(Rectangle((x, y - hf), wt, hf, facecolor=col, edgecolor=col))
        ax.text(x + wt/2, y - hf/2, titulo, ha="center", va="center", color="white",
                fontsize=9.5, fontweight="bold")
        for i, (campo, marca) in enumerate(campos):
            yy = y - hf*(i + 2) + hf/2
            peso = "bold" if marca in ("PK", "FK", "PK,FK") else "normal"
            est = "italic" if marca == "GEN" else "normal"
            txt = campo + (f"  [{marca}]" if marca else "")
            ax.text(x + 0.12, yy, txt, ha="left", va="center", fontsize=7.8,
                    fontweight=peso, style=est, color="#222")
        return (x, y, wt, ht)
    e = tabla(0.4, 8.6, "entidad", [("ID_Entidad", "PK"), ("Nombre", ""), ("Descripcion", ""),
              ("Contacto", ""), ("ID_Tipo_Entidad", "")], AZUL)
    r = tabla(7.6, 8.6, "registro_conteo", [("ID_Registro", "PK"), ("ID_Entidad", "FK"),
              ("Fecha", ""), ("Hora", ""), ("Conteo_Hombres", ""), ("Conteo_Mujeres", ""),
              ("Conteo_Total", "GEN")], VERDE)
    p = tabla(0.4, 3.2, "personas", [("ID_Persona", "PK"), ("Genero_Aproximado", ""),
              ("Edad_Aproximada", ""), ("Color_Aproximado", ""), ("Corte_Cabello", ""),
              ("Altura_Aproximada", "")], MORADO)
    # Relación 1..N entre entidad y registro_conteo
    ax.add_patch(FancyArrowPatch((3.9, 8.0), (7.6, 8.0), arrowstyle="-|>", mutation_scale=14,
                 color=GRIS, linewidth=1.5))
    ax.text(4.05, 8.18, "1", fontsize=9, color=GRIS); ax.text(7.4, 8.18, "N", fontsize=9, color=GRIS)
    ax.text(5.75, 8.42, "tiene", fontsize=8, color=GRIS, style="italic", ha="center")
    ax.text(0.4, 4.0, "personas: identidad re-identificada (poblada por la capa de ReID)",
            fontsize=7.6, color="#777", style="italic")
    ax.text(7.6, 0.7, "[GEN] = columna generada:\nConteo_Total = Conteo_Hombres + Conteo_Mujeres",
            fontsize=7.8, color=VERDE, style="italic")
    plt.tight_layout(); p2 = os.path.join(FIG, "fig2_er.png")
    fig.savefig(p2, dpi=200, bbox_inches="tight"); plt.close(fig); return p2

# ================= FIGURA 3: Conteo por cruce con histéresis =================
def fig_conteo():
    fig, ax = plt.subplots(figsize=(7.8, 3.8)); ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
    ax.add_patch(Rectangle((0.3, 0.3), 9.4, 5.4, fill=False, edgecolor="#999", linewidth=1.3))
    # Banda muerta (histéresis)
    ax.add_patch(Rectangle((0.3, 2.6), 9.4, 0.8, facecolor="#FCF3CF", edgecolor="none", alpha=0.9))
    ax.plot([0.3, 9.7], [3.0, 3.0], color="#E1B000", linewidth=2.4)
    ax.plot([0.3, 9.7], [2.6, 2.6], color="#E1B000", linewidth=0.9, linestyle="--")
    ax.plot([0.3, 9.7], [3.4, 3.4], color="#E1B000", linewidth=0.9, linestyle="--")
    ax.text(9.55, 3.55, "línea (posición_relativa = 0.5)", ha="right", fontsize=8, color="#9A7B00")
    ax.text(0.5, 3.0, "banda ± margen (histéresis)", ha="left", va="center", fontsize=7.6, color="#9A7B00")
    ax.text(1.0, 4.6, 'lado "antes" (arriba)', fontsize=8.5, color=GRIS)
    ax.text(1.0, 1.2, 'lado "despues" (abajo)', fontsize=8.5, color=GRIS)
    # Entrada
    ax.add_patch(Rectangle((2.0, 3.7), 1.0, 1.2, fill=False, edgecolor=VERDE, linewidth=1.8))
    ax.add_patch(FancyArrowPatch((2.5, 3.7), (2.5, 1.7), arrowstyle="-|>", mutation_scale=15, color=VERDE, linewidth=2))
    ax.text(2.5, 1.35, "ENTRADA", ha="center", fontsize=9, color=VERDE, fontweight="bold")
    # Salida
    ax.add_patch(Rectangle((6.9, 1.0), 1.0, 1.2, fill=False, edgecolor=ROJO, linewidth=1.8))
    ax.add_patch(FancyArrowPatch((7.4, 2.2), (7.4, 4.2), arrowstyle="-|>", mutation_scale=15, color=ROJO, linewidth=2))
    ax.text(7.4, 4.5, "SALIDA", ha="center", fontsize=9, color=ROJO, fontweight="bold")
    ax.text(5.0, 0.55, "cooldown de 5 s tras contar evita recuentos por oscilar sobre la línea",
            ha="center", fontsize=7.8, color="#555", style="italic")
    plt.tight_layout(); p = os.path.join(FIG, "fig3_conteo.png")
    fig.savefig(p, dpi=200, bbox_inches="tight"); plt.close(fig); return p

# ================= FIGURA 4: Re-identificación =================
def fig_reid():
    fig, ax = plt.subplots(figsize=(9.0, 3.4)); ax.set_xlim(0, 12); ax.set_ylim(0, 5); ax.axis("off")
    def caja(x, y, t, col, w=2.2, h=1.2, fc="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.10",
                     linewidth=1.5, edgecolor=col, facecolor=fc))
        ax.text(x + w/2, y + h/2, t, ha="center", va="center", fontsize=7.8, color="#222")
    caja(0.2, 3.0, "Persona pasa\ntrack_id = 4", AZUL)
    caja(0.2, 0.6, "Reaparece después\ntrack_id = 11", AZUL)
    caja(3.2, 1.8, "Extraer rasgos:\nrostro (DeepFace)\n+ color HSV cuerpo", MORADO, w=2.6, h=1.6)
    caja(6.4, 1.8, "Similitud coseno\nvs. galería\n(0.6·rostro+0.4·cuerpo)", NARANJA, w=2.6, h=1.6)
    caja(9.4, 2.7, "≥ umbral 0.62:\nMISMA persona\n(reusa ID_Persona)", VERDE, w=2.4, h=1.3, fc="#EAF7F0")
    caja(9.4, 0.7, "< umbral:\nNUEVA persona\n(INSERT en personas)", ROJO, w=2.4, h=1.3, fc="#FDEDEC")
    for (x0, y0), (x1, y1) in [((2.4, 3.6), (3.2, 2.9)), ((2.4, 1.2), (3.2, 2.3)),
                               ((5.8, 2.6), (6.4, 2.6)), ((9.0, 2.8), (9.4, 3.2)),
                               ((9.0, 2.4), (9.4, 1.3))]:
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12,
                     color=GRIS, linewidth=1.2))
    plt.tight_layout(); p = os.path.join(FIG, "fig4_reid.png")
    fig.savefig(p, dpi=200, bbox_inches="tight"); plt.close(fig); return p

# ================= FIGURA 5: Sesiones por día =================
def fig_sesiones():
    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    dias = sorted(por_dia); vals = [por_dia[d] for d in dias]
    etiquetas = [d[5:] for d in dias]  # MM-DD
    barras = ax.bar(etiquetas, vals, color=AZUL, width=0.55, edgecolor="white")
    for b, v in zip(barras, vals):
        ax.text(b.get_x() + b.get_width()/2, v + 0.05, str(v), ha="center", va="bottom",
                fontsize=10, fontweight="bold", color="#222")
    ax.set_ylabel("Sesiones registradas", fontsize=10)
    ax.set_xlabel("Fecha (MM-DD)", fontsize=10)
    ax.set_title("Sesiones de captura registradas en registro_conteo", fontsize=10.5, fontweight="bold")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.set_ylim(0, max(vals) * 1.25 if vals else 1); ax.grid(axis="y", linestyle=":", alpha=0.5)
    plt.tight_layout(); p = os.path.join(FIG, "fig5_sesiones.png")
    fig.savefig(p, dpi=200, bbox_inches="tight"); plt.close(fig); return p

ER_PNG = r"C:\Users\canda\Documents\Universidad 2026\I SEMESTRE\Implementacion BASE se datos II\JIC\Proyecto\Diagrama Entidad-Relacion Contador de personas.drawio.png"

# ================= FIGURA: Modelo relacional derivado =================
def fig_relacional():
    fig, ax = plt.subplots(figsize=(13, 8.7)); ax.set_xlim(0, 26); ax.set_ylim(0, 17); ax.axis("off")
    geom = {}
    GR = "#34495E"
    def draw_table(name, x, ytop, fields, color, w=5.2):
        rh, hh = 0.62, 0.76; h = hh + rh*len(fields)
        ax.add_patch(Rectangle((x, ytop-h), w, h, facecolor="white", edgecolor=color, linewidth=1.7, zorder=3))
        ax.add_patch(Rectangle((x, ytop-hh), w, hh, facecolor=color, edgecolor=color, zorder=3))
        ax.text(x+w/2, ytop-hh/2, name, ha="center", va="center", color="white", fontsize=8.2, fontweight="bold", zorder=4)
        rows = {}
        for i, (f, role) in enumerate(fields):
            yy = ytop-hh-rh*(i+0.5)
            ax.text(x+0.18, yy, f, ha="left", va="center", fontsize=7.3,
                    fontweight="bold" if role == "PK" else "normal",
                    style="italic" if role in ("FK", "GEN") else "normal", color="#1A1A1A", zorder=4)
            if role in ("PK", "FK", "GEN"):
                ax.text(x+w-0.16, yy, role, ha="right", va="center", fontsize=6.0, fontweight="bold",
                        color={"PK": "#1F497D", "FK": "#B9770E", "GEN": "#1F7A54"}[role], zorder=4)
            if i > 0:
                ax.plot([x, x+w], [ytop-hh-rh*i]*2, color="#E5E7E9", linewidth=0.5, zorder=3)
            rows[f] = yy
        geom[name] = dict(x=x, ytop=ytop, w=w, rows=rows)
    def link(fa, fld, tb):
        a, b = geom[fa], geom[tb]; ya = a["rows"][fld]
        xa = a["x"]+a["w"] if (b["x"]+b["w"]/2) >= (a["x"]+a["w"]/2) else a["x"]
        xb, yb = b["x"]+b["w"]/2, b["ytop"]-0.38
        ax.annotate("", xy=(xb, yb), xytext=(xa, ya),
                    arrowprops=dict(arrowstyle="-|>", color="#8A9099", lw=1.0), zorder=1)
        ax.plot([xa], [ya], marker="o", markersize=2.6, color="#8A9099", zorder=2)
    draw_table("Tipos_Dispositivos", 0.3, 16.6, [("ID_Tipo", "PK"), ("Nombre", ""), ("Descripcion", "")], GR, 5.0)
    draw_table("Modelo_Dispositivo", 0.3, 12.6, [("ID_Modelo", "PK"), ("Nombre", ""), ("Descripcion", "")], GR, 5.0)
    draw_table("Marca_Dispositivo", 0.3, 8.6, [("ID_Marca", "PK"), ("Nombre", ""), ("Descripcion", "")], GR, 5.0)
    draw_table("Inventario_Dispositivos", 0.3, 4.6, [("ID_Inventario", "PK"), ("Stock", ""), ("ID_Tipo", "FK"), ("ID_Marca", "FK"), ("ID_Modelo", "FK")], NARANJA, 5.0)
    draw_table("Dispositivo", 6.8, 16.6, [("ID_Dispositivo", "PK"), ("Nombre", ""), ("Estado", ""), ("ID_Tipo", "FK"), ("ID_Modelo", "FK"), ("ID_Marca", "FK"), ("ID_Entidad", "FK")], AZUL, 5.2)
    draw_table("Instalacion", 6.8, 10.0, [("ID_Instalacion", "PK"), ("Fecha_Instalacion", ""), ("Hora_Instalacion", ""), ("ID_Ubicacion", "FK"), ("ID_Dispositivo", "FK")], MORADO, 5.2)
    draw_table("Ubicacion", 6.8, 5.7, [("ID_Ubicacion", "PK"), ("Nombre", ""), ("Direccion", ""), ("Piso", ""), ("Zona", ""), ("Descripcion", "")], MORADO, 5.2)
    draw_table("Tipos_Entidades", 13.4, 16.6, [("ID_Tipo_Entidad", "PK"), ("Nombre", ""), ("Descripcion", "")], GR, 5.2)
    draw_table("Entidad", 13.4, 12.7, [("ID_Entidad", "PK"), ("ID_Tipo_Entidad", "FK"), ("Nombre", ""), ("Descripcion", ""), ("Contacto", "")], VERDE, 5.2)
    draw_table("Registro_Conteo", 13.4, 7.6, [("ID_Registro", "PK"), ("ID_Entidad", "FK"), ("Fecha", ""), ("Hora", ""), ("Conteo_Hombres", ""), ("Conteo_Mujeres", ""), ("Conteo_Total", "GEN")], VERDE, 5.2)
    draw_table("Personas", 19.9, 16.6, [("ID_Persona", "PK"), ("ID_Registro", "FK"), ("Genero_Aproximado", ""), ("Edad_Aproximada", ""), ("Color_Aproximado", ""), ("Corte_Cabello", ""), ("Altura_Aproximada", "")], "#6C3483", 5.6)
    draw_table("Imagenes", 19.9, 9.4, [("ID_Imagen", "PK"), ("ID_Persona", "FK"), ("ID_Registro", "FK"), ("ID_Ubicacion", "FK")], "#6C3483", 5.6)
    for fa, fld, tb in [
        ("Dispositivo", "ID_Tipo", "Tipos_Dispositivos"), ("Dispositivo", "ID_Modelo", "Modelo_Dispositivo"),
        ("Dispositivo", "ID_Marca", "Marca_Dispositivo"), ("Dispositivo", "ID_Entidad", "Entidad"),
        ("Inventario_Dispositivos", "ID_Tipo", "Tipos_Dispositivos"), ("Inventario_Dispositivos", "ID_Modelo", "Modelo_Dispositivo"),
        ("Inventario_Dispositivos", "ID_Marca", "Marca_Dispositivo"), ("Instalacion", "ID_Ubicacion", "Ubicacion"),
        ("Instalacion", "ID_Dispositivo", "Dispositivo"), ("Entidad", "ID_Tipo_Entidad", "Tipos_Entidades"),
        ("Registro_Conteo", "ID_Entidad", "Entidad"), ("Personas", "ID_Registro", "Registro_Conteo"),
        ("Imagenes", "ID_Persona", "Personas"), ("Imagenes", "ID_Registro", "Registro_Conteo"),
        ("Imagenes", "ID_Ubicacion", "Ubicacion")]:
        link(fa, fld, tb)
    plt.tight_layout(); p = os.path.join(FIG, "fig6_relacional.png")
    fig.savefig(p, dpi=200, bbox_inches="tight"); plt.close(fig); return p

f1 = fig_arquitectura(); f2 = fig_er(); f3 = fig_conteo(); f4 = fig_reid(); f5 = fig_sesiones(); f6 = fig_relacional()
print("Figuras OK")

# ===================== DOCUMENTO WORD (estilo MDPI) =====================
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()
sec = doc.sections[0]
sec.page_width = Inches(8.5); sec.page_height = Inches(11)
sec.top_margin = Inches(0.9); sec.bottom_margin = Inches(0.9)
sec.left_margin = Inches(0.9); sec.right_margin = Inches(0.9)
normal = doc.styles["Normal"]
normal.font.name = "Palatino Linotype"; normal.font.size = Pt(10)
normal.paragraph_format.space_after = Pt(6); normal.paragraph_format.line_spacing = 1.15
AZUL_RGB = RGBColor(0x1F, 0x49, 0x7D)

def shade(cell, hx):
    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), hx)
    cell._tc.get_or_add_tcPr().append(sh)

def body(text, just=True, after=6, italic=False, size=10):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if just else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text); r.italic = italic; r.font.size = Pt(size); return p

def heading(num, text, size=13):
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(10); p.paragraph_format.space_after = Pt(4)
    r = p.add_run(f"{num}. {text}" if num else text)
    r.bold = True; r.font.size = Pt(size); r.font.color.rgb = AZUL_RGB; return p

def subheading(num, text):
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
    r = p.add_run(f"{num}. {text}"); r.bold = True; r.italic = True; r.font.size = Pt(10.5); return p

from docx.enum.section import WD_SECTION

def set_columns(section, num, space=432):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols"); sectPr.append(cols)
    cols.set(qn("w:num"), str(num)); cols.set(qn("w:space"), str(space))
    cols.set(qn("w:equalWidth"), "1")

def empezar_dos_columnas():
    s = doc.add_section(WD_SECTION.CONTINUOUS); set_columns(s, 2)

def figura(path, caption, width=6.5):
    # Figura a ancho completo: pasa a 1 columna, coloca la figura y vuelve a 2.
    s1 = doc.add_section(WD_SECTION.CONTINUOUS); set_columns(s1, 1)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Inches(width))
    c = doc.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER; c.paragraph_format.space_after = Pt(6)
    r = c.add_run(caption); r.italic = True; r.font.size = Pt(9)
    s2 = doc.add_section(WD_SECTION.CONTINUOUS); set_columns(s2, 2)

def tabla(headers, rows, caption, mono=False):
    c = doc.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_before = Pt(6); c.paragraph_format.space_after = Pt(2)
    r = c.add_run(caption); r.italic = True; r.font.size = Pt(9)
    t = doc.add_table(rows=1, cols=len(headers)); t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""; pr = hdr[i].paragraphs[0]; pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = pr.add_run(h); run.bold = True; run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF); shade(hdr[i], "1F497D")
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""; pr = cells[i].paragraphs[0]
            pr.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            run = pr.add_run(str(val)); run.font.size = Pt(8.8)
            if mono: run.font.name = "Consolas"
    doc.add_paragraph().paragraph_format.space_after = Pt(2); return t

def codigo(lineas):
    for ln in lineas:
        p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0); p.paragraph_format.left_indent = Inches(0.25)
        r = p.add_run(ln); r.font.name = "Consolas"; r.font.size = Pt(8.5); r.font.color.rgb = RGBColor(0x22,0x33,0x55)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

def relacion(nombre, campos):
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(2); p.paragraph_format.left_indent = Inches(0.15)
    r = p.add_run(nombre + "("); r.font.name = "Consolas"; r.font.size = Pt(8.5); r.bold = True
    for i, (f, role) in enumerate(campos):
        if i > 0:
            s = p.add_run(", "); s.font.name = "Consolas"; s.font.size = Pt(8.5)
        run = p.add_run(f); run.font.name = "Consolas"; run.font.size = Pt(8.5)
        if role == "PK":
            run.underline = True; run.bold = True
        elif role == "FK":
            run.italic = True; run.font.color.rgb = RGBColor(0xB9, 0x77, 0x0E)
        elif role == "GEN":
            run.italic = True; run.font.color.rgb = RGBColor(0x1F, 0x7A, 0x54)
    rp = p.add_run(")"); rp.font.name = "Consolas"; rp.font.size = Pt(8.5); rp.bold = True

# ---- Masthead ----
mh = doc.add_paragraph(); mh.paragraph_format.space_after = Pt(2)
r = mh.add_run("Informe de Proyecto  |  Jornada de Iniciación Científica (JIC)")
r.bold = True; r.font.size = Pt(9); r.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
line = doc.add_paragraph(); line.paragraph_format.space_after = Pt(8)
pdr = line._p.get_or_add_pPr(); pbd = OxmlElement("w:pBdr"); bottom = OxmlElement("w:bottom")
for k, v in (("w:val","single"),("w:sz","6"),("w:space","1"),("w:color","1F497D")):
    bottom.set(qn(k), v)
pbd.append(bottom); pdr.append(pbd)

# ---- Título ----
tp = doc.add_paragraph(); tp.paragraph_format.space_after = Pt(4)
tr = tp.add_run("Sistema de Conteo y Caracterización de Personas por Visión por "
                "Computadora con Re-identificación y Persistencia en una Base de Datos Relacional")
tr.bold = True; tr.font.size = Pt(16); tr.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)

# ---- Autor / afiliación ----
ap = doc.add_paragraph(); ap.paragraph_format.space_after = Pt(0)
a1 = ap.add_run("Angel Candanedo "); a1.bold = True; a1.font.size = Pt(11)
s1a = ap.add_run("1,*"); s1a.font.superscript = True; s1a.font.size = Pt(9)
a2 = ap.add_run("  y  Daniel Urrutia "); a2.bold = True; a2.font.size = Pt(11)
s2a = ap.add_run("1"); s2a.font.superscript = True; s2a.font.size = Pt(9)
af = doc.add_paragraph(); af.paragraph_format.space_after = Pt(0)
afr = af.add_run("1   Facultad de Ingeniería de Sistemas Computacionales, "
                 "Universidad Tecnológica de Panamá, Chiriquí, Panamá")
afr.font.size = Pt(8.5); afr.italic = True
ced = doc.add_paragraph(); ced.paragraph_format.space_after = Pt(0)
cedr = ced.add_run("    Cédula: 4-814-2467 (A. Candanedo)")
cedr.font.size = Pt(8.5); cedr.italic = True
cl = doc.add_paragraph(); cl.paragraph_format.space_after = Pt(0)
clr = cl.add_run("    Curso: Implementación de Base de Datos II  ·  Semestre I, 2026")
clr.font.size = Pt(8.5); clr.italic = True
cp = doc.add_paragraph(); cp.paragraph_format.space_after = Pt(8)
cpr = cp.add_run("*   Correspondencia: [correo electrónico]")
cpr.font.size = Pt(8.5); cpr.italic = True

# ---- Resumen ----
ab = doc.add_paragraph(); ab.paragraph_format.space_after = Pt(4)
abr = ab.add_run("Resumen: "); abr.bold = True; abr.font.size = Pt(9.5)
abt = ab.add_run(
    "El conteo y la caracterización de las personas que circulan por un acceso son "
    "tareas clave para el control de aforo y el análisis de afluencia. Este informe "
    "presenta un sistema que combina visión por computadora con un modelo de datos "
    "relacional para detectar, identificar de forma única y registrar a las personas "
    "que cruzan una línea de conteo. El sistema emplea el detector YOLOv8 junto con el "
    "rastreador ByteTrack para seguir a cada individuo, y una capa de "
    "re-identificación que combina rasgos faciales (DeepFace) y de apariencia "
    "(histograma de color de la ropa) mediante similitud coseno, de modo que una misma "
    "persona que reaparece no se contabiliza como una identidad nueva. Para cada "
    "persona se estiman además atributos aproximados de género, edad y altura. Toda la "
    "información se persiste en una base de datos relacional MySQL —con respaldo "
    "automático en SQLite— estructurada en tres tablas (entidad, registro_conteo y "
    "personas) que incluyen una llave foránea y una columna generada. La validación, "
    "apoyada en una batería de pruebas automatizadas y en " + str(n_sesiones) + " "
    "sesiones de captura reales, confirma que la tubería completa —detección, "
    "re-identificación, análisis y escritura en la base de datos— opera de extremo a "
    "extremo sobre hardware convencional.")
abt.font.size = Pt(9.5)
kw = doc.add_paragraph(); kw.paragraph_format.space_after = Pt(10)
kwr = kw.add_run("Palabras clave: "); kwr.bold = True; kwr.font.size = Pt(9.5)
kwt = kw.add_run("conteo de personas; visión por computadora; YOLOv8; ByteTrack; "
                 "re-identificación; base de datos relacional; MySQL; control de aforo")
kwt.font.size = Pt(9.5)

# ===================== 1. INTRODUCCIÓN =====================
empezar_dos_columnas()
heading("1", "Introducción")
body("El conteo automático de personas y la caracterización de la afluencia en accesos "
     "de locales, instituciones y espacios públicos son capacidades de creciente "
     "demanda para la gestión de aforo, la seguridad y el análisis del comportamiento "
     "de los visitantes. Más allá de saber cuántas personas entran o salen, resulta "
     "valioso distinguir identidades únicas —evitando contar varias veces a quien pasa "
     "repetidamente— y enriquecer el registro con atributos agregados de la población "
     "observada.")
body("Los enfoques tradicionales basados en torniquetes o sensores de barrera son "
     "fiables para un conteo bruto, pero resultan intrusivos y aportan información "
     "limitada: no distinguen identidades ni atributos. La visión por computadora con "
     "aprendizaje profundo permite, a partir de una sola cámara, detectar personas, "
     "seguir su trayectoria y extraer información adicional, a un costo de hardware "
     "reducido. No obstante, el seguimiento por sí solo es frágil ante oclusiones y "
     "reapariciones, que fragmentan la identidad de una persona en múltiples "
     "identificadores y distorsionan el conteo.")
body("Este trabajo aborda dicho problema integrando tres elementos. Primero, un "
     "detector YOLOv8 con el rastreador ByteTrack para la detección y el seguimiento en "
     "tiempo real. Segundo, una capa de re-identificación que reasocia a una misma "
     "persona aunque el rastreador le asigne un nuevo identificador, combinando rasgos "
     "faciales y de apariencia. Tercero —y como eje del proyecto en el marco del curso "
     "de Implementación de Base de Datos II— un modelo de datos relacional que persiste "
     "de forma estructurada las identidades, sus atributos y los conteos por sesión, "
     "con integridad referencial y respaldo automático.")
body("Las contribuciones del proyecto son: (i) una tubería modular y configurable que "
     "integra detección, seguimiento, re-identificación, análisis de atributos y "
     "conteo; (ii) el diseño y la implementación de un esquema relacional con llave "
     "foránea y columna generada, junto con una capa de acceso que abstrae los motores "
     "MySQL y SQLite; y (iii) la validación de extremo a extremo del sistema mediante "
     "pruebas automatizadas y sesiones de captura reales.")

# ===================== 2. MATERIALES Y MÉTODOS =====================
heading("2", "Materiales y Métodos")

subheading("2.1", "Visión general del sistema")
body("El sistema está organizado como una tubería modular en la que cada cuadro de "
     "video atraviesa etapas sucesivas: adquisición, detección y seguimiento, "
     "re-identificación, análisis de atributos, conteo y persistencia. La Figura 1 "
     "resume esta arquitectura y los módulos que la implementan. Un archivo central de "
     "configuración (config.json) parametriza todas las etapas —cámara, detección, "
     "conteo, re-identificación, análisis y base de datos—, lo que permite ajustar el "
     "comportamiento sin modificar el código. Esta separación en módulos de "
     "responsabilidad única facilita las pruebas y la sustitución de componentes.")
figura(f1, "Figura 1. Arquitectura modular del sistema. El flujo va de la adquisición "
       "de video a la persistencia, gobernado por una configuración central.")

subheading("2.2", "Adquisición de video")
body("La captura se abstrae en un módulo de fuente de video que admite tres tipos de "
     "entrada: cámara USB local, transmisión HTTP de una aplicación de teléfono (por "
     "ejemplo, IP Webcam o DroidCam sobre la misma red WiFi) y flujos RTSP de cámaras "
     "IP. La fuente incorpora reconexión automática ante cortes de la señal "
     "inalámbrica, de modo que la captura se reanuda sin intervención del usuario. "
     "Esto dota al prototipo de flexibilidad para operar tanto en un escritorio como "
     "con una cámara remota.")

subheading("2.3", "Detección y seguimiento")
body("La detección de personas se realiza con YOLOv8, restringido a la clase 'persona' "
     "del conjunto COCO. Sobre las detecciones opera el rastreador ByteTrack, que "
     "asocia las cajas entre cuadros y asigna a cada persona un identificador de traza "
     "(track_id). Los parámetros de detección —modelo (yolov8n/s/m), umbral de "
     "confianza, IoU y tamaño de imagen— son configurables, lo que permite intercambiar "
     "velocidad por precisión según el hardware disponible. La configuración validada "
     "emplea el modelo yolov8n con un umbral de confianza de 0.45, IoU de 0.5 y un "
     "tamaño de imagen de 640 píxeles.")

subheading("2.4", "Re-identificación de personas")
body("Para evitar que una misma persona se contabilice como identidades distintas "
     "cuando el rastreador le asigna un nuevo track_id —tras una oclusión o al salir y "
     "reingresar al campo visual— el sistema incorpora una capa de re-identificación. "
     "Por cada persona se extraen dos descriptores complementarios: un vector de "
     "embedding facial, calculado con DeepFace cuando el rostro es visible, y un "
     "histograma de color en el espacio HSV que describe la apariencia de la ropa. "
     "Ambos descriptores se comparan contra una galería de identidades ya vistas "
     "mediante similitud coseno, combinando las dos señales con pesos configurables "
     "(0.6 para el rostro y 0.4 para el cuerpo). Si la similitud supera un umbral "
     "(0.62), se reutiliza el identificador de persona existente; en caso contrario, se "
     "registra una identidad nueva. La galería incorpora un mecanismo de olvido por "
     "tiempo de vida (TTL) y un límite de tamaño para acotar el costo de la búsqueda. "
     "La Figura 2 ilustra este proceso.")
figura(f4, "Figura 2. Proceso de re-identificación. Una persona que reaparece con un "
       "nuevo track_id se reasocia a su identidad por similitud de rasgos.", width=6.2)

subheading("2.5", "Análisis de atributos")
body("Cuando una persona se observa con el cuerpo completo —determinado por una "
     "heurística sobre la proporción y la posición de su caja delimitadora— el sistema "
     "estima atributos aproximados. El género y la edad se obtienen con los modelos "
     "faciales de DeepFace. La altura se estima por dos métodos seleccionables: uno de "
     "proporción simple, calibrado con una persona de altura conocida, y otro de "
     "triangulación monocular basado en un modelo de cámara estenopeica (pinhole) sobre "
     "el plano del suelo, que emplea el campo de visión, la altura de montaje y la "
     "inclinación de la cámara. Asimismo, se estima el color dominante de la ropa y una "
     "aproximación del largo del cabello. Conviene subrayar que estos valores son "
     "estimaciones, no medidas exactas, y se almacenan etiquetados como aproximados.")

subheading("2.6", "Conteo por cruce de línea")
body("El conteo se basa en una línea virtual cuya orientación y posición relativa son "
     "configurables. La lógica, implementada como un componente puro e independiente "
     "del video, asigna a cada persona un 'lado' de la línea ('antes' o 'después') y "
     "contabiliza un evento solo cuando ese lado cambia de forma confirmada. Para "
     "robustez se aplican dos mecanismos: una banda de histéresis de ±40 píxeles "
     "alrededor de la línea, dentro de la cual no se confirma ningún cambio —lo que "
     "filtra el temblor del rastreador—, y un periodo de enfriamiento (cooldown) de 5 "
     "segundos tras cada conteo, que impide recuentos de una persona que oscila sobre "
     "la línea. De manera crucial, la clave de conteo es el identificador de persona "
     "re-identificada y no el track_id, lo que integra la re-identificación con el "
     "conteo. La Figura 3 ilustra el criterio.")
figura(f3, "Figura 3. Conteo por cruce de línea con banda de histéresis y enfriamiento. "
       "El sentido del cambio de lado define entrada o salida.", width=5.8)

subheading("2.7", "Diseño de la base de datos: del modelo entidad-relación al relacional")
body("El diseño de datos constituye el núcleo del proyecto en el contexto del curso de "
     "Implementación de Base de Datos II. El desarrollo partió de un modelo conceptual "
     "entidad-relación (Figura 4) que abarca no solo el conteo de personas, sino también "
     "la infraestructura de dispositivos y ubicaciones que lo soporta, de modo que el "
     "sistema pueda escalar a un despliegue con múltiples cámaras y locales.")
figura(ER_PNG, "Figura 4. Modelo entidad-relación (conceptual) del sistema, con sus "
       "entidades, atributos y relaciones.")
body("El modelo conceptual organiza la información en doce entidades agrupadas en dos "
     "dominios. El dominio de infraestructura describe los dispositivos de captura "
     "(Dispositivo) junto con su Tipo, Modelo y Marca, su Inventario, su Instalación y la "
     "Ubicación física donde operan. El dominio de conteo describe la Entidad —el local o "
     "punto al que pertenece un conteo— y su Tipo, los registros de conteo por sesión "
     "(Registro Conteo), las Personas detectadas y caracterizadas, y las Imágenes "
     "asociadas a cada captura.")
body("A partir del modelo conceptual se derivó el modelo relacional (Figura 5) aplicando "
     "las reglas estándar de transformación: cada entidad se convierte en una tabla con "
     "su llave primaria; cada relación uno-a-muchos se materializa propagando la llave "
     "del lado 'uno' como llave foránea en el lado 'muchos'; y cada atributo se asigna a "
     "la tabla correspondiente. El resultado son doce relaciones con integridad "
     "referencial.")
figura(f6, "Figura 5. Modelo relacional derivado del modelo entidad-relación. Cada tabla "
       "muestra su llave primaria (PK), sus llaves foráneas (FK) y la columna generada (GEN).")
body("La notación del esquema relacional resultante es la siguiente; la llave primaria "
     "aparece subrayada y las llaves foráneas en cursiva:")
relacion("Ubicacion", [("ID_Ubicacion","PK"),("Nombre",""),("Direccion",""),("Piso",""),("Zona",""),("Descripcion","")])
relacion("Tipos_Dispositivos", [("ID_Tipo","PK"),("Nombre",""),("Descripcion","")])
relacion("Modelo_Dispositivo", [("ID_Modelo","PK"),("Nombre",""),("Descripcion","")])
relacion("Marca_Dispositivo", [("ID_Marca","PK"),("Nombre",""),("Descripcion","")])
relacion("Dispositivo", [("ID_Dispositivo","PK"),("Nombre",""),("Estado",""),("ID_Tipo","FK"),("ID_Modelo","FK"),("ID_Marca","FK"),("ID_Entidad","FK")])
relacion("Inventario_Dispositivos", [("ID_Inventario","PK"),("Stock",""),("ID_Tipo","FK"),("ID_Marca","FK"),("ID_Modelo","FK")])
relacion("Instalacion", [("ID_Instalacion","PK"),("Fecha_Instalacion",""),("Hora_Instalacion",""),("ID_Ubicacion","FK"),("ID_Dispositivo","FK")])
relacion("Tipos_Entidades", [("ID_Tipo_Entidad","PK"),("Nombre",""),("Descripcion","")])
relacion("Entidad", [("ID_Entidad","PK"),("Nombre",""),("Descripcion",""),("Contacto",""),("ID_Tipo_Entidad","FK")])
relacion("Registro_Conteo", [("ID_Registro","PK"),("ID_Entidad","FK"),("Fecha",""),("Hora",""),("Conteo_Hombres",""),("Conteo_Mujeres",""),("Conteo_Total","GEN")])
relacion("Personas", [("ID_Persona","PK"),("ID_Registro","FK"),("Genero_Aproximado",""),("Edad_Aproximada",""),("Color_Aproximado",""),("Corte_Cabello",""),("Altura_Aproximada","")])
relacion("Imagenes", [("ID_Imagen","PK"),("ID_Persona","FK"),("ID_Registro","FK"),("ID_Ubicacion","FK")])
doc.add_paragraph().paragraph_format.space_after = Pt(2)
body("Cabe señalar dos criterios de la derivación: la entidad Inventario_Dispositivos no "
     "presentaba una llave primaria explícita en el modelo conceptual, por lo que se "
     "adopta ID_Inventario como clave sustituta; y las relaciones se realizan como llaves "
     "foráneas en la tabla del lado 'muchos' aunque algunas no se hubieran dibujado como "
     "atributo en el diagrama original.")
body("En el prototipo actual se implementó el subconjunto central de este modelo —las "
     "tablas entidad, registro_conteo y personas— sobre una base de datos MySQL llamada "
     "'practica', con respaldo automático en SQLite. La tabla registro_conteo separa el "
     "conteo por género y su columna Conteo_Total es una columna generada; la tabla "
     "personas guarda una fila por cada identidad re-identificada. Las Tablas 1 a 3 "
     "detallan los campos de este subconjunto implementado.")
tabla(["Campo", "Tipo", "Descripción"],
      [["ID_Entidad", "INT", "Clave primaria"],
       ["Nombre", "VARCHAR(150)", "Nombre de la ubicación o cámara"],
       ["Descripcion", "VARCHAR(255)", "Descripción opcional"],
       ["Contacto", "VARCHAR(150)", "Contacto opcional"],
       ["ID_Tipo_Entidad", "INT", "Clasificación opcional de la entidad"]],
      "Tabla 1. Estructura de la tabla entidad.")
tabla(["Campo", "Tipo", "Descripción"],
      [["ID_Registro", "INT", "Clave primaria"],
       ["ID_Entidad", "INT", "Llave foránea → entidad(ID_Entidad)"],
       ["Fecha", "DATE", "Fecha de la sesión"],
       ["Hora", "TIME", "Hora de inicio de la sesión"],
       ["Conteo_Hombres", "INT", "Entradas contabilizadas como hombre"],
       ["Conteo_Mujeres", "INT", "Entradas contabilizadas como mujer"],
       ["Conteo_Total", "INT (generada)", "Suma calculada por el motor"]],
      "Tabla 2. Estructura de la tabla registro_conteo.")
tabla(["Campo", "Tipo", "Descripción"],
      [["ID_Persona", "INT", "Clave primaria (identidad re-identificada)"],
       ["Genero_Aproximado", "VARCHAR(50)", "Hombre / Mujer / Desconocido"],
       ["Edad_Aproximada", "INT", "Edad estimada en años"],
       ["Color_Aproximado", "VARCHAR(100)", "Color dominante de la ropa"],
       ["Corte_Cabello", "VARCHAR(100)", "Largo aproximado del cabello"],
       ["Altura_Aproximada", "DECIMAL(5,2)", "Altura estimada en cm"]],
      "Tabla 3. Estructura de la tabla personas.")
body("La definición de la columna generada, que ilustra una característica relevante "
     "del modelo, es la siguiente:")
codigo(["Conteo_Total INT GENERATED ALWAYS AS",
        "    (Conteo_Hombres + Conteo_Mujeres) STORED"])
body("La capa de acceso a datos se diseñó con varios criterios propios de una "
     "implementación robusta. Abstrae el motor de almacenamiento mediante un parámetro "
     "de configuración: utiliza MySQL de forma predeterminada y, si la conexión falla, "
     "recurre automáticamente a un archivo SQLite que reproduce el mismo esquema, de "
     "modo que ninguna captura se pierde. Dado que las claves primarias no son "
     "autoincrementales en el esquema del usuario, los nuevos identificadores se asignan "
     "con la estrategia MAX(id)+1. Cada ejecución del programa abre una 'sesión', "
     "materializada como una fila en registro_conteo sobre la que se acumulan los "
     "conteos. Por último, el refinamiento progresivo de los atributos de una persona se "
     "realiza con sentencias UPDATE que emplean la función COALESCE, de manera que un "
     "nuevo dato nunca sobrescribe con un valor nulo la información ya conocida.")

subheading("2.8", "Entorno y herramientas")
body("El sistema se implementó en Python con una arquitectura modular. La Tabla 4 "
     "resume los componentes tecnológicos y su función. La captura de validación se "
     "efectuó con la cámara integrada del equipo, configurada a 1280×720 píxeles.")
tabla(["Componente", "Herramienta", "Función"],
      [["Lenguaje", "Python", "Implementación del sistema"],
       ["Detección", "Ultralytics YOLOv8", "Detección de personas"],
       ["Seguimiento", "ByteTrack", "Asignación de trazas (track_id)"],
       ["Atributos / ReID", "DeepFace (TensorFlow)", "Género, edad y embedding facial"],
       ["Visión", "OpenCV", "Captura, recorte y visualización"],
       ["Cómputo", "PyTorch", "Inferencia del detector"],
       ["Base de datos", "MySQL + SQLite", "Persistencia con respaldo"],
       ["Análisis numérico", "NumPy / SciPy", "Similitud y geometría"]],
      "Tabla 4. Componentes tecnológicos del sistema.")

# ===================== 3. RESULTADOS =====================
heading("3", "Resultados")
body("El sistema opera de extremo a extremo en tiempo real: detecta y sigue a las "
     "personas, les asigna una identidad estable mediante re-identificación, estima sus "
     "atributos cuando las condiciones lo permiten, contabiliza los cruces de la línea y "
     "persiste cada resultado en la base de datos, mostrando además en pantalla los "
     "acumulados de entradas, salidas, aforo, conteo por género y número de personas "
     "únicas.")
body("La correctitud de la lógica se validó con una batería de pruebas automatizadas y "
     "con un simulador de extremo a extremo que inyecta personas sintéticas —incluida "
     "una que reaparece con un track_id distinto— y comprueba que el conteo, la "
     "re-identificación y la escritura en la base de datos funcionan de forma "
     "integrada, sin necesidad de cámara ni de un servidor de base de datos real. Este "
     "enfoque de prueba permite verificar el comportamiento de manera reproducible.")
body("En cuanto a la captura real, el sistema registró " + str(n_sesiones) + " sesiones "
     "de conteo en la tabla registro_conteo, comprendidas entre el " + f_min + " y el " +
     f_max + ", todas asociadas a la entidad configurada ('" + entidad_nombre + "'). La "
     "Figura 6 muestra su distribución por día. Cada sesión generó correctamente su fila "
     "con la fecha, la hora y el vínculo de llave foránea a la entidad, lo que confirma "
     "el funcionamiento del modelo de sesiones y de la integridad referencial.")
figura(f5, "Figura 6. Sesiones de captura registradas por fecha en la tabla "
       "registro_conteo durante la validación.", width=5.2)
body("Por su parte, la capa de re-identificación pobló la tabla personas con " +
     str(n_personas) + " identidades únicas, cada una con su descriptor de apariencia "
     "(color de ropa). La Tabla 5 reproduce estos registros tal como quedaron "
     "almacenados, evidenciando el vínculo entre la visión por computadora y el modelo "
     "de datos: cada identidad re-identificada se materializa como una fila persistente.")
_rows = []
for p in personas:
    _rows.append([p[0], p[1] if p[1] else "—", p[2] if p[2] is not None else "—",
                  p[3] if p[3] else "—", p[4] if p[4] else "—",
                  p[5] if p[5] is not None else "—"])
if not _rows:
    _rows = [["—", "—", "—", "—", "—", "—"]]
tabla(["ID_Persona", "Género", "Edad", "Color ropa", "Cabello", "Altura"],
      _rows, "Tabla 5. Identidades re-identificadas almacenadas en la tabla personas.")
body("En las sesiones de validación, los atributos de género, edad y altura quedaron "
     "mayormente sin determinar, dado que su estimación solo se activa cuando la persona "
     "se observa con el cuerpo completo y, en el caso del género, cuando el rostro es "
     "clasificable; el descriptor de color de ropa, en cambio, se obtuvo de forma "
     "consistente. Este comportamiento es coherente con el diseño conservador del "
     "sistema, que prefiere registrar un atributo como aproximado o nulo antes que "
     "afirmar un valor poco fiable.")

# ===================== 4. DISCUSIÓN =====================
heading("4", "Discusión")
body("Los resultados confirman que la integración de visión por computadora con un "
     "modelo de datos relacional es viable y funcional sobre hardware convencional. La "
     "principal fortaleza del sistema frente a un contador simple radica en la "
     "re-identificación —que reduce el sobreconteo de personas recurrentes— y en la "
     "persistencia estructurada, que convierte el conteo en información consultable y "
     "analizable. El diseño de la capa de datos, con su respaldo automático en SQLite, "
     "su columna generada y su refinamiento no destructivo de atributos mediante "
     "COALESCE, aporta robustez e integridad al registro.")
body("El proyecto también presenta limitaciones que conviene reconocer. La "
     "re-identificación basada en color de ropa puede confundir a personas vestidas de "
     "forma similar, por lo que su fiabilidad aumenta cuando el rostro es visible; los "
     "atributos de género, edad y altura son estimaciones aproximadas y dependen de las "
     "condiciones de captura; y el modelo de datos, por diseño del esquema, acumula el "
     "conteo por género en lugar de separar entradas y salidas, lo que limita el "
     "análisis direccional a la visualización en pantalla. Además, el uso de una sola "
     "línea y una sola cámara restringe la cobertura a un punto de paso, y la variante "
     "ligera del detector prioriza la velocidad sobre la precisión.")
body("Frente a soluciones basadas en sensores de hardware, el enfoque propuesto ofrece "
     "una riqueza de información considerablemente mayor —identidad, atributos y "
     "trazabilidad por sesión— a cambio de un mayor costo computacional y de la "
     "necesidad de calibración. En comparación con un contador de visión sin "
     "persistencia, el valor diferencial de este trabajo reside precisamente en el "
     "modelo de datos que respalda y estructura cada observación.")
body("Como líneas de mejora se identifican: extender el esquema para registrar eventos "
     "individuales de entrada y salida con marca de tiempo —habilitando análisis "
     "direccional y de permanencia—; incorporar embeddings de cuerpo completo más "
     "robustos que el histograma de color para la re-identificación; soportar múltiples "
     "cámaras y entidades de forma simultánea; evaluar cuantitativamente la precisión "
     "del conteo y de los atributos frente a un conjunto de referencia; y considerar el "
     "despliegue en dispositivos de borde. Dado que se procesan imágenes de personas, "
     "todo despliegue real debe contemplar además las consideraciones de privacidad y "
     "protección de datos aplicables.")

# ===================== 5. CONCLUSIONES =====================
heading("5", "Conclusiones")
body("Este informe documentó el diseño, la implementación y la validación de un sistema "
     "de conteo y caracterización de personas que integra detección con YOLOv8, "
     "seguimiento con ByteTrack, re-identificación por rasgos faciales y de apariencia, "
     "estimación de atributos aproximados y, como eje central, la persistencia en una "
     "base de datos relacional. El modelo de datos —tres tablas con llave foránea, una "
     "columna generada y una capa de acceso con respaldo automático entre MySQL y "
     "SQLite— estructura cada identidad y cada sesión de conteo con integridad. La "
     "validación mediante pruebas automatizadas y sesiones de captura reales confirmó "
     "el funcionamiento integral de la tubería sobre hardware convencional. Si bien "
     "persisten retos en la precisión de los atributos y en la cobertura, el trabajo "
     "demuestra cómo la visión por computadora y un buen diseño de base de datos se "
     "complementan, y establece una base sólida con un camino claro de evolución.")

# ===================== Back matter =====================
def backmatter(label, text):
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(4)
    r = p.add_run(label + " "); r.bold = True; r.italic = True; r.font.size = Pt(9)
    t = p.add_run(text); t.font.size = Pt(9); t.italic = True
backmatter("Disponibilidad de datos:", "Los datos se almacenan en la base de datos "
           "'practica' (MySQL) con respaldo local en SQLite.")
backmatter("Financiamiento:", "Esta investigación no recibió financiamiento externo.")
backmatter("Conflictos de interés:", "El autor declara no tener conflictos de interés.")

# ===================== Referencias =====================
heading("", "Referencias")
refs = [
 "Redmon, J.; Divvala, S.; Girshick, R.; Farhadi, A. You Only Look Once: Unified, "
 "Real-Time Object Detection. En Proceedings of the IEEE Conference on Computer Vision "
 "and Pattern Recognition (CVPR), 2016; pp. 779–788.",
 "Jocher, G.; Chaurasia, A.; Qiu, J. Ultralytics YOLOv8. 2023. Disponible en línea: "
 "https://github.com/ultralytics/ultralytics.",
 "Zhang, Y.; Sun, P.; Jiang, Y.; et al. ByteTrack: Multi-Object Tracking by Associating "
 "Every Detection Box. En Proceedings of the European Conference on Computer Vision "
 "(ECCV), 2022; pp. 1–21.",
 "Serengil, S. I.; Ozpinar, A. LightFace: A Hybrid Deep Face Recognition Framework. En "
 "Innovations in Intelligent Systems and Applications Conference (ASYU), 2020; pp. 23–27.",
 "Bradski, G. The OpenCV Library. Dr. Dobb's Journal of Software Tools, 2000.",
 "Lin, T.-Y.; Maire, M.; Belongie, S.; et al. Microsoft COCO: Common Objects in "
 "Context. En Proceedings of the European Conference on Computer Vision (ECCV), 2014; "
 "pp. 740–755.",
 "DuBois, P. MySQL, 5th ed.; Addison-Wesley: Boston, MA, USA, 2013.",
 "Hipp, D. R. SQLite. Disponible en línea: https://www.sqlite.org.",
]
for i, rf in enumerate(refs, 1):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.3); p.paragraph_format.first_line_indent = Inches(-0.3)
    rn = p.add_run(f"{i}.  "); rn.bold = True; rn.font.size = Pt(8.5)
    rt = p.add_run(rf); rt.font.size = Pt(8.5)

out = os.path.join(BASE, "Informe_JIC_Contador_de_Personas.docx")
doc.save(out)
print("DOCUMENTO GUARDADO EN:", out)
