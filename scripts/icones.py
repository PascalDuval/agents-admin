"""Génère les icônes de la PWA (J19) dans src/agent_admin/web/static/icons/.

Dessin simple : fond bleu #1d3f8c, document blanc avec une coche bleue. Pas de texte, pas de logo officiel.
Pillow n'est pas une dépendance du projet : lancer ponctuellement avec

    uv run --with pillow python scripts/icones.py

puis commiter les PNG produits.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

BLUE = (29, 63, 140, 255)  # #1d3f8c, même couleur que theme_color
WHITE = (255, 255, 255, 255)
OUT = Path(__file__).resolve().parents[1] / "src" / "agent_admin" / "web" / "static" / "icons"
SCALE = 4  # dessin en grand puis réduction : bords lissés


def draw_icon(size: int, *, maskable: bool, rounded: bool) -> Image.Image:
    """Icône carrée ; maskable : motif réduit pour rester dans la zone sûre (cercle central de 80 %)."""
    big = size * SCALE
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if rounded:
        draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 0.18), fill=BLUE)
    else:
        draw.rectangle((0, 0, big - 1, big - 1), fill=BLUE)

    # Document : rectangle blanc à coin replié, centré ; plus petit en maskable (zone sûre).
    ratio = 0.46 if maskable else 0.62
    doc_h = big * ratio
    doc_w = doc_h * 0.78
    left = (big - doc_w) / 2
    top = (big - doc_h) / 2
    fold = doc_w * 0.28
    draw.polygon([(left, top), (left + doc_w - fold, top), (left + doc_w, top + fold),
                  (left + doc_w, top + doc_h), (left, top + doc_h)], fill=WHITE)
    draw.polygon([(left + doc_w - fold, top), (left + doc_w - fold, top + fold), (left + doc_w, top + fold)],
                 fill=(196, 206, 230, 255))

    # Coche bleue épaisse au milieu du document.
    width = max(int(doc_w * 0.12), 2)
    points = [(left + doc_w * 0.22, top + doc_h * 0.55), (left + doc_w * 0.42, top + doc_h * 0.72),
              (left + doc_w * 0.78, top + doc_h * 0.36)]
    draw.line(points, fill=BLUE, width=width, joint="curve")
    for x, y in (points[0], points[2]):
        draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=BLUE)
    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    from agent_admin.console import use_utf8_output

    use_utf8_output()
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "icon-192.png": draw_icon(192, maskable=False, rounded=True),
        "icon-512.png": draw_icon(512, maskable=False, rounded=True),
        "icon-maskable-512.png": draw_icon(512, maskable=True, rounded=False),
        "apple-touch-icon.png": draw_icon(180, maskable=False, rounded=False),
        "favicon-32.png": draw_icon(32, maskable=False, rounded=True),
    }
    for name, image in files.items():
        image.save(OUT / name, optimize=True)
        print(f"{name} : {image.size[0]}×{image.size[1]}, {(OUT / name).stat().st_size} octets")


if __name__ == "__main__":
    main()
