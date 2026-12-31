"""
Paletas de colores para las tapas: fondo, texto y acento (ver cover_templates.COLORES).

El texto y el acento tienen que leerse sobre el fondo, y el fondo sobre el acento: es todo lo que
usan las plantillas. Lo comprueba tests/test_tapas.py
"""
PALETAS = {
    nombre: dict(zip(("color_fondo", "color_texto", "color_acento"), colores)) for nombre, colores in {
        # Claras
        "Marfil y bordó": ("#f7f1e3", "#2b2b2b", "#8c2f2b"),
        "Blanco y rojo": ("#ffffff", "#111111", "#d62828"),
        "Papel y petróleo": ("#fbfaf7", "#222222", "#3a6b7e"),
        "Salvia": ("#e8eee4", "#26332a", "#4f7350"),
        "Terracota": ("#f6e7d8", "#3b2a20", "#a8432a"),
        "Lavanda": ("#efeaf6", "#2e2440", "#7150a8"),
        "Rosa y ciruela": ("#fbe9ec", "#3d1a2b", "#a8325e"),
        "Amarillo y negro": ("#ffd23f", "#1a1a1a", "#9c1c1c"),
        "Crema y verde agua": ("#f4f1ea", "#22313f", "#226b60"),
        "Cuaderno azul": ("#fff9e8", "#2d2a26", "#31506b"),
        "Blanco y negro": ("#ffffff", "#000000", "#555555"),
        # Oscuras
        "Noche y ámbar": ("#14213d", "#ffffff", "#fca311"),
        "Negro y dorado": ("#121212", "#f5f5f5", "#d4af37"),
        "Bosque": ("#1f3d2b", "#f4f1e6", "#e0b354"),
        "Bordó y crema": ("#5a1a24", "#fbf3e4", "#e6b89c"),
        "Mar": ("#0b3c5d", "#ffffff", "#7fd1e0"),
        "Gris y naranja": ("#2f3437", "#f2f2f2", "#ff8c42"),
        "Rojo cartel": ("#a5101a", "#fff8ec", "#ffe3b0"),
        "Azul y amarillo": ("#1b3a93", "#ffffff", "#ffd60a")
    }.items()
}
