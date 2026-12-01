"""把满幅方形原画加工成 macOS 风格应用图标：
透明画布 + 圆角/超椭圆磁贴 + 柔和投影，形态对齐系统里其它 .app 的 Dock 图标。
"""
import math, os
from PIL import Image, ImageDraw, ImageFilter

SRC = "assets/icon_source.png"   # 1024x1024 满幅原画
OUT = "assets"

def squircle_points(cx, cy, rx, ry, n=5.0, steps=720):
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        u = math.copysign(abs(ct) ** (2.0 / n), ct)
        v = math.copysign(abs(st) ** (2.0 / n), st)
        pts.append((cx + u * rx, cy + v * ry))
    return pts

def build(size=1024, ss=4):
    art = Image.open(SRC).convert("RGB").resize((size, size), Image.LANCZOS)
    # 磁贴尺寸与留白（参考系统内其它应用的 Dock 图标大约占画布 78%）
    margin = int(size * 0.112)
    box = size - margin * 2
    radius = box / 2.0

    mask = Image.new("L", (size * ss, size * ss), 0)
    d = ImageDraw.Draw(mask)
    d.polygon(squircle_points(size * ss / 2, size * ss / 2, radius * ss, radius * ss), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)

    # 投影
    shadow = Image.new("L", (size, size), 0)
    shadow.paste(mask, (0, int(size * 0.006)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(size * 0.010))
    shadow = shadow.point(lambda v: int(v * 0.38))
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(Image.new("RGBA", (size, size), (0, 0, 0, 255)), (0, 0), shadow)

    tile = art.resize((box, box), Image.LANCZOS).convert("RGBA")
    tile.putalpha(mask.crop((margin, margin, margin + box, margin + box)))
    canvas.alpha_composite(tile, (margin, margin))
    return canvas

def main():
    icon = build()
    os.makedirs(OUT, exist_ok=True)
    icon.save(f"{OUT}/netpad.png")
    icon.resize((512, 512), Image.LANCZOS).save(f"{OUT}/netpad_512.png")
    icon.save(f"{OUT}/netpad_1024.png")

    iset = f"{OUT}/netpad.iconset"
    if os.path.isdir(iset):
        for f in os.listdir(iset):
            os.remove(os.path.join(iset, f))
    os.makedirs(iset, exist_ok=True)
    for s in (16, 32, 128, 256, 512):
        icon.resize((s, s), Image.LANCZOS).save(f"{iset}/icon_{s}x{s}.png")
        icon.resize((s * 2, s * 2), Image.LANCZOS).save(f"{iset}/icon_{s}x{s}@2x.png")
    icon.save(f"{iset}/icon_512x512@2x.png")

    # Windows .ico：透明底，圆角磁贴
    icon.save(f"{OUT}/netpad.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icon rebuilt")

if __name__ == "__main__":
    main()
