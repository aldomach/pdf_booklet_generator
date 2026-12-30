"""
Crea la aplicación en dist/PDFBooklet, para el sistema donde se corre: se usa sin instalar Python.
En Windows tampoco hace falta poppler; en Linux se usa el del sistema (paquete poppler-utils).

Uso: python empaquetar.py [carpeta]   (por defecto dist; sirve otra si el programa anterior está abierto. Necesita PyInstaller, y poppler instalado para copiarlo)
"""
import os
import shutil
import subprocess
import sys
import tempfile

NOMBRE = "PDFBooklet"
EN_WINDOWS = os.name == "nt"
AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMAS_POPPLER = ("pdftoppm.exe", "pdfinfo.exe", "pdftocairo.exe")
# Están en muchas instalaciones de Python, pero la aplicación no los usa
SIN_USO = ("numpy", "tkinter", "matplotlib", "pandas", "scipy", "PyQt5", "PyQt6", "PySide2", "IPython", "PyPDF2")


def archivos_de_poppler():
    """Lista de (archivo, carpeta dentro de la aplicación)"""
    programa = shutil.which("pdftoppm")
    if not programa:
        sys.exit("No se encontró poppler. Instalalo y agregalo al PATH.")
    if not EN_WINDOWS:
        return []  # Sus bibliotecas dependen de cada distribución: copiarlas trae más problemas
    carpeta = os.path.dirname(os.path.realpath(programa))
    archivos = [
        (os.path.join(carpeta, nombre), "poppler/Library/bin") for nombre in os.listdir(carpeta)
        if nombre in PROGRAMAS_POPPLER or nombre.lower().endswith(".dll")
    ]
    # Letras de idiomas asiáticos: en Windows vienen dos carpetas más arriba
    datos = os.path.join(os.path.dirname(os.path.dirname(carpeta)), "share", "poppler")
    return archivos + ([(datos, "poppler/share/poppler")] if os.path.isdir(datos) else [])


def comprobar(programa):
    """Hace un libro con la aplicación recién creada, sin que pueda usar Python ni, en Windows, poppler de acá"""
    entorno = {clave: valor for clave, valor in os.environ.items() if not clave.upper().startswith(("PYTHON", "QT_"))}
    if EN_WINDOWS:
        windows = os.environ["SystemRoot"]
        entorno["PATH"] = os.pathsep.join([os.path.join(windows, "System32"), windows])
    else:
        entorno["QT_QPA_PLATFORM"] = "offscreen"  # Que ande también sin escritorio
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as carpeta:
        subprocess.run([programa, "--comprobar", carpeta], env=entorno, timeout=120)
        resultado = os.path.join(carpeta, "resultado.txt")
        if not os.path.exists(resultado):
            caida = os.path.join(carpeta, "caida.txt")
            if not os.path.exists(caida):
                return "no llegó a arrancar"
            with open(caida, encoding="utf-8") as archivo:
                return "se cayó\n" + archivo.read()
        with open(resultado, encoding="utf-8") as archivo:
            return archivo.read()


def main():
    import PyInstaller.__main__
    
    destino_final = os.path.abspath(sys.argv[1]) if sys.argv[1:] else os.path.join(AQUI, "dist")
    opciones = [
        os.path.join(AQUI, "main.py"), "--name", NOMBRE, "--windowed", "--noconfirm", "--clean",
        "--distpath", destino_final, "--workpath", os.path.join(AQUI, "build"),
        "--specpath", os.path.join(AQUI, "build"),
        "--add-data", f"{os.path.join(AQUI, 'plantillas')}{os.pathsep}plantillas",
        # ReportLab los carga por nombre, y PyInstaller no se da cuenta. Los usa el código QR
        "--collect-submodules", "reportlab.graphics.barcode"
    ]
    for origen, destino in archivos_de_poppler():
        # Como datos y no como programas: así PyInstaller los copia sin tocarlos ni mezclarlos con los de Qt
        opciones += ["--add-data", f"{origen}{os.pathsep}{destino}"]
    for modulo in SIN_USO:
        opciones += ["--exclude-module", modulo]
    PyInstaller.__main__.run(opciones)
    programa = os.path.join(destino_final, NOMBRE, NOMBRE + (".exe" if EN_WINDOWS else ""))
    resultado = comprobar(programa)
    if resultado != "bien":
        sys.exit(f"\nSe creó, pero no funciona: {resultado}")
    print(f"\nListo y comprobado: {programa}")


if __name__ == "__main__":
    main()
