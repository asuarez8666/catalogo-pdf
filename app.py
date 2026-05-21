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

# =============================================================
# ✏️  CONFIGURACIÓN POR PAÍS  —  solo tú editas esta sección
# =============================================================
PAISES = {
    "🇨🇴 Colombia": {
        "excel_url":  "https://roeljoyas-my.sharepoint.com/:x:/p/asuarez/IQDyfIxZ5-c6TqjX2iTeRsf0AY_C1IrPlDaQ7tOeUXI_y0M?e=OY5bwM&download=1",
        "sheet":      "SUBIDA",
        "col_cat":    "cat_des",
        "col_ref":    0,
        "col_desc":   1,
        "col_photo":  6,
        "col_stock":  7,
        "col_unit":   8,
        "col_termo":  12,
        "precios": {
            "Detal":  4,
            "Mayor":  5,
            "Bodega": 11,
        },
    },
    "🇲🇽 México": {
        "excel_url":  "https://roeljoyas-my.sharepoint.com/:x:/p/asuarez/IQCoQex_rNjGTb_DEvI9dAt0AZps3CAnl3LA4Q2SqLSx1n8?e=QhzD2q&download=1",
        "sheet":      "SUBIDA",
        "col_cat":    "cat_des",
        "col_ref":    0,
        "col_desc":   2,
        "col_photo":  7,
        "col_stock":  8,
        "col_unit":   9,
        "col_termo":  12,
        "precios": {
            "Detal":  14,
            "Tienda": 15,
            "Bodega": 6,
        },
    },
    "🇨🇱 Chile": {
        "excel_url":  "https://roeljoyas-my.sharepoint.com/:x:/p/asuarez/IQA8J1taR6XgSKmbGUVCOd6RAaBxT1o93zW0yB-jYcgK_kI?e=VaMm1J&download=1",
        "sheet":      "SUBIDA",
        "col_cat":    "cat_des",
        "col_ref":    0,
        "col_desc":   1,
        "col_photo":  6,
        "col_stock":  7,
        "col_unit":   8,
        "col_termo":  12,
        "precios": {
            "Detal":  4,
            "Mayor":  5,
            "Bodega": 11,
        },
    },
}

LOGO_URL = ""
# =============================================================

PAGE_W, PAGE_H = A4
MARGIN_X = 1.6 * cm
TOP_Y    = PAGE_H - 1.6 * cm
SESSION  = requests.Session()

def safe_name(s):
    s = "" if pd.isna(s) else str(s)
    return re.sub(r'[\\/:*?"<>|]+', "-", s).strip()[:120] or "SIN_CATEGORIA"

def clean(v):
    return "" if (v is None or (isinstance(v, float) and math.isnan(v))) else str(v).strip()

def fmt_precio(v):
    try:
        return f"{int(round(float(v))):,}"
    except Exception:
        return "-"

def normalize_path(raw):
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return ""
    s = str(raw).replace("\n","").replace("\r","").replace("\t","").strip()
    m = re.search(r'HYPERLINK\("([^"]+)"', s, re.IGNORECASE)
    return (m.group(1) if m else s).strip('"').strip("'").strip()

@st.cache_data(show_spinner=False)
def cargar_excel(url, sheet):
    r = SESSION.get(url, timeout=60)
    r.raise_for_status()
    df = pd.read_excel(BytesIO(r.content), sheet_name=sheet)
    df.columns = [str(c).strip() for c in df.columns]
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

# ── Caché de imágenes con límite de memoria ───────────────────
img_cache = {}
MAX_IMG_CACHE = 30

def load_img(img_ref):
    key = normalize_path(img_ref)
    if not key or not key.lower().startswith("http"):
        return None
    if key in img_cache:
        return img_cache[key]
    # Si el caché está lleno, limpiarlo para liberar memoria
    if len(img_cache) >= MAX_IMG_CACHE:
        img_cache.clear()
    try:
        r = SESSION.get(key, timeout=(10, 60))
        r.raise_for_status()
        img = PILImage.open(BytesIO(r.content)).convert("RGB")
        img.thumbnail((800, 800))          # reducido de 1400 → 800
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=60, optimize=True)  # calidad 75 → 60
        buf.seek(0)
        reader = ImageReader(buf)
        img_cache[key] = reader
        return reader
    except Exception:
        img_cache[key] = None
        return None

def draw_page(c, row, logo, cfg, col_names, col_price_name, precio_label):
    col_ref   = col_names[cfg["col_ref"]]
    col_desc  = col_names[cfg["col_desc"]]
    col_photo = col_names[cfg["col_photo"]]
    col_stock = col_names[cfg["col_stock"]]
    col_unit  = col_names[cfg["col_unit"]]
    col_termo = col_names[cfg["col_termo"]]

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

    if clean(row[col_desc]):
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 11)
        c.drawString(MARGIN_X, 3.35*cm, clean(row[col_desc])[:80])

    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN_X, 2.2*cm, f"Referencia: {clean(row[col_ref])}")
    c.setFont("Helvetica", 11)
    c.drawString(MARGIN_X, 1.6*cm, f"Stock: {clean(row[col_stock])}")
    c.drawString(MARGIN_X+6.2*cm, 1.6*cm, f"Unidad: {clean(row[col_unit])}")
    if clean(row[col_termo]):
        c.drawString(MARGIN_X, 1.15*cm, f"Termo: {clean(row[col_termo])}")
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(PAGE_W-MARGIN_X, 1.6*cm,
                      f"Precio {precio_label}: {fmt_precio(row[col_price_name])}")

def generar_pdf(group, logo, cfg, col_names, col_price_name, precio_label):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for _, row in group.iterrows():
        draw_page(c, row, logo, cfg, col_names, col_price_name, precio_label)
        c.showPage()
    c.save()
    return buf.getvalue()

# ── UI ────────────────────────────────────────────────────────
st.set_page_config(page_title="Catálogos Roel", page_icon="📄", layout="centered")

st.markdown("""
    <style>
        header[data-testid="stHeader"] { display: none; }
        #MainMenu { visibility: hidden; }
        footer { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

st.title("📄 Catálogos Roel Joyas")

# ── 1. País ───────────────────────────────────────────────────
st.subheader("País")
pais_sel = st.selectbox("País:", options=list(PAISES.keys()), label_visibility="collapsed")
cfg = PAISES[pais_sel]

if not cfg["excel_url"]:
    st.warning(f"El Excel de {pais_sel} aún no está configurado.")
    st.stop()

col_btn, col_info = st.columns([1, 3])
with col_btn:
    if st.button("🔄 Refrescar Excel", use_container_width=True):
        st.cache_data.clear()
        img_cache.clear()
        st.rerun()

with st.spinner("Cargando Excel…"):
    try:
        df = cargar_excel(cfg["excel_url"], cfg["sheet"])
    except Exception as e:
        st.error(f"No se pudo cargar el Excel: {e}")
        st.stop()

with col_info:
    st.caption(f"✅ {len(df)} productos cargados")

col_names = list(df.columns)

if cfg["col_cat"] not in df.columns:
    st.error(f"No existe la columna '{cfg['col_cat']}' en el Excel.")
    st.stop()

st.divider()

# ── 2. Precio ─────────────────────────────────────────────────
st.subheader("Tipo de precio")
precio_sel     = st.radio("Precio:", list(cfg["precios"].keys()),
                           horizontal=True, label_visibility="collapsed")
col_price_name = col_names[cfg["precios"][precio_sel]]

st.divider()

# ── 3. Categorías ─────────────────────────────────────────────
st.subheader("Categorías")
cats     = sorted([str(c) for c in df[cfg["col_cat"]].dropna().unique()])
cats_sel = st.multiselect("Categorías:", cats,
                           placeholder="Elige una o más…",
                           label_visibility="collapsed")
if cats_sel:
    n = df[df[cfg["col_cat"]].astype(str).isin(cats_sel)].shape[0]
    st.info(f"{n} productos · {pais_sel} · precio **{precio_sel}**")

st.divider()

# ── 4. Generar ────────────────────────────────────────────────
logo = cargar_logo()
modo = st.radio("Formato:", ["Un PDF por categoría (ZIP)", "Un solo PDF"], horizontal=True)

if st.button("🚀 Generar catálogo", disabled=not cats_sel,
             type="primary", use_container_width=True):
    df_sel = df[df[cfg["col_cat"]].astype(str).isin(cats_sel)].copy()
    img_cache.clear()   # limpiar antes de generar para partir con memoria fresca

    if modo == "Un PDF por categoría (ZIP)":
        zip_buf = BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            bar = st.progress(0)
            for i, cat in enumerate(cats_sel):
                st.write(f"Generando: {cat}…")
                g   = df_sel[df_sel[cfg["col_cat"]].astype(str) == cat]
                pdf = generar_pdf(g, logo, cfg, col_names, col_price_name, precio_sel)
                zf.writestr(f"CATALOGO_{safe_name(cat)}.pdf", pdf)
                img_cache.clear()   # limpiar entre categorías
                bar.progress((i+1)/len(cats_sel))
        st.success("✅ Listo")
        st.download_button("⬇️ Descargar ZIP", zip_buf.getvalue(),
                           f"catalogos_{precio_sel}.zip", "application/zip",
                           use_container_width=True)
    else:
        bar = st.progress(0)
        buf = BytesIO()
        c   = canvas.Canvas(buf, pagesize=A4)
        for i, (_, row) in enumerate(df_sel.iterrows()):
            draw_page(c, row, logo, cfg, col_names, col_price_name, precio_sel)
            c.showPage()
            bar.progress((i+1)/len(df_sel))
        c.save()
        st.success("✅ Listo")
        cats_label = "_".join(safe_name(x) for x in cats_sel[:3])
        st.download_button("⬇️ Descargar PDF", buf.getvalue(),
                           f"catalogo_{cats_label}_{precio_sel}.pdf", "application/pdf",
                           use_container_width=True)
