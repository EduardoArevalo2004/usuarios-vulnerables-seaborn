# Publicar el aplicativo en la nube (paso a paso)

Tiempo: unos 20 minutos. Se necesita una cuenta de **GitHub** (gratis). La cuenta de Streamlit se crea con la de GitHub.

## Parte 1 · Subir el proyecto a GitHub

**Opción A, sin instalar nada (desde el navegador):**
1. Entra a <https://github.com>, inicia sesión y pulsa **+ → New repository**.
2. Nombre: `usuarios-vulnerables-seaborn`. Marca **Public**. No marques «Add a README» (ya tenemos uno). Pulsa **Create repository**.
3. En la página del repositorio vacío, pulsa **uploading an existing file**.
4. Abre la carpeta del proyecto en tu computadora, selecciona **todo su contenido** (no la carpeta, lo de adentro) y arrástralo a la página.
5. Escribe un mensaje como «Primera versión del aplicativo» y pulsa **Commit changes**.
6. **Revisa** que aparezcan las carpetas `.github`, `.streamlit`, `datos`, `docs`, `notebooks`, `scripts` y `tests`.
   El navegador a veces no sube las carpetas que empiezan con punto. Si faltan `.github` o `.streamlit`, usa la opción B.

**Opción B, con Git (recomendada):** abre una terminal dentro de la carpeta del proyecto y escribe:

```bash
git init
git add .
git commit -m "Primera versión del aplicativo"
git branch -M main
git remote add origin https://github.com/EduardoArevalo2004/usuarios-vulnerables-seaborn.git
git push -u origin main
```

## Parte 2 · Permitir que GitHub Actions guarde los datos
1. En el repositorio, ve a **Settings → Actions → General**.
2. En **Workflow permissions**, elige **Read and write permissions** y pulsa **Save**.
3. Ve a la pestaña **Actions**, abre «Actualizar datos» y pulsa **Run workflow** con «Regenerar» marcado.
   Al terminar (círculo verde), `datos/metadata.json` dirá «GitHub Actions» y tendrá el enlace a la versión.

## Parte 3 · Publicar en Streamlit Community Cloud
1. Entra a <https://share.streamlit.io> → **Continue to sign-in** → **Continue with GitHub** y autoriza.
2. Arriba a la derecha pulsa **Create app** → **Yup, I have an app**.
3. Llena:
   - **Repository:** `EduardoArevalo2004/usuarios-vulnerables-seaborn`
   - **Branch:** `main`
   - **Main file path:** `app_usuarios_vulnerables.py`
   - **App URL:** elige un nombre corto, por ejemplo `usuarios-vulnerables-peru`
4. En **Advanced settings**, elige **Python 3.12**.
5. Pulsa **Deploy**. La primera vez tarda 2 o 3 minutos. Al terminar tendrás un enlace como
   `https://usuarios-vulnerables-peru.streamlit.app`, abierto a cualquier persona.

## Parte 4 · Comprobar que todo se actualiza solo
- **Cambio de código:** edita algo (por ejemplo, un texto del Inicio) en GitHub con el lápiz ✏️ y pulsa **Commit**.
  En uno o dos minutos el aplicativo publicado muestra el cambio.
- **Datos nuevos:** sube un Excel nuevo del ONSV a `datos/fuente/` (**Add file → Upload files**). En la pestaña
  **Actions** verás correr «Actualizar datos» y luego un commit «Datos actualizados automáticamente». El aplicativo
  se vuelve a publicar con los datos nuevos (sección *Arquitectura y actualización* → fecha).
- **Pruebas:** cada cambio corre «Probar aplicativo». Si algo se rompe, aparece una ✗ roja antes de que lo note el público.
- **Descarga automática (opcional):** si el ONSV da un enlace directo al Excel, guárdalo en **Settings → Secrets and
  variables → Actions → Variables → New repository variable** con el nombre `DATOS_URL`. El flujo de cada lunes lo
  descargará solo.

## Para la exposición
- Genera un **código QR** del enlace `.streamlit.app` y ponlo en la diapositiva para que el profesor y los compañeros
  lo abran desde el celular.
- Si la aplicación estuvo varios días sin visitas, Streamlit la «duerme». Ábrela unos minutos antes de exponer y
  pulsa el botón para despertarla si aparece.
- Plan B: `notebooks/02_aplicativo_en_colab.ipynb` (aplicativo en Colab) y los gráficos ya generados.
