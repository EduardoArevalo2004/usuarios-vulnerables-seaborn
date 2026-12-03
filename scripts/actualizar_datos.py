"""
ACTUALIZAR LOS DATOS
Toma el Excel más reciente de datos/fuente/ (o lo descarga si existe la variable DATOS_URL),
lo limpia con las mismas funciones del aplicativo y guarda:
  datos/fallecidos_limpio.csv  -> lo que lee el aplicativo (rápido)
  datos/metadata.json          -> cuándo, desde qué archivo y con qué versión del código

Lo ejecuta GitHub Actions automáticamente; también se puede correr a mano:
  python scripts/actualizar_datos.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import app_usuarios_vulnerables as app  # noqa: E402  (mismas reglas de limpieza que el aplicativo)


def descargar_si_hay_url() -> None:
    url = os.environ.get("DATOS_URL", "").strip()
    if not url:
        return
    destino = app.CARPETA_FUENTE / (Path(url.split("?")[0]).name or "base_onsv.xlsx")
    print(f"Descargando {url} ...")
    urllib.request.urlretrieve(url, destino)
    print(f"Guardado en {destino.relative_to(RAIZ)}")


def huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def main() -> None:
    app.CARPETA_FUENTE.mkdir(parents=True, exist_ok=True)
    descargar_si_hay_url()
    excel = app.buscar_excel()
    if excel is None:
        sys.exit("No hay ningún Excel en datos/fuente/. Sube la base del ONSV ahí.")

    firma = huella(excel)
    anterior = app._leer_json(app.ARCHIVO_METADATA, {})
    forzar = os.environ.get("FORZAR", "").lower() in ("1", "true", "si", "sí")
    if anterior.get("sha256_fuente") == firma and app.ARCHIVO_LIMPIO.exists() and not forzar:
        print("El Excel no cambió desde la última actualización. No hay nada que hacer.")
        return

    print(f"Leyendo {excel.name} ...")
    crudo = app.leer_crudo(excel)
    anios = app.anios_disponibles(crudo)
    datos = app.cargar_datos(crudo, anios)
    datos.to_csv(app.ARCHIVO_LIMPIO, index=False, encoding="utf-8-sig")

    metadata = {
        "actualizado": datetime.now(ZoneInfo("America/Lima")).isoformat(timespec="minutes"),  # hora de Perú
        "archivo_fuente": excel.name,
        "sha256_fuente": firma,
        "filas_fuente": int(len(crudo)),
        "fallecidos_limpio": int(len(datos)),
        "anios": anios,
        "anios_excluidos": app.CONFIG.get("anios_excluidos", []),
        "generado_por": "GitHub Actions" if os.environ.get("GITHUB_ACTIONS") else "a mano",
        "repositorio": os.environ.get("GITHUB_REPOSITORY", ""),
        "commit": os.environ.get("GITHUB_SHA", ""),
    }
    app.ARCHIVO_METADATA.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Listo: {len(datos):,} fallecidos ({anios[0]}-{anios[-1]}) desde {len(crudo):,} filas del Excel.")


if __name__ == "__main__":
    main()
