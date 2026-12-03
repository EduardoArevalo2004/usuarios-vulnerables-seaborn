# Usuarios vulnerables de la vía en el Perú · Seaborn

Aplicativo interactivo que analiza a los **peatones, motociclistas y ciclistas** fallecidos en siniestros de tránsito
en el Perú (2021-2024) con **Seaborn**, la librería de visualización estadística de Python.

**Curso:** Tecnologías Emergentes · **Datos:** Observatorio Nacional de Seguridad Vial (ONSV-MTC)

- **Aplicativo en línea:** https://usuarios-vulnerables-seaborn-bz2uqmynsdfi5xpyjzsjb3.streamlit.app/
- **Cuaderno «desde cero» en Colab:** [abrir](https://colab.research.google.com/github/EduardoArevalo2004/usuarios-vulnerables-seaborn/blob/main/notebooks/01_desde_cero.ipynb)

![Arquitectura](docs/arquitectura.png)

## Qué muestra
- **61 de cada 100** fallecidos son peatones, motociclistas o ciclistas.
- Los **motociclistas** son el grupo vulnerable más grande (31 %).
- **56 %** de los usuarios vulnerables muere de noche (18:00-05:59), con un pico entre las 18:00 y las 20:00.
- **61 %** de los motociclistas fallecidos que conducían no tenía licencia.
- Los motociclistas fallecidos son jóvenes (mediana de 31 años); los peatones, mayores (52 años).

## Secciones del aplicativo
| Sección | Qué tiene |
|---|---|
| Inicio | Indicadores y participación de cada grupo |
| Dónde, Perfiles regionales, Cuándo, Quiénes, Cómo | Análisis por departamento, hora, edad, clase de siniestro y licencia |
| Comparar departamentos | Hasta 4 departamentos lado a lado |
| **Arquitectura y actualización** | Diagrama, estructura de los datos y fecha de la última actualización |
| Datos | Tabla filtrada y descarga en CSV |

## Estructura del repositorio
```
app_usuarios_vulnerables.py   aplicativo (Streamlit + Seaborn)
requirements.txt              librerías (pandas < 3: ver nota)
.streamlit/config.toml        colores de la interfaz y runOnSave (cambios en vivo)
datos/
  fuente/                     Excel original del ONSV (aquí se sube la base nueva)
  fallecidos_limpio.csv       datos limpios (los genera GitHub Actions)
  metadata.json               cuándo y desde qué archivo se actualizó
  config.json                 años que se excluyen (2025 está incompleto)
scripts/actualizar_datos.py   Excel → CSV limpio + metadata
tests/test_app.py             pruebas automáticas (pytest)
notebooks/
  01_desde_cero.ipynb         el programa construido paso a paso
  02_aplicativo_en_colab.ipynb el aplicativo completo abierto desde Colab
docs/                         diagrama y guía para publicar
.github/workflows/            actualizar-datos.yml y probar.yml
```

## Cómo correrlo en tu computadora
```bash
pip install -r requirements.txt
streamlit run app_usuarios_vulnerables.py
```
Sin interfaz (genera los PNG y CSV en `salida/`): `python app_usuarios_vulnerables.py`

## Modificar el diseño en vivo desde el código
1. Abre el aplicativo (`streamlit run app_usuarios_vulnerables.py`) y, al lado, el archivo `app_usuarios_vulnerables.py`
   en VS Code.
2. Cambia algo en el código, por ejemplo un color de `COLORES`, y **guarda** (`Ctrl + S`).
3. El aplicativo se vuelve a ejecutar solo (`runOnSave = true` en `.streamlit/config.toml`) y el gráfico cambia.

## Cómo se actualiza
1. Se sube el Excel nuevo del ONSV a `datos/fuente/` (o se descarga solo si existe la variable `DATOS_URL`).
2. **GitHub Actions** ejecuta `scripts/actualizar_datos.py`, guarda el CSV limpio y hace un commit.
3. **Streamlit Community Cloud** ve el commit y vuelve a publicar el aplicativo.
4. Otro flujo prueba el aplicativo (`pytest`) en cada cambio.

Pasos detallados para publicar: [docs/PUBLICAR.md](docs/PUBLICAR.md)

## Nota técnica: pandas 3
Con **Seaborn 0.13.2 y pandas 3**, los gráficos que usan columnas de tipo categoría **mezclan colores y paneles**
(por ejemplo, el panel «Ciclistas» muestra los datos de otro grupo). Lo detectamos al probar el aplicativo; por eso
`requirements.txt` fija `pandas < 3` y el aplicativo avisa si encuentra pandas 3.

## Limitaciones
Solo siniestros fatales. Datos preliminares con subregistro: la base recoge el 93 % de los fallecidos oficiales de 2021
y el 63 % de 2024, por eso se comparan porcentajes. Muestra patrones, no causas.
