# Generador de Catálogos PDF

App web móvil para generar catálogos PDF por categoría desde un Excel.

---

## Opción A — Streamlit Cloud (GRATIS, sin instalar nada)

1. Crea una cuenta gratis en https://streamlit.io/cloud  
2. Sube esta carpeta a un repositorio de GitHub (también gratis).  
3. En Streamlit Cloud: **New app → elige tu repo → archivo: app.py → Deploy**.  
4. Te da una URL tipo `https://tu-app.streamlit.app` que abre perfecto en el celular.  
5. En el celular: abre esa URL en Chrome/Safari → menú ⋮ → "Agregar a pantalla de inicio" → queda como app.

---

## Opción B — Ejecutar local en tu PC (para probar)

```bash
# 1. Instalar dependencias (solo la primera vez)
pip install -r requirements.txt

# 2. Lanzar la app
streamlit run app.py
```

Se abre automáticamente en el navegador en http://localhost:8501  
Desde el celular (en la misma red Wi-Fi): http://IP-DE-TU-PC:8501

---

## Cómo obtener el enlace de descarga de OneDrive

1. En OneDrive, clic derecho en el archivo Excel → **Compartir**.  
2. Elige **Cualquier persona con el vínculo puede ver**.  
3. Copia el enlace. Ejemplo:  
   `https://onedrive.live.com/...?e=AbCdEf`  
4. Cambia el final por `?download=1`:  
   `https://onedrive.live.com/...?download=1`  
5. Pega esa URL en la app.

---

## Flujo de uso en el celular

1. Abre la URL de la app.
2. Sube el Excel o pega el enlace de OneDrive.
3. Selecciona la hoja y configura las columnas (solo la primera vez).
4. Sube el logo (opcional).
5. Elige las categorías que quieres.
6. Presiona **Generar PDFs** → descarga el ZIP o el PDF.
