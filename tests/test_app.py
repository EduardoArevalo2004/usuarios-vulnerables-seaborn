"""Pruebas automáticas: GitHub Actions las corre en cada cambio (pytest)."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import app_usuarios_vulnerables as app  # noqa: E402


@pytest.fixture(scope="module")
def datos():
    return app.leer_limpio(app.ARCHIVO_LIMPIO)


def test_datos_limpios(datos):
    assert len(datos) > 1000
    assert set(datos["grupo"].dropna().unique()) <= set(app.GRUPOS)
    assert datos["anio"].isin(app.ANIOS).all()


def test_graficos_estaticos(datos):
    for figura in (app.g_participacion(datos), app.g_horas(datos), app.g_edades(datos, "Pirámide")):
        assert app.a_png(figura, dpi=40).startswith(b"\x89PNG")


def test_aplicativo_abre_todas_las_secciones():
    from streamlit.testing.v1 import AppTest
    prueba = AppTest.from_file(str(RAIZ / "app_usuarios_vulnerables.py"), default_timeout=180)
    prueba.run()
    assert not prueba.exception
    for seccion in app.SECCIONES:
        prueba.sidebar.radio[0].set_value(seccion).run()
        assert not prueba.exception, f"Error en la sección {seccion}: {prueba.exception}"
