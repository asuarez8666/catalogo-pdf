import os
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
# CONFIG
# =========================
PAGE_W, PAGE_H = A4
MARGIN_X = 1.6 * cm
TOP_Y = PAGE_H - 1.6 * cm

MAX_PX = (1400, 1400)
JPEG_QUALITY = 75
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 60

SESSION = requests.Session()
IMG_READER_CACHE = {}

# =========================
# HELPERS
# =========================
def is_url(s):
    return isinstance(s, str) and s.lower().startswith(("http://", "https://"))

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
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "-"
        n = int(round(float(v)))
        return f"{n:,}"
    except Exception:
        return str(v)

def normalize_path(raw):
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return ""
    s = str(raw).replace("\n", "").replace("\r", "").replace("\t", "").strip()
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'").strip()
    m = re.search(r'HYPERLINK\("([^"]+)"', s, flags=re.IGNORECASE)
    if m:
        s = m.group(1)
    return s.strip('"').strip("'").strip()

def load_logo(logo_file):
    if logo_file is None:
        return None
    try:
        img = PILImage.open(logo_file).convert("RGBA")
        img.thumbnail((700, 260))
        return ImageReader(img)
    except Exception:
        return None

def load_product_image(img_ref):
    key = normalize_path(img_ref)
    if not key:
        return None
    if key in IMG_READER_CACHE:
        return IMG_READER_CACHE[key]
    try:
        if is_url(key):
            r = SESSION.get(key, timeout=(CONNECT_TIMEOUT, READ_TIMEOUT))
            r.raise_for_status()
            img = PILImage.open(BytesIO(r.content)).convert("RGB")
        else:
            IMG_READER_CACHE[key] = None
            return None
        img.thumbnail(MAX_PX)
        buff = BytesIO()
        img.save(buff, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        reader = ImageReader(BytesIO(buff.getvalue()))
        IMG_READER_CACHE[key] = reader
        return reader
    except Exception:
        IMG_READER_CACHE[key] = None
        return None

# =========================
# DRAW
# =========================
def draw_header(c, logo_reader):
    if logo_reader:
        logo_w = 6.8 * cm
        logo_h = 2.3 * cm
        c.drawImage(logo_reader, MARGIN_X, TOP_Y - logo_h,
                    logo_w, logo_h, mask="auto", preserveAspectRatio=True)
        c.setStrokeColor(colors.lightgrey)
        c.setLineWidth(0.8)
        c.line(MARGIN_X, TOP_Y - logo_h - 0.2 * cm,
               PAGE_W - MARGIN_X, TOP_Y - logo_h - 0.2 * cm)


def draw_page(c, row, logo, col_ref, col_desc, col_price, col_photo,
              col_stock, col_unit, col_termo, moneda_label):
    draw_header(c, logo)

    img = load_product_image(row[col_photo])
    img_x = MARGIN_X
    img_y = 5.0 * cm
    img_w = PAGE_W - 2 * MARGIN_X
    img_h = PAGE_H - img_y - 5.0 * cm

    if img:
        c.drawImage(img, img_x, img_y, img_w, img_h,
                    preserveAspectRatio=True, anchor="c")
    else:
        c.setStrokeColor(colors.lightgrey)
        c.rect(img_x, img_y, img_w, img_h)

    c.setStrokeColor(colors.black)
    c.setLineWidth(0.6)
    c.line(MARGIN_X, 2.9 * cm, PAGE_W - MARGIN_X, 2.9 * cm)

    ref    = clean(row[col_ref])
    desc   = clean(row[col_desc])
    stock  = clean(row[col_stock])
    unidad = clean(row[col_unit])
    termo  = clean(row[col_termo])
    precio = fmt_precio(row[col_price])

    if desc:
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 11)
        c.drawString(MARGIN_X, 3.35 * cm, desc[:80])

    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN_X, 2.2 * cm, f"Referencia: {ref}")

    c.setFont("Helvetica", 11)
    c.drawString(MARGIN_X, 1.6 * cm, f"Stock: {stock}")
    c.drawString(MARGIN_X + 6.2 * cm, 1.6 * cm, f"Unidad: {unidad}")

    if termo:
        c.setFont("Helvetica", 11)
        c.drawString(MARGIN_X, 1.15 * cm, f"Termo: {termo}")

    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(PAGE_W - MARGIN_X, 1.6 * cm,
                      f"Precio {moneda_label}: {precio}")


def generar_pdf(group, logo, col_ref, col_desc, col_price, col_photo,
                col_stock, col_unit, col_termo, moneda_label):
    buff = BytesIO()
    c = canvas.Canvas(buff, pagesize=A4)
    for _, row in group.iterrows():
        draw_page(c, row, logo, col_ref, col_desc, col_price, col_photo,
                  col_stock, col_unit, col_termo, moneda_label)
        c.showPage()
    c.save()
    return buff.getvalue()


# =========================
# STREAMLIT UI
# =========================
st.set_page_config(page_title="Generador de Catálogos", page_icon="📄", layout="centered")
st.title("📄 Generador de Catálogos PDF")
st.caption("Selecciona categorías y descarga los PDFs al instante.")

# ── 1. Archivo Excel ────────────────────────────────────────────────────────
st.header("1. Cargar archivo Excel")
excel_source = st.radio("¿Dónde está el Excel?",
                        ["Subir archivo", "URL pública (OneDrive / Google Drive)"],
                        horizontal=True)

df = None
if excel_source == "Subir archivo":
    uploaded = st.file_uploader("Selecciona el .xlsx", type=["xlsx", "xls"])
    if uploaded:
        with st.spinner("Leyendo Excel…"):
            sheets = pd.ExcelFile(uploaded).sheet_names
            sheet = st.selectbox("Hoja:", sheets)
            df = pd.read_excel(uploaded, sheet_name=sheet)
            df.columns = [c.strip() for c in df.columns]

else:
    url_excel = st.text_input(
        "URL directa de descarga del Excel",
        placeholder="https://onedrive.live.com/download?..."
    )
    st.caption("En OneDrive: comparte el archivo → copia el enlace → cambia `?e=…` por `?download=1`")
    if url_excel:
        with st.spinner("Descargando Excel…"):
            try:
                r = requests.get(url_excel, timeout=30)
                r.raise_for_status()
                excel_bytes = BytesIO(r.content)
                sheets = pd.ExcelFile(excel_bytes).sheet_names
                sheet = st.selectbox("Hoja:", sheets)
                df = pd.read_excel(excel_bytes, sheet_name=sheet)
                df.columns = [c.strip() for c in df.columns]
                st.success("Excel cargado correctamente.")
            except Exception as e:
                st.error(f"No se pudo descargar el Excel: {e}")

# ── 2. Configuración de columnas ────────────────────────────────────────────
if df is not None:
    st.header("2. Configurar columnas")
    cols = list(df.columns)

    col1, col2 = st.columns(2)
    with col1:
        col_cat   = st.selectbox("Columna CATEGORÍA",  cols, index=min(2, len(cols)-1))
        col_ref   = st.selectbox("Columna REFERENCIA", cols, index=min(0, len(cols)-1))
        col_desc  = st.selectbox("Columna DESCRIPCIÓN",cols, index=min(1, len(cols)-1))
        col_photo = st.selectbox("Columna FOTO (URL)", cols, index=min(6, len(cols)-1))
    with col2:
        col_price = st.selectbox("Columna PRECIO",     cols, index=min(11, len(cols)-1))
        col_stock = st.selectbox("Columna STOCK",      cols, index=min(7, len(cols)-1))
        col_unit  = st.selectbox("Columna UNIDAD",     cols, index=min(8, len(cols)-1))
        col_termo = st.selectbox("Columna TERMO",      cols, index=min(12, len(cols)-1))

    moneda_label = st.text_input("Etiqueta de moneda en el PDF", value="COP")

    # ── 3. Logo ──────────────────────────────────────────────────────────────
    st.header("3. Logo (opcional)")
    logo_file = st.file_uploader("Sube tu logo (.png / .jpg)", type=["png", "jpg", "jpeg"])
    logo = load_logo(logo_file)
    if logo:
        st.success("Logo cargado.")

    # ── 4. Selección de categorías ──────────────────────────────────────────
    st.header("4. Elegir categorías")
    cats_disponibles = sorted(
        [str(c) for c in df[col_cat].dropna().unique()]
    )
    cats_sel = st.multiselect(
        "Categorías a incluir:",
        options=cats_disponibles,
        default=cats_disponibles[:1] if cats_disponibles else [],
        placeholder="Elige una o más categorías…"
    )

    if cats_sel:
        n_items = df[df[col_cat].astype(str).isin(cats_sel)].shape[0]
        st.info(f"**{n_items} productos** seleccionados en {len(cats_sel)} categoría(s).")

    # ── 5. Generar ──────────────────────────────────────────────────────────
    st.header("5. Generar PDFs")
    modo = st.radio("Formato de descarga:", ["Un PDF por categoría (ZIP)", "Un PDF con todo"], horizontal=True)

    if st.button("🚀 Generar PDFs", disabled=not cats_sel, type="primary"):
        df_sel = df[df[col_cat].astype(str).isin(cats_sel)].copy()
        IMG_READER_CACHE.clear()

        if modo == "Un PDF por categoría (ZIP)":
            zip_buff = BytesIO()
            with zipfile.ZipFile(zip_buff, "w", zipfile.ZIP_DEFLATED) as zf:
                bar = st.progress(0)
                for i, cat in enumerate(cats_sel):
                    st.write(f"Generando: **{cat}**…")
                    group = df_sel[df_sel[col_cat].astype(str) == cat]
                    pdf_bytes = generar_pdf(
                        group, logo, col_ref, col_desc, col_price,
                        col_photo, col_stock, col_unit, col_termo, moneda_label
                    )
                    zf.writestr(f"CATALOGO_{safe_name(cat)}.pdf", pdf_bytes)
                    bar.progress((i + 1) / len(cats_sel))

            st.success("✅ PDFs generados correctamente.")
            st.download_button(
                label="⬇️ Descargar ZIP con todos los PDFs",
                data=zip_buff.getvalue(),
                file_name="catalogos.zip",
                mime="application/zip",
                use_container_width=True,
            )

        else:  # Un solo PDF
            st.write("Generando PDF unificado…")
            buff = BytesIO()
            c = canvas.Canvas(buff, pagesize=A4)
            bar = st.progress(0)
            total = len(df_sel)
            for i, (_, row) in enumerate(df_sel.iterrows()):
                draw_page(c, row, logo, col_ref, col_desc, col_price,
                          col_photo, col_stock, col_unit, col_termo, moneda_label)
                c.showPage()
                bar.progress((i + 1) / total)
            c.save()

            st.success("✅ PDF generado correctamente.")
            cats_label = "_".join(safe_name(c) for c in cats_sel[:3])
            st.download_button(
                label="⬇️ Descargar PDF",
                data=buff.getvalue(),
                file_name=f"CATALOGO_{cats_label}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
