import re
import math
import zipfile
import requests
import pandas as pd
import streamlit as st
from io import BytesIO
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader

# =========================
# ✏️  CONFIGURACIÓN FIJA
#     Solo tú editas esto
# =========================
EXCEL_URL  = "https://roeljoyas-my.sharepoint.com/:x:/p/asuarez/IQDyfIxZ5-c6TqjX2iTeRsf0AY_C1IrPlDaQ7tOeUXI_y0M?e=OY5bwM&download=1"
SHEET_NAME = "SUBIDA"

# Columna categoría (por nombre)
COL_CAT = "cat_des"

# Columnas fijas (por posición: A=0, B=1…)
COL_REF   = 0    # A - Referencia
COL_DESC  = 1    # B - Descripción
COL_PHOTO = 6    # G - Foto URL
COL_STOCK = 7    # H - Stock
COL_UNIT  = 8    # I - Unidad
COL_TERMO = 12   # M - Termo

# Columnas de precio: { "Nombre visible": posición }
PRECIOS = {
    "Detal":  11,   # L
    "Mayor":  9,    # J  ← ajusta si es otra columna
    "Bodega": 10,   # K  ← ajusta si es otra columna
}

# Logo: URL pública o déjalo "" para omitirlo
LOGO_URL = ""
# =========================

PAGE_W, PAGE_H = A4
MARGIN_X = 1.6 * cm
TOP_Y = PAGE_H - 1.6 * cm
SESSION = requests.Session()

# ---------- helpers ----------
def safe_name(s):
    s = "" if pd.isna(s) else str(s)
    s = re.sub(r'[\\/:*?"<>|]+', "-", s).strip()
    return s[:120] or "SIN_CATEGORIA"

def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return str(v).strip()

def fmt_precio(v):
    try:
        n = int(round(float(v)))
        return f"{n:,}"
    except Exception:
        return "-"

def normalize_path(raw):
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return ""
    s = str(raw).replace("\n","").replace("\r","").replace("\t","").strip()
    m = re.search(r'HYPERLINK\("([^"]+)"', s, re.IGNORECASE)
    if m:
        s = m.group(1)
    return s.strip('"').strip("'").strip()

@st.cache_data(show_spinner=False)
def cargar_excel():
    r = SESSION.get(EXCEL_URL, timeout=60)
    r.raise_for_status()
    df = pd.read_excel(BytesIO(r.content), sheet_name=SHEET_NAME)
    df.columns = [c.strip() for c in df.columns]
    return df

@st.cache_data(show_spinner=False)
def cargar_logo():
    if not LOGO_URL:
        return None
    try:
        r = SESSION.get(LOGO_URL, timeout=15)
        r.raise_for_status()
        img = PILImage.open(BytesIO(r.content)).convert("RGBA")
        img.thumbnail((700, 260))
        return ImageReader(img)
    except Exception:
        return None

img_cache = {}

def load_img(img_ref):
    key = normalize_path(img_ref)
    if not key:
        return None
    if key in img_cache:
        return img_cache[key]
    try:
        if not key.lower().startswith("http"):
            img_cache[key] = None
            return None
        r = SESSION.get(key, timeout=(10, 60))
        r.raise_for_status()
        img = PILImage.open(BytesIO(r.content)).convert("RGB")
        img.thumbnail((1400, 1400))
        buff = BytesIO()
        img.save(buff, format="JPEG", quality=75, optimize=True)
        reader = ImageReader(BytesIO(buff.getvalue()))
        img_cache[key] = reader
        return reader
    except Exception:
        img_cache[key] = None
        return None

# ---------- PDF ----------
def draw_page(c, row, logo, col_ref, col_desc, col_price, col_photo,
              col_stock, col_unit, col_termo, precio_label):

    if logo:
        lw, lh = 6.8*cm, 2.3*cm
        c.drawImage(logo, MARGIN_X, TOP_Y-lh, lw, lh, mask="auto", preserveAspectRatio=True)
        c.setStrokeColor(colors.lightgrey)
        c.setLineWidth(0.8)
        c.line(MARGIN_X, TOP_Y-lh-0.2*cm, PAGE_W-MARGIN_X, TOP_Y-lh-0.2*cm)

    img = load_img(row[col_photo])
    ix, iy = MARGIN_X, 5.0*cm
    iw, ih = PAGE_W-2*MARGIN_X, PAGE_H-iy-5.0*cm
    if img:
        c.drawImage(img, ix, iy, iw, ih, preserveAspectRatio=True, anchor="c")
    else:
        c.setStrokeColor(colors.lightgrey)
        c.rect(ix, iy, iw, ih)

    c.setStrokeColor(colors.black)
    c.setLineWidth(0.6)
    c.line(MARGIN_X, 2.9*cm, PAGE_W-MARGIN_X, 2.9*cm)

    desc   = clean(row[col_desc])
    ref    = clean(row[col_ref])
    stock  = clean(row[col_stock])
    unidad = clean(row[col_unit])
    termo  = clean(row[col_termo])
    precio = fmt_precio(row[col_price])

    if desc:
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 11)
        c.drawString(MARGIN_X, 3.35*cm, desc[:80])

    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN_X, 2.2*cm, f"Referencia: {ref}")
    c.setFont("Helvetica", 11)
    c.drawString(MARGIN_X, 1.6*cm, f"Stock: {stock}")
    c.drawString(MARGIN_X+6.2*cm, 1.6*cm, f"Unidad: {unidad}")
    if termo:
        c.drawString(MARGIN_X, 1.15*cm, f"Termo: {termo}")
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(PAGE_W-MARGIN_X, 1.6*cm, f"Precio {precio_label}: {precio}")

def generar_pdf(group, logo, col_ref, col_desc, col_price, col_photo,
                col_stock, col_unit, col_termo, precio_label):
    buff = BytesIO()
    c = canvas.Canvas(buff, pagesize=A4)
    for _, row in group.iterrows():
        draw_page(c, row, logo, col_ref, col_desc, col_price, col_photo,
                  col_stock, col_unit, col_termo, precio_label)
        c.showPage()
    c.save()
    return buff.getvalue()

# =========================
# UI
# =========================
st.set_page_config(page_title="Catálogos Roel", page_icon="📄", layout="centered")
st.title("📄 Catálogos Roel Joyas")

# Botón refrescar
col_btn, col_info = st.columns([1, 3])
with col_btn:
    if st.button("🔄 Refrescar Excel", use_container_width=True):
        st.cache_data.clear()
        img_cache.clear()
        st.rerun()

# Cargar datos
with st.spinner("Cargando Excel…"):
    try:
        df = cargar_excel()
    except Exception as e:
        st.error(f"No se pudo cargar el Excel: {e}")
        st.stop()

with col_info:
    st.caption(f"✅ {len(df)} productos cargados")

# Mapeo de columnas por posición
cols_pos = list(df.columns)

col_ref_n   = cols_pos[COL_REF]
col_desc_n  = cols_pos[COL_DESC]
col_photo_n = cols_pos[COL_PHOTO]
col_stock_n = cols_pos[COL_STOCK]
col_unit_n  = cols_pos[COL_UNIT]
col_termo_n = cols_pos[COL_TERMO]

if COL_CAT not in df.columns:
    st.error(f"No existe la columna '{COL_CAT}' en el Excel.")
    st.stop()

st.divider()

# ── Selector de precio ──────────────────────────────────────────────────────
st.subheader("Tipo de precio")
precio_sel = st.radio(
    "¿Qué precio mostrar en el catálogo?",
    options=list(PRECIOS.keys()),
    horizontal=True,
)
col_price_n  = cols_pos[PRECIOS[precio_sel]]
precio_label = precio_sel   # aparece en el PDF como "Precio Detal: 4,300"

st.divider()

# ── Categorías ──────────────────────────────────────────────────────────────
st.subheader("Categorías")
cats = sorted([str(c) for c in df[COL_CAT].dropna().unique()])
cats_sel = st.multiselect("Selecciona una o más categorías:", options=cats,
                           placeholder="Elige aquí…")

if cats_sel:
    n = df[df[COL_CAT].astype(str).isin(cats_sel)].shape[0]
    st.info(f"{n} productos · precio **{precio_sel}**")

st.divider()

# ── Generar ─────────────────────────────────────────────────────────────────
logo = cargar_logo()
modo = st.radio("Formato de descarga:", ["Un PDF por categoría (ZIP)", "Un solo PDF"],
                horizontal=True)

if st.button("🚀 Generar catálogo", disabled=not cats_sel,
             type="primary", use_container_width=True):
    df_sel = df[df[COL_CAT].astype(str).isin(cats_sel)].copy()
    args = (logo, col_ref_n, col_desc_n, col_price_n, col_photo_n,
            col_stock_n, col_unit_n, col_termo_n, precio_label)

    if modo == "Un PDF por categoría (ZIP)":
        zip_buff = BytesIO()
        with zipfile.ZipFile(zip_buff, "w", zipfile.ZIP_DEFLATED) as zf:
            bar = st.progress(0)
            for i, cat in enumerate(cats_sel):
                st.write(f"Generando: {cat}…")
                g = df_sel[df_sel[COL_CAT].astype(str) == cat]
                zf.writestr(f"CATALOGO_{safe_name(cat)}.pdf", generar_pdf(g, *args))
                bar.progress((i+1)/len(cats_sel))
        st.success("✅ Listo")
        st.download_button("⬇️ Descargar ZIP", zip_buff.getvalue(),
                           f"catalogos_{precio_sel}.zip", "application/zip",
                           use_container_width=True)
    else:
        bar = st.progress(0)
        buff = BytesIO()
        c = canvas.Canvas(buff, pagesize=A4)
        total = len(df_sel)
        for i, (_, row) in enumerate(df_sel.iterrows()):
            draw_page(c, row, *args)
            c.showPage()
            bar.progress((i+1)/total)
        c.save()
        st.success("✅ Listo")
        cats_label = "_".join(safe_name(c) for c in cats_sel[:3])
        st.download_button("⬇️ Descargar PDF", buff.getvalue(),
                           f"catalogo_{cats_label}_{precio_sel}.pdf", "application/pdf",
                           use_container_width=True)
