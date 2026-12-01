"""生成标签关闭键与下拉箭头图标（粗线、深色，保证 QSS 缩放后仍清晰）。"""
from PIL import Image, ImageDraw

S = 48  # 生成 48px，QSS 显示 15/15/14px，缩放后线条仍实

def _canvas():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)

def make_close(color, path):
    img, d = _canvas()
    a, b = 9, 39
    d.line([(a, a), (b, b)], fill=color, width=6)
    d.line([(b, a), (a, b)], fill=color, width=6)
    img.save(path)

def make_chevron(color, path):
    img, d = _canvas()
    d.line([(9, 13), (24, 28), (39, 13)], fill=color, width=6, joint="curve")
    img.save(path)

if __name__ == "__main__":
    make_close((84, 92, 105, 255), "assets/tab-close.png")
    make_close((229, 72, 77, 255), "assets/tab-close-hover.png")
    make_chevron((74, 82, 95, 255), "assets/chevron-down.png")
    # 深色主题用浅色线条
    make_close((154, 162, 177, 255), "assets/tab-close-dark.png")
    make_close((255, 122, 112, 255), "assets/tab-close-hover-dark.png")
    make_chevron((154, 162, 177, 255), "assets/chevron-down-dark.png")
    print("icons written")
