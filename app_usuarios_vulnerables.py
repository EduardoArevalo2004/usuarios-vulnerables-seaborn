"""
Usuarios vulnerables de la vía en el Perú, 2021-2024
APLICATIVO INTERACTIVO hecho en Python con Seaborn (gráficos) y Streamlit (interfaz).

Datos: Observatorio Nacional de Seguridad Vial (ONSV-MTC), base de personas
involucradas en siniestros de tránsito fatales 2021-2025 (preliminar).

De dónde lee los datos (en este orden):
  1. datos/fallecidos_limpio.csv  -> lo genera scripts/actualizar_datos.py (y GitHub Actions)
  2. el Excel más reciente de datos/fuente/ (o un *PERSONAS*.xlsx junto a este archivo)
  3. si no hay nada, el aplicativo pide subir el Excel

Cómo usarlo:
  pip install -r requirements.txt
  streamlit run app_usuarios_vulnerables.py

Opcional, salida estática sin interfaz (PNG + CSV en la carpeta "salida"):
  python app_usuarios_vulnerables.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import textwrap
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import transforms
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import FuncFormatter, MultipleLocator, PercentFormatter
from scipy.cluster.hierarchy import fcluster

# ════════════════════════════════════════════════════════════════════════════
# 1. CONFIGURACIÓN
# ════════════════════════════════════════════════════════════════════════════
CARPETA = Path(__file__).resolve().parent
CARPETA_DATOS = CARPETA / "datos"
CARPETA_FUENTE = CARPETA_DATOS / "fuente"          # aquí se deja el Excel del ONSV
ARCHIVO_LIMPIO = CARPETA_DATOS / "fallecidos_limpio.csv"
ARCHIVO_METADATA = CARPETA_DATOS / "metadata.json"  # cuándo y desde qué archivo se actualizó
ARCHIVO_CONFIG = CARPETA_DATOS / "config.json"      # años que se excluyen (editable)
CARPETA_SALIDA = CARPETA / "salida"
# Huella del código: si se edita este archivo (un color, un título...), los gráficos guardados en caché
# se vuelven a dibujar. Así, al guardar el archivo, el aplicativo muestra el cambio al instante.
VERSION_CODIGO = hashlib.md5(Path(__file__).read_bytes()).hexdigest()[:10]


def _leer_json(ruta: Path, defecto: dict) -> dict:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


CONFIG = _leer_json(ARCHIVO_CONFIG, {"anios_excluidos": [2025]})
METADATA = _leer_json(ARCHIVO_METADATA, {})
# 2025 se excluye: la base recoge solo el 27 % de ese año (ver datos/config.json)
ANIOS = METADATA.get("anios") or [2021, 2022, 2023, 2024]
FUENTE = ("Fuente: ONSV-MTC, personas involucradas en siniestros de tránsito fatales "
          "2021-2025 (preliminar). Elaboración propia.")

MOTOS = {"MOTOCICLETA", "MOTOCICLETA ELECTRICA", "BICIMOTO", "SCOOTER",
         "TRIMOTO PASAJERO", "TRIMOTO CARGA", "TRICICLO MOTORIZADO"}
CICLOS = {"BICICLETA", "TRICICLO NO MOTORIZADO"}
MOTOCICLISTAS, PEATONES, CICLISTAS, OCUPANTES = (
    "Motociclistas", "Peatones", "Ciclistas", "Ocupantes de otros vehículos")
GRUPOS = [MOTOCICLISTAS, PEATONES, CICLISTAS, OCUPANTES]
VULNERABLES = [MOTOCICLISTAS, PEATONES, CICLISTAS]
COLORES = {MOTOCICLISTAS: "#f1740e", PEATONES: "#eb6834", CICLISTAS: "#1baf7a", OCUPANTES: "#9b9a94"}
CORTOS = {MOTOCICLISTAS: "motociclistas", PEATONES: "peatones", CICLISTAS: "ciclistas", OCUPANTES: "otros"}

REGION = {
    "Amazonas": "Selva", "Áncash": "Sierra", "Apurímac": "Sierra", "Arequipa": "Sierra",
    "Ayacucho": "Sierra", "Cajamarca": "Sierra", "Callao": "Costa", "Cusco": "Sierra",
    "Huancavelica": "Sierra", "Huánuco": "Sierra", "Ica": "Costa", "Junín": "Sierra",
    "La Libertad": "Costa", "Lambayeque": "Costa", "Lima": "Costa", "Loreto": "Selva",
    "Madre de Dios": "Selva", "Moquegua": "Costa", "Pasco": "Sierra", "Piura": "Costa",
    "Puno": "Sierra", "San Martín": "Selva", "Tacna": "Costa", "Tumbes": "Costa", "Ucayali": "Selva",
}
REGIONES = ["Costa", "Sierra", "Selva"]
COLORES_REGION = {"Costa": "#eda100", "Sierra": "#6250d6", "Selva": "#008300"}
MARCAS_REGION = {"Costa": "o", "Sierra": "s", "Selva": "D"}
POSICION_ETIQUETA = {"Cusco": "izq", "Arequipa": "izq", "Huánuco": "izq", "Ica": "arriba", "San Martín": "izq", "Loreto": "arriba"}
TONOS_COMPARACION = ["#0b0b0b", "#6f6d68", "#a9a7a0", "#d3d1ca"]  # departamentos en el comparador

SUPERFICIE, TINTA, TINTA_2, TENUE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
REJILLA, EJE, SOMBRA = "#e1e0d9", "#c3c2b7", "#f0efec"
RAMPA_AZUL = LinearSegmentedColormap.from_list(
    "azul", ["#f3f7fc", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"])

DIAS = ["LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO", "DOMINGO"]
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
HORAS_NOCHE = list(range(18, 24)) + list(range(0, 6))

DEPARTAMENTOS = {
    "AMAZONAS": "Amazonas", "ANCASH": "Áncash", "APURIMAC": "Apurímac", "AREQUIPA": "Arequipa",
    "AYACUCHO": "Ayacucho", "CAJAMARCA": "Cajamarca", "CALLAO": "Callao", "CUSCO": "Cusco",
    "HUANCAVELICA": "Huancavelica", "HUANUCO": "Huánuco", "ICA": "Ica", "JUNIN": "Junín",
    "LA LIBERTAD": "La Libertad", "LAMBAYEQUE": "Lambayeque", "LIMA": "Lima", "LORETO": "Loreto",
    "MADRE DE DIOS": "Madre de Dios", "MOQUEGUA": "Moquegua", "PASCO": "Pasco", "PIURA": "Piura",
    "PUNO": "Puno", "SAN MARTIN": "San Martín", "TACNA": "Tacna", "TUMBES": "Tumbes", "UCAYALI": "Ucayali",
}
CLASES = {"ATROPELLO FUGA": "Atropello con fuga", "CHOQUE FUGA": "Choque con fuga",
          "CHOQUE CON OBJETO FIJO": "Choque con objeto fijo", "CAÍDA DE PASAJERO": "Caída de pasajero"}
LICENCIAS = {"SIN LICENCIA": "Sin licencia", "VIGENTE": "Vigente", "VENCIDA": "Vencida",
             "RETENIDA": "Retenida, cancelada u otra", "CANCELADA": "Retenida, cancelada u otra",
             "SUSPENDIDA": "Retenida, cancelada u otra", "OBSERVADA": "Retenida, cancelada u otra",
             "INHABILITADO": "Retenida, cancelada u otra", "LICENCIA CLASE A": "Retenida, cancelada u otra"}
REDES = {"NACIONAL": "Carretera nacional", "DEPARTAMENTAL": "Carretera departamental",
         "PROVINCIAL": "Carretera provincial", "URBANO": "Vía urbana", "SIN CLASIFICAR": "Sin clasificar"}

sns.set_theme(style="whitegrid", rc={
    "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE, "savefig.facecolor": SUPERFICIE,
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "text.color": TINTA, "axes.labelcolor": TINTA_2, "xtick.color": TINTA_2, "ytick.color": TINTA_2,
    "axes.edgecolor": EJE, "grid.color": REJILLA, "grid.linewidth": .7, "axes.linewidth": .8,
    "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14, "legend.frameon": False, "legend.fontsize": 9,
})


def pct(valor: float, decimales: int = 1) -> str:
    return f"{valor:.{decimales}f} %".replace(".", ",")


def entero(valor: float) -> str:
    return f"{int(round(valor)):,}"


def envolver(texto: str, ancho: int = 14) -> str:
    return "\n".join(textwrap.wrap(texto, ancho, break_long_words=False))


# ════════════════════════════════════════════════════════════════════════════
# 2. CARGA Y LIMPIEZA
# ════════════════════════════════════════════════════════════════════════════
def _fila_encabezado(fuente) -> int:
    """El Excel trae notas arriba; busca la fila donde empiezan los nombres de columna."""
    vista = pd.read_excel(fuente, header=None, nrows=15)
    for i, fila in vista.iterrows():
        if fila.astype(str).str.strip().eq("CÓDIGO SINIESTRO").any():
            return int(i)
    raise ValueError("No se encontró la columna 'CÓDIGO SINIESTRO'. ¿Es la base de personas del ONSV?")


def buscar_excel() -> Path | None:
    """El Excel más reciente de datos/fuente/; si no hay, uno *PERSONAS*.xlsx junto al aplicativo."""
    candidatos = sorted(CARPETA_FUENTE.glob("*.xls*"), key=lambda r: r.stat().st_mtime, reverse=True)
    candidatos += sorted(CARPETA.glob("*PERSONAS*.xls*"))
    return candidatos[0] if candidatos else None


def leer_crudo(fuente) -> pd.DataFrame:
    """Lee el Excel del ONSV tal como viene (todas las personas), con nombres y textos sin espacios sobrantes."""
    encabezado = _fila_encabezado(fuente)
    if hasattr(fuente, "seek"):
        fuente.seek(0)
    crudo = pd.read_excel(fuente, header=encabezado)
    crudo.columns = crudo.columns.astype(str).str.strip()
    texto = crudo.select_dtypes(include=["object", "string"]).columns
    crudo[texto] = crudo[texto].apply(lambda c: c.astype("string").str.strip())
    return crudo


def anios_disponibles(crudo: pd.DataFrame, excluidos=None) -> list[int]:
    excluidos = CONFIG.get("anios_excluidos", []) if excluidos is None else excluidos
    anios = pd.to_numeric(crudo["AÑO"], errors="coerce").dropna().astype(int).unique()
    return sorted(int(a) for a in anios if a not in excluidos)


def cargar_datos(fuente, anios: list[int] | None = None) -> pd.DataFrame:
    """Lee el Excel del ONSV y devuelve una fila por persona fallecida en los años elegidos."""
    crudo = fuente if isinstance(fuente, pd.DataFrame) else leer_crudo(fuente)
    anios = anios or ANIOS

    fallecido = crudo["GRAVEDAD"].eq("FALLECIDO").fillna(False).astype(bool)
    datos = crudo[fallecido & crudo["AÑO"].isin(anios)].copy()

    tipo, vehiculo = datos["TIPO PERSONA"], datos["VEHÍCULO"]
    datos["grupo"] = np.select(
        [tipo.eq("PEATÓN").fillna(False).astype(bool), vehiculo.isin(MOTOS).astype(bool),
         vehiculo.isin(CICLOS).astype(bool)],
        [PEATONES, MOTOCICLISTAS, CICLISTAS], default=OCUPANTES)
    datos["grupo"] = pd.Categorical(datos["grupo"], categories=GRUPOS)
    datos["vulnerable"] = datos["grupo"].isin(VULNERABLES)
    datos["anio"] = datos["AÑO"].astype(int)
    datos["hora"] = pd.to_numeric(datos["HORA"], errors="coerce")
    datos["noche"] = datos["hora"].isin(HORAS_NOCHE)
    datos["dia"] = pd.Categorical(datos["DIA"], categories=DIAS)
    datos["tipo_dia"] = np.where(datos["DIA"].isin(["SÁBADO", "DOMINGO"]), "Fin de semana", "Lunes a viernes")
    edad = pd.to_numeric(datos["EDAD"], errors="coerce")
    datos["edad"] = edad.where(edad.between(0, 110))
    datos["departamento"] = datos["DEPARTAMENTO"].map(DEPARTAMENTOS).fillna(datos["DEPARTAMENTO"])
    datos["region"] = datos["departamento"].map(REGION)
    datos["sexo"] = datos["SEXO"].map({"MASCULINO": "Hombre", "FEMENINO": "Mujer"})
    datos["clase"] = datos["CLASE DE SINIESTRO"].map(
        lambda c: "Sin dato" if pd.isna(c) else CLASES.get(c, str(c).capitalize()))
    datos["licencia"] = datos["ESTADO LICENCIA"].map(LICENCIAS)
    datos["red_vial"] = datos["RED VIAL"].map(REDES).fillna("Sin clasificar")

    columnas = ["anio", "MES", "dia", "tipo_dia", "hora", "noche", "departamento", "region", "PROVINCIA",
                "DISTRITO", "grupo", "vulnerable", "TIPO PERSONA", "VEHÍCULO", "edad", "sexo", "clase",
                "TIPO DE VÍA", "red_vial", "licencia"]
    return datos[columnas].reset_index(drop=True)


def leer_limpio(ruta) -> pd.DataFrame:
    """Lee datos/fallecidos_limpio.csv y recupera los tipos (categorías ordenadas, verdadero/falso)."""
    datos = pd.read_csv(ruta, encoding="utf-8-sig", dtype={"MES": "string", "PROVINCIA": "string",
                                                            "DISTRITO": "string", "TIPO DE VÍA": "string"})
    datos["grupo"] = pd.Categorical(datos["grupo"], categories=GRUPOS)
    datos["dia"] = pd.Categorical(datos["dia"], categories=DIAS)
    for columna in ("noche", "vulnerable"):
        datos[columna] = datos[columna].astype(str).str.lower().eq("true")
    datos["anio"] = datos["anio"].astype(int)
    return datos[datos["anio"].isin(ANIOS)].reset_index(drop=True)


def aplicar_filtros(datos, f: dict, con_grupos: bool = True) -> pd.DataFrame:
    """Aplica los filtros globales. f es un diccionario con las selecciones de la barra lateral."""
    vista = datos[datos["anio"].isin(f["anios"])]
    if f["regiones"]:
        vista = vista[vista["region"].isin(f["regiones"])]
    if f["departamentos"]:
        vista = vista[vista["departamento"].isin(f["departamentos"])]
    if f["redes"]:
        vista = vista[vista["red_vial"].isin(f["redes"])]
    if f["sexos"]:
        vista = vista[vista["sexo"].isin(f["sexos"])]
    if f["edad"] != (0, 100):
        en_rango = vista["edad"].between(*f["edad"])
        vista = vista[en_rango | (vista["edad"].isna() & f["incluir_sin_edad"])]
    if con_grupos and f["grupos"]:
        vista = vista[vista["grupo"].isin(f["grupos"])]
    return vista


# ════════════════════════════════════════════════════════════════════════════
# 3. INDICADORES
# ════════════════════════════════════════════════════════════════════════════
def participacion(datos) -> pd.DataFrame:
    tabla = datos["grupo"].value_counts().reindex(GRUPOS, fill_value=0).rename("fallecidos").to_frame()
    tabla["porcentaje"] = tabla["fallecidos"] / max(len(datos), 1) * 100
    return tabla.rename_axis("grupo").reset_index()


def por_departamento(datos) -> pd.DataFrame:
    tabla = pd.crosstab(datos["departamento"], datos["grupo"]).reindex(columns=GRUPOS, fill_value=0)
    tabla["total"] = tabla.sum(axis=1)
    tabla["vulnerables"] = tabla[VULNERABLES].sum(axis=1)
    tabla["pct_vulnerables"] = tabla["vulnerables"] / tabla["total"].replace(0, np.nan) * 100
    return tabla.sort_values("pct_vulnerables", ascending=False)


def licencia_motociclistas(datos) -> pd.Series:
    conductores = datos[datos["grupo"].eq(MOTOCICLISTAS) & datos["TIPO PERSONA"].eq("CONDUCTOR")]
    orden = ["Sin licencia", "Vigente", "Vencida", "Retenida, cancelada u otra"]
    return (conductores["licencia"].dropna().value_counts(normalize=True) * 100).reindex(orden, fill_value=0)


def perfil_por_grupo(datos) -> pd.DataFrame:
    perfil = datos.groupby("grupo", observed=False).agg(
        fallecidos=("grupo", "size"), edad_mediana=("edad", "median"), de_noche=("noche", "mean"),
        hombres=("sexo", lambda s: (s == "Hombre").sum() / max(s.notna().sum(), 1)))
    perfil["porcentaje"] = perfil["fallecidos"] / max(len(datos), 1) * 100
    perfil[["de_noche", "hombres"]] *= 100
    return perfil.reindex(GRUPOS)[["fallecidos", "porcentaje", "edad_mediana", "de_noche", "hombres"]]


# ════════════════════════════════════════════════════════════════════════════
# 4. GRÁFICOS CON SEABORN (cada función recibe los datos y los parámetros elegidos)
# ════════════════════════════════════════════════════════════════════════════
def _encabezado(fig, titulo, subtitulo=None, y_titulo=0.975, y_sub=0.905):
    fig.text(0.012, y_titulo, titulo, ha="left", va="top", fontsize=13.5, fontweight="bold", color=TINTA)
    if subtitulo:
        fig.text(0.012, y_sub, subtitulo, ha="left", va="top", fontsize=9.5, color=TINTA_2)
    fig.text(0.988, 0.008, FUENTE, ha="right", va="bottom", fontsize=6.5, color=TENUE)


def _limpiar(ax, eje_y=True):
    sns.despine(ax=ax, left=eje_y, bottom=not eje_y)
    ax.tick_params(length=0)


def _sin_datos(titulo, ancho=7.4, alto=4.5):
    fig, ax = plt.subplots(figsize=(ancho, alto))
    ax.axis("off")
    ax.text(.5, .5, "No hay datos suficientes con estos filtros", ha="center", va="center", color=TINTA_2, fontsize=11)
    _encabezado(fig, titulo)
    return fig


def _sombrear_noche(ax):
    ax.axvspan(-0.5, 5.5, color=SOMBRA, zorder=0, linewidth=0)
    ax.axvspan(17.5, 23.5, color=SOMBRA, zorder=0, linewidth=0)


def _presentes(datos, grupos=GRUPOS, minimo=1):
    return [g for g in grupos if datos["grupo"].eq(g).sum() >= minimo]


def g_participacion(datos):
    if datos.empty:
        return _sin_datos("Fallecidos por tipo de usuario")
    tabla = participacion(datos)
    tabla["etiqueta"] = tabla["grupo"].map(lambda g: envolver(g, 18))
    fig, ax = plt.subplots(figsize=(7.4, 4.5))
    sns.barplot(data=tabla, y="etiqueta", x="porcentaje", hue="grupo", hue_order=GRUPOS, palette=COLORES,
                legend=False, width=.62, saturation=1, ax=ax)
    for barra, (_, fila) in zip(ax.patches, tabla.iterrows()):
        ax.text(barra.get_width() + .8, barra.get_y() + barra.get_height() / 2,
                f"{pct(fila['porcentaje'])}  ({entero(fila['fallecidos'])})", va="center", fontsize=9.5)
    vul = datos["vulnerable"].mean() * 100
    ax.annotate("", xy=(-0.34, -0.45), xytext=(-0.34, 2.45), xycoords=("axes fraction", "data"),
                arrowprops=dict(arrowstyle="-", color=TINTA_2, linewidth=1.2))
    ax.text(-0.37, 1, f"Usuarios\nvulnerables\n{pct(vul)}",
            transform=transforms.blended_transform_factory(ax.transAxes, ax.transData),
            ha="right", va="center", fontsize=9, fontweight="bold")
    ax.set(xlabel="", ylabel="", xticks=[], xlim=(0, max(tabla["porcentaje"].max(), 1) * 1.32))
    ax.grid(False)
    _limpiar(ax, eje_y=False)
    _encabezado(fig, f"{vul:.0f} de cada 100 fallecidos son peatones, motociclistas o ciclistas",
                "Porcentaje y número de fallecidos por tipo de usuario de la vía")
    fig.subplots_adjust(left=.4, right=.97, top=.8, bottom=.07)
    return fig


def g_evolucion(datos, medida="Porcentaje"):
    if datos["anio"].nunique() < 2:
        return _sin_datos("Evolución por año: elige al menos dos años")
    if medida == "Porcentaje":
        tabla = pd.crosstab(datos["anio"], datos["grupo"], normalize="index") * 100
    else:
        tabla = pd.crosstab(datos["anio"], datos["grupo"])
    tabla = tabla.reindex(columns=GRUPOS, fill_value=0).reset_index().melt(
        id_vars="anio", var_name="grupo", value_name="valor")
    fig, ax = plt.subplots(figsize=(7.4, 4.5))
    sns.lineplot(data=tabla, x="anio", y="valor", hue="grupo", hue_order=GRUPOS, palette=COLORES, linewidth=2.2,
                 marker="o", markersize=8, markeredgecolor=SUPERFICIE, markeredgewidth=1.5, legend=False, ax=ax)
    ultimo = tabla["anio"].max()
    for _, fila in tabla[tabla["anio"] == ultimo].iterrows():
        texto = pct(fila["valor"], 0) if medida == "Porcentaje" else entero(fila["valor"])
        ax.annotate(f"{fila['grupo'].split()[0]} {texto}", (ultimo, fila["valor"]), xytext=(9, 0),
                    textcoords="offset points", va="center", fontsize=9)
    ax.set_xticks(sorted(tabla["anio"].unique()))
    ax.set_xlim(tabla["anio"].min() - .15, ultimo + .9)
    ax.set(xlabel="", ylim=(0, tabla["valor"].max() * 1.2))
    if medida == "Porcentaje":
        ax.set_ylabel("% de los fallecidos del año")
        ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
        subtitulo = "Porcentaje de cada grupo entre los fallecidos de cada año"
    else:
        ax.set_ylabel("Fallecidos registrados")
        subtitulo = "Totales registrados · ojo: la base tiene más subregistro en los años recientes"
    ax.grid(axis="x", visible=False)
    _limpiar(ax)
    _encabezado(fig, "Evolución por año", subtitulo)
    fig.subplots_adjust(left=.11, right=.97, top=.8, bottom=.09)
    return fig


def g_mapa_perfiles(datos, eje_x=MOTOCICLISTAS, eje_y=PEATONES, resaltar=(), minimo=1):
    titulo = "Cada departamento tiene su propio perfil de víctimas"
    deptos = por_departamento(datos)
    deptos = deptos[deptos["total"] >= minimo]
    if len(deptos) < 2:
        return _sin_datos(titulo, 11.5, 6.8)
    perfil = deptos[GRUPOS].div(deptos["total"], axis=0) * 100
    tabla = perfil.assign(total=deptos["total"], region=perfil.index.map(REGION)).rename_axis(
        "departamento").reset_index()
    nacional = participacion(datos).set_index("grupo")["porcentaje"]
    minimo_t, maximo_t, tamanos = tabla["total"].min(), tabla["total"].max(), (70, 1700)
    limite_x = min(100, tabla[eje_x].max() + 10)
    limite_y = min(100, tabla[eje_y].max() + 8)

    fig, ax = plt.subplots(figsize=(11.5, 6.8))
    ax.axvline(nacional[eje_x], color=EJE, linewidth=1, linestyle="--", zorder=1)
    ax.axhline(nacional[eje_y], color=EJE, linewidth=1, linestyle="--", zorder=1)
    sns.scatterplot(data=tabla, x=eje_x, y=eje_y, size="total", sizes=tamanos, size_norm=(minimo_t, maximo_t),
                    hue="region", hue_order=REGIONES, palette=COLORES_REGION, style="region", style_order=REGIONES,
                    markers=MARCAS_REGION, alpha=.72, edgecolor=SUPERFICIE, linewidth=1.3, legend=False, zorder=3, ax=ax)
    for _, fila in tabla.iterrows():
        area = tamanos[0] + (fila["total"] - minimo_t) / max(maximo_t - minimo_t, 1) * (tamanos[1] - tamanos[0])
        radio = np.sqrt(area) / 2
        destacado = fila["departamento"] in resaltar
        lado = POSICION_ETIQUETA.get(fila["departamento"], "der") if (eje_x, eje_y) == (MOTOCICLISTAS, PEATONES) else "der"
        desplazamiento = {"der": (radio + 3, 0), "izq": (-radio - 3, 0), "arriba": (0, radio + 3)}[lado]
        alineacion = {"der": ("left", "center"), "izq": ("right", "center"), "arriba": ("center", "bottom")}[lado]
        ax.annotate(fila["departamento"], (fila[eje_x], fila[eje_y]), xytext=desplazamiento, textcoords="offset points",
                    ha=alineacion[0], va=alineacion[1], fontsize=10 if destacado else 8.5,
                    fontweight="bold" if destacado else "normal", color=TINTA if destacado else TINTA_2, zorder=4)
        if destacado:
            ax.scatter(fila[eje_x], fila[eje_y], s=area * 1.6, facecolor="none", edgecolor=TINTA, linewidth=2, zorder=5)
    ax.set(xlabel=f"% de {eje_x.lower()} entre los fallecidos del departamento",
           ylabel=f"% de {eje_y.lower()} entre los fallecidos", xlim=(0, limite_x), ylim=(0, limite_y))
    ax.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.text(nacional[eje_x] + limite_x * .007, limite_y * .985, f"Promedio: {pct(nacional[eje_x], 0)}",
            fontsize=8, color=TENUE, va="top")
    ax.text(limite_x * .99, nacional[eje_y] + limite_y * .01, f"Promedio: {pct(nacional[eje_y], 0)}",
            fontsize=8, color=TENUE, ha="right", va="bottom")
    _limpiar(ax)
    ax.legend(handles=[Line2D([], [], marker=MARCAS_REGION[r], linestyle="", markersize=9,
                              markerfacecolor=COLORES_REGION[r], markeredgecolor=SUPERFICIE, alpha=.8, label=r)
                       for r in REGIONES], loc="upper left", bbox_to_anchor=(0, 1.1), ncols=3, handletextpad=.3)
    _encabezado(fig, titulo, "Cada figura es un departamento · color y forma: región natural predominante · "
                             "tamaño: número de fallecidos · líneas punteadas: promedio de la selección", y_sub=.915)
    fig.subplots_adjust(left=.07, right=.98, top=.8, bottom=.1)
    return fig


def g_perfiles_regionales(datos, grupos_perfil=5, metodo="ward"):
    titulo = "Los departamentos se agrupan en perfiles de víctimas"
    deptos = por_departamento(datos)
    deptos = deptos[deptos["total"] > 0]
    if len(deptos) < grupos_perfil + 1:
        return _sin_datos(titulo + " (se necesitan más departamentos)", 10.5, 9.8), pd.DataFrame()
    perfil = deptos[GRUPOS].div(deptos["total"], axis=0) * 100
    perfil.columns = [envolver(c, 12) for c in GRUPOS]
    colores_fila = pd.Series([COLORES_REGION.get(REGION.get(d), EJE) for d in perfil.index], index=perfil.index,
                             name="Región")
    alto = max(6.5, .36 * len(perfil) + 2.2)
    grilla = sns.clustermap(perfil, method=metodo, metric="euclidean", col_cluster=False, cmap=RAMPA_AZUL, vmin=0,
                            vmax=100, annot=True, fmt=".0f", annot_kws={"fontsize": 8.5}, linewidths=1,
                            linecolor=SUPERFICIE, row_colors=colores_fila, figsize=(10.5, alto),
                            dendrogram_ratio=(.13, .02), colors_ratio=.025, cbar_pos=None,
                            tree_kws={"linewidths": 1.1, "colors": TINTA_2})
    fig, ax = grilla.figure, grilla.ax_heatmap
    ax.set(xlabel="", ylabel="")
    ax.xaxis.tick_top()
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0, fontsize=9)
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=9.5)
    ax.tick_params(length=0)
    grilla.ax_row_colors.set_xticks([])

    orden = grilla.dendrogram_row.reordered_ind
    etiquetas = fcluster(grilla.dendrogram_row.linkage, grupos_perfil, criterion="maxclust")[orden]
    filas = perfil.iloc[orden]
    linea_t = transforms.offset_copy(ax.get_yaxis_transform(), fig=fig, x=104, units="points")
    texto_t = transforms.offset_copy(ax.get_yaxis_transform(), fig=fig, x=112, units="points")
    resumen, inicio, letras = [], 0, iter("ABCDEFGHIJ")
    for fin in range(1, len(etiquetas) + 1):
        if fin == len(etiquetas) or etiquetas[fin] != etiquetas[inicio]:
            bloque = filas.iloc[inicio:fin].mean()
            nombre = bloque.idxmax().replace("\n", " ")
            if bloque.max() < 50:
                nombre = f"Mixto, sobre todo\n{nombre.lower()}"
            letra = next(letras)
            ax.plot([1, 1], [inicio + .12, fin - .12], transform=linea_t, clip_on=False, color=TINTA_2, linewidth=1.6)
            ax.text(1, (inicio + fin) / 2, f"Perfil {letra}\n{nombre}\n{pct(bloque.max(), 0)} en promedio",
                    transform=texto_t, va="center", ha="left", fontsize=8.5, linespacing=1.3)
            if inicio > 0:
                ax.axhline(inicio, color=SUPERFICIE, linewidth=4)
            resumen.append({"Perfil": letra, "Predominan": nombre.replace("\n", " "),
                            "Departamentos": ", ".join(filas.index[inicio:fin])})
            inicio = fin
    fig.legend(handles=[Patch(color=COLORES_REGION[r], label=r) for r in REGIONES], loc="upper left",
               bbox_to_anchor=(.012, 1 - 0.95 / alto), ncols=3, handlelength=1, title="Región natural:",
               title_fontsize=8.5, alignment="left", frameon=False, fontsize=8.5)
    _encabezado(fig, titulo, f"Agrupamiento jerárquico ({metodo}) según el % de cada tipo de usuario entre los fallecidos",
                y_titulo=1 - .15 / alto, y_sub=1 - .5 / alto)
    fig.subplots_adjust(left=.02, right=.66, top=1 - 1.9 / alto, bottom=.02)
    return fig, pd.DataFrame(resumen)


def g_ranking(datos, top=12, medida="Número de fallecidos"):
    titulo = "Dónde mueren más usuarios vulnerables"
    deptos = por_departamento(datos)
    if deptos.empty or deptos["vulnerables"].sum() == 0:
        return _sin_datos(titulo)
    if medida == "Número de fallecidos":
        orden = deptos["vulnerables"].sort_values(ascending=False).head(top).index
        valores = deptos.loc[orden, VULNERABLES]
        subtitulo = f"Los {len(orden)} departamentos con más peatones, motociclistas y ciclistas fallecidos"
    else:
        orden = deptos["pct_vulnerables"].sort_values(ascending=False).head(top).index
        valores = deptos.loc[orden, VULNERABLES].div(deptos.loc[orden, "total"], axis=0) * 100
        subtitulo = f"Los {len(orden)} departamentos donde más pesan los usuarios vulnerables (% de sus fallecidos)"
    largo = valores.reset_index().melt(id_vars="departamento", var_name="grupo", value_name="valor")
    largo["departamento"] = pd.Categorical(largo["departamento"], categories=list(orden))
    totales = valores.sum(axis=1)
    fig, ax = plt.subplots(figsize=(7.4, max(4.5, .32 * len(orden) + 1.6)))
    sns.histplot(data=largo, y="departamento", weights="valor", hue="grupo", hue_order=VULNERABLES[::-1],
                 palette=COLORES, multiple="stack", discrete=True, shrink=.64, alpha=1, edgecolor=SUPERFICIE,
                 linewidth=1, legend=False, ax=ax)
    for y, total in enumerate(totales):
        texto = entero(total) if medida == "Número de fallecidos" else pct(total, 0)
        ax.text(total + totales.max() * .01, y, texto, va="center", fontsize=8.5)
    ax.set(xlabel="", ylabel="", xticks=[], xlim=(0, totales.max() * 1.12))
    ax.grid(False)
    ax.legend(handles=[Patch(color=COLORES[g], label=g) for g in VULNERABLES], loc="upper left",
              bbox_to_anchor=(0, 1.12), ncols=3, handlelength=1, fontsize=8.5)
    _limpiar(ax, eje_y=False)
    alto = fig.get_figheight()
    _encabezado(fig, titulo, subtitulo, y_titulo=1 - .1 / alto, y_sub=1 - .45 / alto)
    fig.subplots_adjust(left=.19, right=.97, top=1 - 1.15 / alto, bottom=.25 / alto)
    return fig


def g_calor_por_grupo(datos, medida="% del grupo"):
    titulo = "Cada grupo tiene su propio horario de riesgo"
    presentes = _presentes(datos, minimo=20)
    if not presentes:
        return _sin_datos(titulo, 11.5, 6.5)
    conteo = (datos[datos["grupo"].isin(presentes)].groupby(["grupo", "dia", "hora"], observed=False)
              .size().rename("n").reset_index())
    conteo = conteo[conteo["grupo"].isin(presentes)].assign(grupo=lambda t: t["grupo"].astype(str))
    conteo["valor"] = (conteo["n"] / conteo.groupby("grupo")["n"].transform("sum") * 100
                       if medida == "% del grupo" else conteo["n"])
    vmax = max(conteo["valor"].quantile(.995), 1e-9)
    columnas = 2 if len(presentes) > 1 else 1

    def calor(data, **_):
        ax = plt.gca()
        matriz = (data.pivot_table(index="dia", columns="hora", values="valor", observed=False)
                  .reindex(index=DIAS, columns=range(24)).fillna(0))
        sns.heatmap(matriz, ax=ax, cmap=RAMPA_AZUL, vmin=0, vmax=vmax, cbar=False, linewidths=.5, linecolor=SUPERFICIE)
        fila, columna = np.unravel_index(np.argmax(matriz.to_numpy()), matriz.shape)
        ax.add_patch(Rectangle((columna, fila), 1, 1, fill=False, edgecolor=TINTA, linewidth=1.8))

    grilla = sns.FacetGrid(conteo, col="grupo", col_order=presentes, col_wrap=columnas, height=2.45, aspect=2.15)
    grilla.map_dataframe(calor)
    for i, (ax, grupo) in enumerate(zip(grilla.axes.flat, presentes)):
        ax.set_title("")
        ax.text(0, 1.04, "■", transform=ax.transAxes, color=COLORES[grupo], fontsize=12, va="bottom")
        ax.text(.05, 1.04, grupo, transform=ax.transAxes, fontsize=10.5, fontweight="bold", va="bottom")
        ax.set_yticks([d + .5 for d in range(7)], DIAS_CORTOS, rotation=0)
        ax.set_xticks([h + .5 for h in range(0, 24, 3)], [f"{h:02d}h" for h in range(0, 24, 3)], rotation=0)
        ax.set(xlabel="", ylabel="")
        ax.tick_params(length=0, labelleft=i % columnas == 0, labelbottom=i >= len(presentes) - columnas)
        casos = int(datos["grupo"].eq(grupo).sum())
        if casos < 500:
            ax.text(1, 1.04, f"{entero(casos)} casos: patrón menos estable", transform=ax.transAxes, ha="right",
                    va="bottom", fontsize=8.5, color=TENUE, fontstyle="italic")
    fig = grilla.figure
    fig.set_size_inches(11.5, 2.75 * int(np.ceil(len(presentes) / columnas)) + 1.4)
    fig.subplots_adjust(left=.05, right=.9, top=1 - 1.15 / fig.get_figheight(), bottom=.35 / fig.get_figheight(),
                        hspace=.35, wspace=.06)
    barra = fig.add_axes([.92, .2, .012, .55])
    formato = (lambda v, _: f"{v:.1f} %".replace(".", ",")) if medida == "% del grupo" else (lambda v, _: f"{v:.0f}")
    fig.colorbar(ScalarMappable(norm=Normalize(0, vmax), cmap=RAMPA_AZUL), cax=barra,
                 format=FuncFormatter(formato)).outline.set_visible(False)
    barra.tick_params(length=0, labelsize=8)
    barra.set_title("% del\ngrupo" if medida == "% del grupo" else "Fallecidos", fontsize=8, color=TINTA_2, loc="left")
    _encabezado(fig, titulo, f"{medida} según día y hora · recuadro: franja más alta de cada grupo",
                y_titulo=1 - .12 / fig.get_figheight(), y_sub=1 - .5 / fig.get_figheight())
    return fig


def g_horas(datos, separar_dias=False):
    titulo = "A qué hora mueren"
    presentes = _presentes(datos, minimo=20)
    if not presentes:
        return _sin_datos(titulo)
    base = datos[datos["grupo"].isin(presentes)].dropna(subset=["hora"]).assign(grupo=lambda t: t["grupo"].astype(str))
    claves = ["grupo", "tipo_dia"] if separar_dias else ["grupo"]
    tabla = (base.groupby(claves + ["hora"]).size().unstack("hora").reindex(columns=range(24)).fillna(0)
             .stack().rename("n").reset_index())  # horas sin casos = 0, así no quedan huecos en las líneas
    tabla["porcentaje"] = tabla["n"] / tabla.groupby(claves)["n"].transform("sum") * 100
    if separar_dias:
        grilla = sns.relplot(data=tabla, kind="line", x="hora", y="porcentaje", hue="grupo", hue_order=presentes,
                             palette=COLORES, col="tipo_dia", col_order=["Lunes a viernes", "Fin de semana"],
                             linewidth=2, height=3.8, aspect=1.25, legend=False)
        for ax, nombre in zip(grilla.axes.flat, ["Lunes a viernes", "Fin de semana"]):
            _sombrear_noche(ax)
            ax.set_title("")
            ax.text(0, 1.03, nombre, transform=ax.transAxes, fontsize=10.5, fontweight="bold", va="bottom")
            ax.set_xticks(range(0, 24, 3), [f"{h:02d}h" for h in range(0, 24, 3)])
            ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
            ax.set(xlabel="Hora del día", xlim=(-0.5, 23.5), ylim=(0, None))
            ax.tick_params(length=0)
        grilla.axes.flat[0].set_ylabel("% de los fallecidos del grupo")
        fig = grilla.figure
        fig.set_size_inches(11.5, 5)
        fig.legend(handles=[Line2D([], [], color=COLORES[g], linewidth=2.5, label=g) for g in presentes],
                   loc="upper left", bbox_to_anchor=(.01, .86), ncols=4, frameon=False)
        _encabezado(fig, titulo, "% de los fallecidos de cada grupo según la hora · sombreado: noche", y_sub=.92)
        fig.subplots_adjust(left=.07, right=.98, top=.73, bottom=.12, wspace=.08)
        return fig
    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    _sombrear_noche(ax)
    sns.lineplot(data=tabla, x="hora", y="porcentaje", hue="grupo", hue_order=presentes, palette=COLORES,
                 linewidth=2, ax=ax)
    ax.set(xlabel="Hora del día", ylabel="% de los fallecidos del grupo", xlim=(-0.5, 23.5), ylim=(0, None))
    ax.set_xticks(range(0, 24, 3), [f"{h:02d}h" for h in range(0, 24, 3)])
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.grid(axis="x", visible=False)
    sns.move_legend(ax, "upper left", bbox_to_anchor=(0, 1.13), ncols=4, title=None, handlelength=1.4, fontsize=8.5)
    _limpiar(ax)
    noche = base.groupby("grupo")["noche"].mean() * 100
    _encabezado(fig, titulo, "De noche (sombreado): " + ", ".join(f"{CORTOS[g]} {pct(noche[g], 0)}" for g in presentes))
    fig.subplots_adjust(left=.07, right=.98, top=.74, bottom=.12)
    return fig


def g_densidad_hora_edad(datos, suavizado=.85, niveles=8):
    titulo = "A qué hora y a qué edad mueren"
    presentes = _presentes(datos, VULNERABLES, minimo=40)
    if not presentes:
        return _sin_datos(titulo + " (se necesitan más casos)", 11.5, 5)
    vul = datos[datos["grupo"].isin(presentes)].dropna(subset=["edad", "hora"]).assign(
        grupo=lambda t: t["grupo"].astype(str))
    grilla = sns.displot(data=vul, x="hora", y="edad", col="grupo", col_order=presentes, hue="grupo",
                         hue_order=presentes, palette=COLORES, kind="kde", fill=True, levels=niveles, thresh=.08,
                         bw_adjust=suavizado, clip=((0, 23), (0, 100)), common_norm=False, legend=False,
                         height=3.8, aspect=1.0)
    for ax, grupo in zip(grilla.axes.flat, presentes):
        ax.set_title("")
        ax.text(0, 1.03, grupo, transform=ax.transAxes, fontsize=10.5, fontweight="bold", va="bottom")
        _sombrear_noche(ax)
        mediana = vul.loc[vul["grupo"] == grupo, "edad"].median()
        ax.axhline(mediana, color=TINTA, linewidth=1, linestyle=":")
        ax.text(22.8, mediana + 1.5, f"mediana {mediana:.0f}", ha="right", fontsize=8)
        ax.set_xticks([0, 6, 12, 18, 23], ["00h", "06h", "12h", "18h", "23h"])
        ax.set(xlim=(-0.5, 23.5), ylim=(0, 100), xlabel="Hora del día")
        ax.tick_params(length=0)
    grilla.axes.flat[0].set_ylabel("Edad (años)")
    sns.despine(fig=grilla.figure, left=True)
    fig = grilla.figure
    fig.set_size_inches(min(11.5, 3.9 * len(presentes) + .6), 5.2)
    _encabezado(fig, titulo, "Densidad de fallecidos por hora y edad · más oscuro, más casos", y_sub=.9)
    fig.subplots_adjust(left=.07, right=.98, top=.76, bottom=.12, wspace=.08)
    return fig


def g_edades(datos, tipo="Pirámide", tramo=5):
    presentes = _presentes(datos, minimo=10)
    base = datos[datos["grupo"].isin(presentes)].dropna(subset=["edad"])
    if base.empty:
        return _sin_datos("Edad de los fallecidos")
    base = base.assign(grupo=base["grupo"].astype(str))
    if tipo == "Pirámide":
        base = base.dropna(subset=["sexo"]).assign(edad_t=lambda t: t["edad"].clip(upper=89))
        base["peso"] = np.where(base["sexo"] == "Hombre", -100 / len(base), 100 / len(base))
        fig, ax = plt.subplots(figsize=(7.4, 5.4))
        for sexo in ("Hombre", "Mujer"):
            sns.histplot(data=base[base["sexo"] == sexo], y="edad_t", weights="peso", hue="grupo", hue_order=presentes,
                         palette=COLORES, multiple="stack", binwidth=tramo, binrange=(0, 90), alpha=1,
                         edgecolor=SUPERFICIE, linewidth=.8, legend=False, ax=ax)
        limite = np.ceil(max(abs(x) for x in ax.get_xlim()))
        ax.set_xlim(-limite, limite)
        ax.axvline(0, color=TINTA_2, linewidth=1)
        ax.xaxis.set_major_locator(MultipleLocator(max(1, round(limite / 5))))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):.0f} %"))
        ax.set(xlabel="% de los fallecidos seleccionados", ylabel="Edad (años)", ylim=(0, 90))
        hombres = (base["sexo"] == "Hombre").mean() * 100
        ax.text(-limite * .97, 87, f"Hombres · {pct(hombres, 0)}", fontsize=10, fontweight="bold", va="top")
        ax.text(limite * .97, 87, f"Mujeres · {pct(100 - hombres, 0)}", fontsize=10, fontweight="bold", va="top", ha="right")
        ax.grid(axis="y", visible=False)
        ax.legend(handles=[Patch(color=COLORES[g], label=g) for g in presentes], loc="upper left",
                  bbox_to_anchor=(0, 1.1), ncols=4, handlelength=1, fontsize=8.5)
        _limpiar(ax)
        _encabezado(fig, "Pirámide de edades", f"Tramos de {tramo} años · cada barra suma los grupos elegidos", y_sub=.92)
        fig.subplots_adjust(left=.1, right=.97, top=.82, bottom=.1)
        return fig
    if tipo == "Crestas":
        with sns.axes_style("white", rc={"axes.facecolor": (0, 0, 0, 0), "figure.facecolor": SUPERFICIE}):
            grilla = sns.FacetGrid(base, row="grupo", row_order=presentes, hue="grupo", hue_order=presentes,
                                   palette=COLORES, aspect=5.2, height=1.15)
            grilla.map(sns.kdeplot, "edad", bw_adjust=.7, clip=(0, 100), fill=True, alpha=.88, linewidth=0)
            grilla.map(sns.kdeplot, "edad", bw_adjust=.7, clip=(0, 100), color=SUPERFICIE, linewidth=1.8)
            grilla.refline(y=0, linewidth=1, linestyle="-", color=EJE, clip_on=False)

            def rotular(x, color, label):
                ax = plt.gca()
                mediana = x.median()
                ax.text(0, .32, label, fontweight="bold", fontsize=10, ha="left", va="center", transform=ax.transAxes)
                ax.axvline(mediana, ymax=.55, color=TINTA, linewidth=1.2)
                ax.text(mediana + 1, ax.get_ylim()[1] * .5, f"mediana {mediana:.0f}", fontsize=8.5, va="bottom")

            grilla.map(rotular, "edad")
            grilla.set_titles("")
            grilla.set(yticks=[], ylabel="", xlim=(0, 100), xlabel="Edad (años)")
            grilla.despine(bottom=True, left=True)
            fig = grilla.figure
            fig.set_size_inches(7.4, 5.4)
            fig.subplots_adjust(hspace=-.35, top=.8, bottom=.11, left=.03, right=.97)
        _encabezado(fig, "Distribución de la edad (crestas)", "Densidad de la edad de los fallecidos de cada grupo", y_sub=.92)
        return fig
    fig, ax = plt.subplots(figsize=(7.4, 5.4))
    etiquetas = {g: envolver(g, 18) for g in presentes}
    base = base.assign(etiqueta=base["grupo"].map(etiquetas))
    orden = [etiquetas[g] for g in presentes]
    paleta = {etiquetas[g]: COLORES[g] for g in presentes}
    if tipo == "Violín":
        sns.violinplot(data=base, x="etiqueta", y="edad", order=orden, hue="etiqueta", hue_order=orden, palette=paleta,
                       legend=False, inner="quart", cut=0, linewidth=1, saturation=1, density_norm="width", ax=ax)
    else:
        sns.boxenplot(data=base, x="etiqueta", y="edad", order=orden, hue="etiqueta", hue_order=orden, palette=paleta,
                      legend=False, saturation=1, linewidth=.8, ax=ax)
    ax.set(xlabel="", ylabel="Edad (años)", ylim=(0, 105))
    ax.grid(axis="x", visible=False)
    _limpiar(ax)
    _encabezado(fig, f"Edad de los fallecidos ({tipo.lower()})", "Comparación de la distribución de edad entre grupos")
    fig.subplots_adjust(left=.1, right=.97, top=.84, bottom=.13)
    return fig


def g_clase(datos, normalizar="Por grupo"):
    titulo = "Cada grupo muere en un tipo de siniestro distinto"
    presentes = _presentes(datos)
    if not presentes:
        return _sin_datos(titulo)
    principales = datos["clase"].value_counts().head(6).index
    clase = datos["clase"].where(datos["clase"].isin(principales), "Otros")
    if normalizar == "Por grupo":
        tabla = pd.crosstab(clase, datos["grupo"], normalize="columns") * 100
        subtitulo, formato = "% de los fallecidos de cada grupo (cada columna suma 100)", ".0f"
    else:
        tabla = pd.crosstab(clase, datos["grupo"])
        subtitulo, formato = "Número de fallecidos en cada combinación", ".0f"
    filas = list(principales) + (["Otros"] if "Otros" in tabla.index else [])
    tabla = tabla.reindex(index=filas, columns=presentes, fill_value=0)
    tabla.columns = [envolver(c, 13) for c in presentes]
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    sns.heatmap(tabla, ax=ax, cmap=RAMPA_AZUL, vmin=0, vmax=100 if normalizar == "Por grupo" else None, annot=True,
                fmt=formato, annot_kws={"fontsize": 9.5}, linewidths=1.2, linecolor=SUPERFICIE, cbar=False)
    ax.set(xlabel="", ylabel="")
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0, fontsize=8.5)
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    _encabezado(fig, titulo, subtitulo)
    fig.subplots_adjust(left=.24, right=.98, top=.75, bottom=.04)
    return fig


def g_licencia(datos):
    valores = licencia_motociclistas(datos)
    base = int(datos[datos["grupo"].eq(MOTOCICLISTAS) & datos["TIPO PERSONA"].eq("CONDUCTOR")]["licencia"].notna().sum())
    if base == 0:
        return _sin_datos("Licencia de los motociclistas: no hay casos con estos filtros")
    tabla = valores.rename("porcentaje").rename_axis("estado").reset_index()
    tabla["resalta"] = np.where(tabla["estado"] == "Sin licencia", "sí", "no")
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    sns.barplot(data=tabla, y="estado", x="porcentaje", hue="resalta", hue_order=["sí", "no"],
                palette={"sí": COLORES[MOTOCICLISTAS], "no": "#b7d3f6"}, legend=False, width=.6, saturation=1, ax=ax)
    for barra in ax.patches:
        if np.isfinite(barra.get_width()):
            ax.text(barra.get_width() + 1, barra.get_y() + barra.get_height() / 2, pct(barra.get_width()),
                    va="center", fontsize=10)
    ax.set(xlabel="", ylabel="", xticks=[], xlim=(0, max(tabla["porcentaje"].max() * 1.2, 10)))
    ax.grid(False)
    _limpiar(ax, eje_y=False)
    _encabezado(fig, f"{valores['Sin licencia']:.0f} de cada 100 motociclistas fallecidos no tenía licencia",
                f"Estado de la licencia de quienes conducían la moto · {entero(base)} casos con dato conocido")
    fig.subplots_adjust(left=.3, right=.97, top=.8, bottom=.06)
    return fig


def g_comparar_grupos(datos, departamentos):
    titulo = "Quién muere en cada departamento"
    if not departamentos:
        return _sin_datos(titulo)
    filas = []
    for depto in departamentos:
        sub = datos[datos["departamento"] == depto]
        filas.append(participacion(sub).assign(ambito=f"{depto} ({entero(len(sub))})"))
    filas.append(participacion(datos).assign(ambito=f"Selección total ({entero(len(datos))})"))
    tabla = pd.concat(filas)
    tabla["etiqueta"] = tabla["grupo"].map(lambda g: envolver(g, 16))
    ambitos = list(tabla["ambito"].unique())
    paleta = dict(zip(ambitos, TONOS_COMPARACION[:len(ambitos) - 1] + ["#2a78d6"]))
    fig, ax = plt.subplots(figsize=(11.5, 5))
    sns.barplot(data=tabla, x="etiqueta", y="porcentaje", hue="ambito", hue_order=ambitos, palette=paleta,
                saturation=1, width=.8, edgecolor=SUPERFICIE, linewidth=1, ax=ax)
    for contenedor in ax.containers:
        ax.bar_label(contenedor, labels=[f"{v:.0f}" for v in contenedor.datavalues], padding=2, fontsize=8)
    ax.set(xlabel="", ylabel="% de los fallecidos", ylim=(0, tabla["porcentaje"].max() * 1.15))
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.grid(axis="x", visible=False)
    sns.move_legend(ax, "upper left", bbox_to_anchor=(0, 1.14), ncols=len(ambitos), title=None, fontsize=8.5)
    _limpiar(ax)
    _encabezado(fig, titulo, "% de los fallecidos de cada ámbito por tipo de usuario · azul: total de la selección")
    fig.subplots_adjust(left=.07, right=.98, top=.75, bottom=.12)
    return fig


def g_comparar_horas(datos, departamentos):
    titulo = "A qué hora mueren los usuarios vulnerables en cada departamento"
    vul = datos[datos["vulnerable"]].dropna(subset=["hora"])
    if not departamentos or vul.empty:
        return _sin_datos(titulo)
    series = []
    for depto in departamentos:
        sub = vul[vul["departamento"] == depto]
        if len(sub):
            series.append(sub["hora"].value_counts(normalize=True).reindex(range(24), fill_value=0).rename(depto))
    series.append(vul["hora"].value_counts(normalize=True).reindex(range(24), fill_value=0).rename("Selección total"))
    tabla = pd.concat(series, axis=1).mul(100).rename_axis("hora").reset_index().melt(
        id_vars="hora", var_name="ambito", value_name="porcentaje")
    ambitos = list(tabla["ambito"].unique())
    paleta = dict(zip(ambitos, TONOS_COMPARACION[:len(ambitos) - 1] + ["#2a78d6"]))
    fig, ax = plt.subplots(figsize=(11.5, 4.8))
    _sombrear_noche(ax)
    sns.lineplot(data=tabla, x="hora", y="porcentaje", hue="ambito", hue_order=ambitos, palette=paleta,
                 style="ambito", style_order=ambitos, linewidth=2, ax=ax)
    ax.set(xlabel="Hora del día", ylabel="% de los fallecidos vulnerables", xlim=(-0.5, 23.5), ylim=(0, None))
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}h" for h in range(0, 24, 2)])
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.grid(axis="x", visible=False)
    sns.move_legend(ax, "upper left", bbox_to_anchor=(0, 1.14), ncols=len(ambitos), title=None, fontsize=8.5)
    _limpiar(ax)
    _encabezado(fig, titulo, "% de los usuarios vulnerables fallecidos según la hora · sombreado: noche")
    fig.subplots_adjust(left=.07, right=.98, top=.74, bottom=.12)
    return fig


def a_png(fig, dpi=150) -> bytes:
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=dpi)
    plt.close(fig)
    return buffer.getvalue()


# ════════════════════════════════════════════════════════════════════════════
# 5. APLICATIVO INTERACTIVO
# ════════════════════════════════════════════════════════════════════════════
DESCRIPCION_COLUMNAS = {
    "anio": "Año del siniestro", "MES": "Mes", "dia": "Día de la semana (ordenado de lunes a domingo)",
    "tipo_dia": "Lunes a viernes o fin de semana", "hora": "Hora del siniestro (0 a 23)",
    "noche": "Verdadero si ocurrió entre 18:00 y 05:59", "departamento": "Departamento (25)",
    "region": "Región natural predominante del departamento", "PROVINCIA": "Provincia", "DISTRITO": "Distrito",
    "grupo": "Motociclistas, peatones, ciclistas u ocupantes (creado por nosotros)",
    "vulnerable": "Verdadero si es peatón, motociclista o ciclista", "TIPO PERSONA": "Conductor, pasajero o peatón",
    "VEHÍCULO": "Vehículo en el que iba la persona", "edad": "Edad en años (vacía si no se registró)",
    "sexo": "Hombre o mujer", "clase": "Clase de siniestro (choque, atropello, despiste...)",
    "TIPO DE VÍA": "Tipo de vía según el registro", "red_vial": "Nacional, departamental, provincial o urbana",
    "licencia": "Estado de la licencia del conductor",
}


def mostrar_arquitectura(st, todos: pd.DataFrame, ancho: dict):
    """Sección «Arquitectura y actualización»: cómo está construido, cómo son los datos y cómo se actualizan."""
    st.markdown("### Arquitectura")
    diagrama = CARPETA / "docs" / "arquitectura.png"
    if diagrama.exists():
        st.image(str(diagrama), **ancho)
    st.markdown("""
- **Fuente:** el Excel de personas del ONSV-MTC se guarda en `datos/fuente/` dentro del repositorio de **GitHub**.
- **Proceso automático:** cada vez que llega un Excel nuevo (o una vez por semana), **GitHub Actions** ejecuta
  `scripts/actualizar_datos.py`: limpia, clasifica y guarda `datos/fallecidos_limpio.csv` y `datos/metadata.json`.
- **Aplicativo:** **Streamlit Community Cloud** detecta el cambio en GitHub y vuelve a publicar solo. El aplicativo
  lee el CSV con **pandas**, aplica los filtros y dibuja con **Seaborn** (sobre **Matplotlib**).
- **Público:** cualquier persona entra desde el navegador o el celular con el enlace, sin instalar nada.
- **Google Colab:** el cuaderno «desde cero» lee los mismos datos del repositorio para enseñar paso a paso.
""")

    st.markdown("### Última actualización de los datos")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Actualizado", METADATA.get("actualizado", "sin registro")[:16].replace("T", " "))
    c2.metric("Filas en el Excel", entero(METADATA["filas_fuente"]) if "filas_fuente" in METADATA else "—")
    c3.metric("Fallecidos analizados", entero(len(todos)))
    c4.metric("Actualizado por", METADATA.get("generado_por", "—"))
    detalles = [f"Archivo fuente: `{METADATA.get('archivo_fuente', '—')}`",
                f"Años: {', '.join(map(str, ANIOS))} (excluidos: {', '.join(map(str, CONFIG.get('anios_excluidos', []))) or 'ninguno'})"]
    if METADATA.get("repositorio") and METADATA.get("commit"):
        url = f"https://github.com/{METADATA['repositorio']}"
        detalles.append(f"Repositorio: [{METADATA['repositorio']}]({url}) · versión "
                        f"[{METADATA['commit'][:7]}]({url}/commit/{METADATA['commit']})")
    st.markdown(" · ".join(detalles))

    st.markdown("### Cómo se estructuran los datos")
    st.markdown("Seaborn trabaja con **datos en formato largo (tidy)**: **una fila por persona fallecida** y **una "
                "columna por variable**. Así basta con decirle qué columna va en cada eje (`x=`, `y=`) y cuál define "
                "el color (`hue=`); Seaborn cuenta, agrupa y dibuja solo.")
    a, b = st.columns([1.05, 1])
    with a:
        filas = []
        for columna in todos.columns:
            serie = todos[columna]
            ejemplo = serie.dropna().iloc[0] if serie.notna().any() else ""
            tipo = ("categoría" if isinstance(serie.dtype, pd.CategoricalDtype) else
                    "verdadero/falso" if serie.dtype == bool else
                    "número" if pd.api.types.is_numeric_dtype(serie) else "texto")
            filas.append({"Columna": columna, "Tipo": tipo, "Ejemplo": str(ejemplo),
                          "Vacíos": f"{serie.isna().mean() * 100:.0f} %",
                          "Qué significa": DESCRIPCION_COLUMNAS.get(columna, "")})
        st.dataframe(pd.DataFrame(filas), hide_index=True, height=420, **ancho)
    with b:
        st.markdown("**Así se ven las primeras filas**")
        st.dataframe(todos[["anio", "dia", "hora", "departamento", "grupo", "edad", "sexo"]].head(8),
                     hide_index=True, **ancho)
        st.markdown("**Del Excel al gráfico**")
        st.code('''crudo = leer_crudo("datos/fuente/BBDD_ONSV....xlsx")  # 25 mil personas, 32 columnas
datos = cargar_datos(crudo)       # solo fallecidos 2021-2024 + columnas nuevas
sns.countplot(data=datos, y="grupo", hue="sexo")''', language="python")

    st.markdown("### Cómo se actualiza")
    st.markdown("""
1. El ONSV publica una base nueva → se sube el Excel a `datos/fuente/` en GitHub (**Add file → Upload files**),
   o GitHub Actions la descarga sola si se configuró la variable `DATOS_URL`.
2. GitHub Actions corre `scripts/actualizar_datos.py` → genera el CSV limpio y la ficha `metadata.json` y los guarda
   en el repositorio (commit automático).
3. Otro flujo de GitHub Actions **prueba** que el aplicativo abra sin errores en cada cambio.
4. Streamlit Community Cloud ve el commit nuevo y **vuelve a publicar el aplicativo** con los datos nuevos.
Nadie tiene que tocar el código: solo subir el archivo.
""")


SECCIONES = ["Inicio", "Dónde", "Perfiles regionales", "Cuándo", "Quiénes",
             "Cómo", "Comparar departamentos", "Arquitectura y actualización", "Datos", "Acerca de"]


def app():
    import streamlit as st

    try:  # Streamlit 1.48+ usa width="stretch"; versiones anteriores, use_container_width
        version = tuple(int(x) for x in st.__version__.split(".")[:2])
    except ValueError:
        version = (1, 0)
    ANCHO = {"width": "stretch"} if version >= (1, 48) else {"use_container_width": True}

    st.set_page_config(page_title="Usuarios vulnerables de la vía · Perú", layout="wide")
    if int(pd.__version__.split(".")[0]) >= 3:
        st.warning(f"Estás usando pandas {pd.__version__}. Seaborn 0.13 mezcla colores y paneles con las categorías "
                   "de pandas 3: instala las versiones de requirements.txt (pandas < 3).")
    st.markdown("""<style>
      .block-container {padding-top: 3.2rem; max-width: 1280px;}
      [data-testid="stMetric"] {background:#fcfcfb; border:1px solid rgba(11,11,11,.10); border-radius:10px; padding:12px 14px;}
      [data-testid="stMetricValue"] {font-size:1.55rem;}
      [data-baseweb="tag"], [data-tag] {background-color:#256abf !important;}
      .nota {color:#52514e; font-size:.92rem;}
    </style>""", unsafe_allow_html=True)

    @st.cache_data(show_spinner="Leyendo la base del ONSV...")
    def leer(ruta: str, modificado: float):
        return cargar_datos(Path(ruta))

    @st.cache_data(show_spinner="Leyendo el archivo subido...")
    def leer_subido(contenido: bytes):
        return cargar_datos(BytesIO(contenido))

    @st.cache_data(show_spinner="Leyendo los datos limpios...")
    def leer_csv(ruta: str, modificado: float):
        return leer_limpio(ruta)

    excel = buscar_excel()
    if ARCHIVO_LIMPIO.exists():
        todos = leer_csv(str(ARCHIVO_LIMPIO), ARCHIVO_LIMPIO.stat().st_mtime)
    elif excel is not None:
        todos = leer(str(excel), excel.stat().st_mtime)
    else:
        st.title("Usuarios vulnerables de la vía en el Perú")
        st.info("No encontré el Excel del ONSV junto al aplicativo. Súbelo aquí "
                "(BBDD_ONSV_-_PERSONAS_2021-2025_preliminar.xlsx).")
        subido = st.file_uploader("Base de personas del ONSV", type=["xlsx"])
        if subido is None:
            st.stop()
        todos = leer_subido(subido.getvalue())

    # ── Barra lateral: navegación y filtros globales ─────────────────────────
    with st.sidebar:
        st.markdown("## Usuarios vulnerables de la vía")
        seccion = st.radio("Sección", SECCIONES, label_visibility="collapsed")
        st.divider()
        st.markdown("### Filtros")
        if st.button("Restablecer filtros", **ANCHO):
            for clave in [k for k in st.session_state if k.startswith("f_")]:
                del st.session_state[clave]
            st.rerun()
        anios = st.multiselect("Años", ANIOS, default=ANIOS, key="f_anios") or ANIOS
        regiones = st.multiselect("Región natural", REGIONES, key="f_regiones", placeholder="Todas")
        opciones_depto = sorted(todos.loc[todos["region"].isin(regiones) if regiones else slice(None), "departamento"].unique())
        departamentos = st.multiselect("Departamento", opciones_depto, key="f_deptos", placeholder="Todos")
        grupos = st.multiselect("Tipo de usuario", GRUPOS, default=GRUPOS, key="f_grupos",
                                help="Las vistas que comparan departamentos usan siempre los cuatro grupos.") or GRUPOS
        redes = st.multiselect("Tipo de vía", list(dict.fromkeys(REDES.values())), key="f_redes", placeholder="Todas")
        sexos = st.multiselect("Sexo", ["Hombre", "Mujer"], key="f_sexos", placeholder="Ambos")
        edad = st.slider("Edad", 0, 100, (0, 100), key="f_edad")
        sin_edad = st.checkbox("Incluir personas sin edad registrada", value=True, key="f_sin_edad",
                               disabled=edad == (0, 100))
        st.caption("2025 no se incluye: la base recoge solo una parte de ese año.")

    filtros = {"anios": anios, "regiones": regiones, "departamentos": departamentos, "grupos": grupos,
               "redes": redes, "sexos": sexos, "edad": edad, "incluir_sin_edad": sin_edad}
    clave = tuple((k, tuple(v) if isinstance(v, (list, tuple)) else v) for k, v in filtros.items())
    datos = aplicar_filtros(todos, filtros)
    datos_todos_grupos = aplicar_filtros(todos, filtros, con_grupos=False)

    @st.cache_data(show_spinner="Dibujando con Seaborn...", max_entries=400)
    def imagen(nombre, clave_filtros, parametros, version):
        base = aplicar_filtros(todos, dict(clave_filtros))
        sin_grupo = aplicar_filtros(todos, dict(clave_filtros), con_grupos=False)
        p = dict(parametros)
        figuras = {
            "participacion": lambda: g_participacion(sin_grupo),
            "evolucion": lambda: g_evolucion(sin_grupo, **p),
            "mapa": lambda: g_mapa_perfiles(sin_grupo, **p),
            "ranking": lambda: g_ranking(sin_grupo, **p),
            "calor": lambda: g_calor_por_grupo(base, **p),
            "horas": lambda: g_horas(base, **p),
            "densidad": lambda: g_densidad_hora_edad(base, **p),
            "edades": lambda: g_edades(base, **p),
            "clase": lambda: g_clase(base, **p),
            "licencia": lambda: g_licencia(sin_grupo),
            "comparar_grupos": lambda: g_comparar_grupos(sin_grupo, **p),
            "comparar_horas": lambda: g_comparar_horas(sin_grupo, **p),
        }
        return a_png(figuras[nombre]())

    @st.cache_data(show_spinner="Agrupando departamentos...", max_entries=100)
    def imagen_perfiles(clave_filtros, k, metodo, version):
        figura, tabla = g_perfiles_regionales(aplicar_filtros(todos, dict(clave_filtros), con_grupos=False), k, metodo)
        return a_png(figura), tabla

    def mostrar_imagen(png):
        st.image(png, **ANCHO)

    def grafico(nombre, nota, archivo, **parametros):
        png = imagen(nombre, clave, tuple(sorted((k, tuple(v) if isinstance(v, list) else v)
                                                  for k, v in parametros.items())), VERSION_CODIGO)
        with st.container(border=True):
            mostrar_imagen(png)
            st.caption(nota)
            st.download_button("Descargar PNG", png, f"{archivo}.png", "image/png", key=f"png_{archivo}")

    # ── Encabezado común ────────────────────────────────────────────────────
    st.title("Usuarios vulnerables de la vía en el Perú")
    activos = [f"{len(anios)} años" if len(anios) < len(ANIOS) else f"{ANIOS[0]}-{ANIOS[-1]}"]
    activos += [", ".join(x) for x in (regiones, departamentos, redes, sexos) if x]
    if len(grupos) < len(GRUPOS):
        activos.append(", ".join(g.lower() for g in grupos) + " (los indicadores de arriba y las vistas por "
                       "departamento usan los cuatro grupos para calcular porcentajes)")
    if edad != (0, 100):
        activos.append(f"{edad[0]}-{edad[1]} años")
    st.markdown(f'<div class="nota">Filtros activos: {" · ".join(activos)}</div>', unsafe_allow_html=True)
    if datos_todos_grupos.empty:
        st.warning("No hay registros con estos filtros. Usa «Restablecer filtros» en la barra lateral.")
        st.stop()
    vul = datos_todos_grupos[datos_todos_grupos["vulnerable"]]
    parte = participacion(datos_todos_grupos).set_index("grupo")
    principal = parte.loc[VULNERABLES, "fallecidos"].idxmax()
    sin_licencia = licencia_motociclistas(datos_todos_grupos)["Sin licencia"]
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Fallecidos", entero(len(datos_todos_grupos)))
    m2.metric("Usuarios vulnerables", pct(datos_todos_grupos["vulnerable"].mean() * 100))
    m3.metric("Grupo vulnerable mayor", principal)
    m4.metric("Vulnerables de noche", pct(vul["noche"].mean() * 100 if len(vul) else 0),
              help="Peatones, motociclistas y ciclistas fallecidos entre 18:00 y 05:59.")
    m5.metric("Motos sin licencia", pct(sin_licencia), help="Motociclistas fallecidos que conducían, con dato de licencia conocido.")
    if len(datos_todos_grupos) < 100:
        st.info("La selección tiene pocos casos: los porcentajes pueden variar mucho.")
    st.write("")

    # ── Secciones ──────────────────────────────────────────────────────────
    if seccion == "Inicio":
        st.markdown("Este aplicativo analiza a los **peatones, motociclistas y ciclistas** fallecidos en siniestros de "
                    "tránsito en el Perú. Usa el menú de la izquierda para cambiar de sección y los filtros para "
                    "enfocar el análisis: todos los gráficos se recalculan con Seaborn al instante.")
        a, b = st.columns(2)
        with a:
            grafico("participacion", "`sns.barplot` · participación de cada grupo.", "01_participacion")
        with b:
            medida = st.radio("Medir la evolución por", ["Porcentaje", "Total"], horizontal=True, key="evol")
            grafico("evolucion", "`sns.lineplot` · evolución por año.", "02_evolucion", medida=medida)
        st.subheader("Perfil por grupo")
        perfil = perfil_por_grupo(datos_todos_grupos)
        st.dataframe(perfil.rename(columns={"fallecidos": "Fallecidos", "porcentaje": "% del total",
                                            "edad_mediana": "Edad mediana", "de_noche": "% de noche",
                                            "hombres": "% hombres"}).rename_axis("Grupo").round(1), **ANCHO)

    elif seccion == "Dónde":
        st.markdown("Compara el **perfil de víctimas** de cada departamento. Elige qué grupos van en cada eje y "
                    "resalta los departamentos que te interesen.")
        c1, c2, c3, c4 = st.columns([1, 1, 2, 1])
        eje_x = c1.selectbox("Eje horizontal", GRUPOS, index=0)
        eje_y = c2.selectbox("Eje vertical", GRUPOS, index=1)
        resaltar = c3.multiselect("Resaltar", sorted(datos_todos_grupos["departamento"].unique()), placeholder="Ninguno")
        minimo = c4.number_input("Mínimo de casos", 1, 500, 30, step=10,
                                 help="Oculta departamentos con muy pocos fallecidos.")
        grafico("mapa", "`sns.scatterplot` con tamaño, color y forma.", "03_mapa_de_perfiles",
                eje_x=eje_x, eje_y=eje_y, resaltar=resaltar, minimo=int(minimo))
        c1, c2 = st.columns([1, 2])
        top = c1.slider("Cuántos departamentos mostrar", 5, 25, 12)
        medida = c2.radio("Ordenar por", ["Número de fallecidos", "Porcentaje de vulnerables"], horizontal=True)
        a, b = st.columns([1.2, 1])
        with a:
            grafico("ranking", "`sns.histplot` apilado por grupo.", "04_ranking", top=top, medida=medida)
        with b:
            tabla = por_departamento(datos_todos_grupos)
            st.markdown("**Tabla por departamento**")
            st.dataframe(tabla.rename_axis("Departamento").rename(columns={"total": "Total", "vulnerables": "Vulnerables",
                                               "pct_vulnerables": "% vulnerables"}).round(1),
                         **ANCHO, height=420)

    elif seccion == "Perfiles regionales":
        st.markdown("El **agrupamiento jerárquico** junta a los departamentos con un reparto parecido de víctimas. "
                    "Cambia el número de perfiles o el método para ver cómo se reorganizan.")
        c1, c2 = st.columns(2)
        k = c1.slider("Número de perfiles", 2, 7, 5)
        metodo = c2.selectbox("Método de agrupamiento", ["ward", "average", "complete"],
                              format_func={"ward": "Ward (grupos compactos)", "average": "Promedio",
                                           "complete": "Enlace completo"}.get)
        png, tabla = imagen_perfiles(clave, k, metodo, VERSION_CODIGO)
        with st.container(border=True):
            izquierda, _ = st.columns([5, 1])
            with izquierda:
                mostrar_imagen(png)
            st.download_button("Descargar PNG", png, "05_perfiles_regionales.png", "image/png", key="png_perfiles")
        if not tabla.empty:
            st.dataframe(tabla, **ANCHO, hide_index=True)

    elif seccion == "Cuándo":
        medida = st.radio("Medir el mapa de calor como", ["% del grupo", "Número de fallecidos"], horizontal=True)
        grafico("calor", "`sns.FacetGrid` + `sns.heatmap` · un mapa de calor por grupo.", "06_calor_dia_hora",
                medida=medida)
        separar = st.toggle("Separar lunes a viernes y fin de semana", value=False)
        grafico("horas", "`sns.lineplot` / `sns.relplot` · perfil horario por grupo.", "07_perfil_horario",
                separar_dias=separar)

    elif seccion == "Quiénes":
        c1, c2 = st.columns([2, 1])
        tipo = c1.radio("Tipo de gráfico de edad", ["Pirámide", "Crestas", "Violín", "Cajas"], horizontal=True)
        tramo = c2.select_slider("Tramo de edad (pirámide)", [1, 2, 5, 10], value=5, disabled=tipo != "Pirámide")
        izquierda, derecha = st.columns([3, 2])
        with izquierda:
            grafico("edades", {"Pirámide": "`sns.histplot` apilado · hombres a la izquierda, mujeres a la derecha.",
                           "Crestas": "`sns.FacetGrid` + `sns.kdeplot` (ridgeline).",
                           "Violín": "`sns.violinplot` · cuartiles dentro de cada forma.",
                               "Cajas": "`sns.boxenplot` · cajas por cuantiles."}[tipo], "08_edades",
                    tipo=tipo, tramo=tramo)
        with derecha:
            st.markdown("**Edad por grupo**")
            con_edad = datos.dropna(subset=["edad"])
            edades = con_edad.groupby("grupo", observed=True)["edad"]
            resumen = edades.agg(Casos="size", Mediana="median")
            resumen["% 15-29"] = edades.apply(lambda e: e.between(15, 29).mean() * 100)
            resumen["% 60+"] = edades.apply(lambda e: (e >= 60).mean() * 100)
            resumen.index = [CORTOS[g].capitalize() for g in resumen.index]
            st.dataframe(resumen.round(1).rename_axis("Grupo"), **ANCHO)
            st.caption("Edad mediana y % de jóvenes (15-29) y adultos mayores (60+). "
                       "Solo personas con edad registrada.")
        st.markdown("**Densidad conjunta de hora y edad**")
        c1, c2 = st.columns(2)
        suavizado = c1.slider("Suavizado", .4, 1.6, .85, .05)
        niveles = c2.slider("Niveles de color", 4, 14, 8)
        grafico("densidad", "`sns.displot(kind='kde')` · más oscuro, más casos.", "09_densidad_hora_edad",
                suavizado=suavizado, niveles=niveles)

    elif seccion == "Cómo":
        normalizar = st.radio("Mostrar la clase de siniestro", ["Por grupo", "Número de fallecidos"], horizontal=True)
        a, b = st.columns(2)
        with a:
            grafico("clase", "`sns.heatmap` · clase de siniestro por grupo.", "10_clase_de_siniestro",
                    normalizar=normalizar)
        with b:
            grafico("licencia", "`sns.barplot` · solo motociclistas que conducían.", "11_licencia")

    elif seccion == "Comparar departamentos":
        lista = sorted(datos_todos_grupos["departamento"].unique())
        sugeridos = [d for d in ["Lima", "Puno", "Loreto"] if d in lista][:3] or lista[:2]
        elegidos = st.multiselect("Elige de 1 a 3 departamentos", lista, default=sugeridos, max_selections=3,
                                  placeholder="Elige departamentos")
        if elegidos:
            grafico("comparar_grupos", "`sns.barplot` agrupado · los porcentajes van encima de cada barra.",
                    "12_comparar_grupos", departamentos=elegidos)
            grafico("comparar_horas", "`sns.lineplot` con estilo de línea por departamento.", "13_comparar_horas",
                    departamentos=elegidos)
            filas = []
            for depto in elegidos:
                sub = datos_todos_grupos[datos_todos_grupos["departamento"] == depto]
                v = sub[sub["vulnerable"]]
                filas.append({"Departamento": depto, "Fallecidos": len(sub),
                              "% vulnerables": round(sub["vulnerable"].mean() * 100, 1),
                              "% de noche (vulnerables)": round(v["noche"].mean() * 100, 1) if len(v) else None,
                              "Edad mediana": sub["edad"].median()})
            st.dataframe(pd.DataFrame(filas), **ANCHO, hide_index=True)
            pocos = [f["Departamento"] for f in filas if f["Fallecidos"] < 150]
            if pocos:
                st.caption(f"Atención: {', '.join(pocos)}: menos de 150 fallecidos registrados; sus porcentajes por hora "
                           "varían mucho de un caso a otro.")
        else:
            st.info("Elige al menos un departamento.")

    elif seccion == "Arquitectura y actualización":
        mostrar_arquitectura(st, todos, ANCHO)

    elif seccion == "Datos":
        tabla = datos.rename(columns={
            "anio": "Año", "MES": "Mes", "dia": "Día", "tipo_dia": "Tipo de día", "hora": "Hora",
            "departamento": "Departamento", "region": "Región", "PROVINCIA": "Provincia", "DISTRITO": "Distrito",
            "grupo": "Grupo", "TIPO PERSONA": "Tipo de persona", "VEHÍCULO": "Vehículo", "edad": "Edad",
            "sexo": "Sexo", "clase": "Clase de siniestro", "red_vial": "Tipo de vía", "licencia": "Licencia"})
        tabla = tabla.drop(columns=["noche", "vulnerable", "TIPO DE VÍA"])
        st.caption(f"{entero(len(tabla))} personas fallecidas con los filtros actuales (se muestran hasta 3,000).")
        st.dataframe(tabla.head(3000), **ANCHO, hide_index=True, height=520)
        st.download_button("Descargar selección en CSV", tabla.to_csv(index=False).encode("utf-8-sig"),
                           "usuarios_vulnerables_filtrado.csv", "text/csv")

    else:
        st.markdown(f"""
**Objetivo.** Caracterizar a los peatones, motociclistas y ciclistas fallecidos en siniestros de tránsito en el
Perú ({ANIOS[0]}-{ANIOS[-1]}) para orientar su protección.

**Datos.** {FUENTE}

**Clasificación.** Peatón según el tipo de persona; motociclista si el vehículo es moto, trimoto, bicimoto, scooter
o triciclo motorizado; ciclista si es bicicleta o triciclo sin motor; el resto, ocupantes de otros vehículos.
La región natural es la predominante de cada departamento, como aproximación.

**Tecnología.** Python, pandas y **Seaborn** para los gráficos (barplot, lineplot, scatterplot, clustermap,
FacetGrid, heatmap, histplot, kdeplot, displot, violinplot, boxenplot); **Streamlit** para la
interfaz interactiva; SciPy para el agrupamiento jerárquico. El código vive en **GitHub**, los datos se
actualizan con **GitHub Actions** y el aplicativo se publica en **Streamlit Community Cloud**.

**Limitaciones.** Solo siniestros fatales. Datos preliminares con subregistro: la base recoge el 93 % de los
fallecidos oficiales de 2021 y el 63 % de 2024, por eso se comparan porcentajes. Muestra patrones, no causas.
""")


# ════════════════════════════════════════════════════════════════════════════
# 6. SALIDA ESTÁTICA (python app_usuarios_vulnerables.py)
# ════════════════════════════════════════════════════════════════════════════
def exportar_salida():
    if ARCHIVO_LIMPIO.exists():
        print(f"Leyendo {ARCHIVO_LIMPIO.name} ...")
        datos = leer_limpio(ARCHIVO_LIMPIO)
    else:
        ruta = buscar_excel()
        if ruta is None:
            sys.exit(f"No se encontró el Excel del ONSV. Colócalo en: {CARPETA_FUENTE}")
        print(f"Leyendo {ruta.name} ...")
        datos = cargar_datos(ruta)
    CARPETA_SALIDA.mkdir(exist_ok=True)
    perfil = perfil_por_grupo(datos)
    print(f"\nFallecidos {ANIOS[0]}-{ANIOS[-1]}: {entero(len(datos))} · usuarios vulnerables: "
          f"{pct(datos['vulnerable'].mean() * 100)}\n")
    print(perfil.round(1).to_string())
    graficos = {
        "01_participacion": g_participacion(datos), "02_evolucion": g_evolucion(datos),
        "03_mapa_de_perfiles": g_mapa_perfiles(datos, minimo=30), "04_ranking": g_ranking(datos),
        "05_perfiles_regionales": g_perfiles_regionales(datos)[0], "06_calor_dia_hora": g_calor_por_grupo(datos),
        "07_perfil_horario": g_horas(datos, separar_dias=True), "08_piramide": g_edades(datos, "Pirámide"),
        "08b_crestas": g_edades(datos, "Crestas"), "09_densidad_hora_edad": g_densidad_hora_edad(datos),
        "10_clase_de_siniestro": g_clase(datos), "11_licencia": g_licencia(datos),
        "12_comparar_grupos": g_comparar_grupos(datos, ["Lima", "Puno", "Loreto"]),
        "13_comparar_horas": g_comparar_horas(datos, ["Lima", "Puno", "Loreto"]),
    }
    for nombre, figura in graficos.items():
        (CARPETA_SALIDA / f"{nombre}.png").write_bytes(a_png(figura))
    perfil.round(1).to_csv(CARPETA_SALIDA / "tabla_perfil_por_grupo.csv", encoding="utf-8-sig")
    por_departamento(datos).round(1).to_csv(CARPETA_SALIDA / "tabla_por_departamento.csv", encoding="utf-8-sig")
    print(f"\nGráficos y tablas guardados en: {CARPETA_SALIDA}")


def _en_streamlit() -> bool:
    try:
        from streamlit.runtime import exists
        return exists()
    except Exception:
        return False


if __name__ == "__main__":
    if _en_streamlit():
        app()
    else:
        exportar_salida()
