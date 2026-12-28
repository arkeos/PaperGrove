"""Gera o ícone da aplicação e as imagens do instalador (requer Pillow).

Uso, a partir da raiz do repositório:   python packaging/make_icon.py

Cria:
  organizador/assets/icon.png        ícone da janela (256 px)
  organizador/assets/check, down, up imagens das caixas de seleção e das listas
  packaging/icon.ico                 ícone do executável e do instalador (16–256 px)
  packaging/wizard-large*.bmp        imagem lateral do assistente de instalação
  packaging/wizard-small*.bmp        imagem do canto superior do assistente
  packaging/msix/Assets/*.png        ícones do pacote da Microsoft Store

Desenho: três folhas (artigos) em leque sobre um quadrado azul, cada uma com uma
etiqueta colorida, que representa os grupos temáticos.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
S = 1024  # desenha-se em grande e reduz-se (antialiasing)

BLUE_TOP = (52, 110, 230)
BLUE_BOTTOM = (25, 70, 170)
TAGS = [(245, 158, 11), (16, 185, 129), (236, 72, 153)]  # âmbar, verde, rosa
LINE = (196, 205, 222)


def _gradient(size: tuple[int, int], top, bottom) -> Image.Image:
    w, h = size
    grad = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        grad.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return grad.resize((w, h))


def _sheet(tag_color) -> Image.Image:
    """Uma folha de artigo com etiqueta colorida (o tema) e linhas de texto."""
    w, h = 440, 560
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fold = 96
    d.rounded_rectangle([0, 0, w, h], radius=30, fill=(255, 255, 255, 255))
    d.polygon([(w - fold, 0), (w, 0), (w, fold)], fill=(0, 0, 0, 0))  # canto dobrado
    d.polygon([(w - fold, 0), (w - fold, fold), (w, fold)], fill=(214, 223, 240, 255))
    d.rounded_rectangle([40, 30, 250, 78], radius=16, fill=tag_color)
    y = 130
    for length in (350, 320, 350, 270, 340, 300, 220, 330):
        d.rounded_rectangle([40, y, 40 + length, y + 22], radius=11, fill=LINE)
        y += 48
    return img


def draw_sheets() -> Image.Image:
    """Três artigos em cascata, cada um com a etiqueta de um tema visível."""
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    step = 100
    for i, color in enumerate(TAGS[::-1]):
        sheet = _sheet(color)
        x = 192 + i * step
        y = 132 + i * step
        shadow = Image.new("RGBA", sheet.size, (10, 25, 60, 0))
        shadow.putalpha(sheet.getchannel("A").point(lambda a: int(a * 0.35)))
        shadow = shadow.filter(ImageFilter.GaussianBlur(16))
        layer.alpha_composite(shadow, (x + 8, y + 18))
        layer.alpha_composite(sheet, (x, y))
    return layer


def draw_icon() -> Image.Image:
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=200, fill=255)
    base.paste(_gradient((S, S), BLUE_TOP, BLUE_BOTTOM), (0, 0), mask)
    base.alpha_composite(draw_sheets())
    return base


def wizard_image(size: tuple[int, int], sheets: Image.Image, ratio: float) -> Image.Image:
    img = _gradient(size, BLUE_TOP, BLUE_BOTTOM).convert("RGBA")
    side = int(min(size) * ratio)
    small = sheets.resize((side, side), Image.LANCZOS)
    img.alpha_composite(small, ((size[0] - side) // 2, int(size[1] * 0.38) - side // 2))
    return img.convert("RGB")


def draw_glyph(points, color, side: int, width: float = 2.0) -> Image.Image:
    """Traço simples (visto, seta) numa grelha de 14 × 14."""
    k = 16
    img = Image.new("RGBA", (14 * k, 14 * k), (0, 0, 0, 0))
    ImageDraw.Draw(img).line([(x * k, y * k) for x, y in points], fill=color, width=round(width * k), joint="curve")
    return img.resize((side, side), Image.LANCZOS)


def draw_controls(assets: Path) -> None:
    """Imagens das caixas de seleção e das listas (style.py); «@2x» para ecrãs a 150% ou mais."""
    ink = (59, 65, 80, 255)
    glyphs = {"check": ([(3, 7.4), (6, 10.2), (11, 4.2)], (255, 255, 255, 255)),
              "down": ([(3.5, 5.5), (7, 9), (10.5, 5.5)], ink), "up": ([(3.5, 8.5), (7, 5), (10.5, 8.5)], ink)}
    for name, (points, color) in glyphs.items():
        for scale, suffix in ((1, ""), (2, "@2x")):
            draw_glyph(points, color, 14 * scale).save(assets / f"{name}{suffix}.png")


def draw_msix_assets(icon: Image.Image, folder: Path) -> None:
    """Ícones do pacote da Store. O nome diz ao Windows quando usar cada um (escala do ecrã ou tamanho)."""
    folder.mkdir(parents=True, exist_ok=True)

    def save(name: str, side: int, ratio: float = 1.0) -> None:
        inner = round(side * ratio)
        img = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        img.alpha_composite(icon.resize((inner, inner), Image.LANCZOS), ((side - inner) // 2,) * 2)
        img.save(folder / f"{name}.png", optimize=True)

    for scale in (100, 125, 150, 200, 400):
        save(f"StoreLogo.scale-{scale}", round(50 * scale / 100))
        save(f"Square44x44Logo.scale-{scale}", round(44 * scale / 100))
        save(f"Square150x150Logo.scale-{scale}", round(150 * scale / 100), 0.66)
    for side in (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256):
        # «unplated»: sem o quadrado de cor que o Windows põe por trás, na barra de tarefas clara e escura.
        for form in ("", "_altform-unplated", "_altform-lightunplated"):
            save(f"Square44x44Logo.targetsize-{side}{form}", side)


def main() -> None:
    icon = draw_icon()
    sheets = draw_sheets()
    assets = ROOT / "organizador" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    icon.resize((256, 256), Image.LANCZOS).save(assets / "icon.png", optimize=True)
    draw_controls(assets)
    draw_msix_assets(icon, ROOT / "packaging" / "msix" / "Assets")
    icon.save(ROOT / "packaging" / "icon.ico",
              sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])

    for scale, suffix in ((1, ""), (2, "-200")):
        wizard_image((164 * scale, 314 * scale), sheets, 0.9).save(ROOT / "packaging" / f"wizard-large{suffix}.bmp")
        # A imagem pequena fica sobre fundo branco (cabeçalho do assistente).
        w, h = 55 * scale, 58 * scale
        small = Image.new("RGBA", (w, h), (255, 255, 255, 255))
        small.alpha_composite(icon.resize((w, w), Image.LANCZOS), (0, (h - w) // 2))
        small.convert("RGB").save(ROOT / "packaging" / f"wizard-small{suffix}.bmp")
    print("Ícones gerados.")


if __name__ == "__main__":
    main()
