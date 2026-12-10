"""Create a project-owned sign texture without embedding live 3D text."""

import argparse
import os
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont


def find_font(font):
    if font:
        return font
    root = os.environ.get("WINDIR")
    if root:
        fonts = Path(root) / "Fonts"
        for name in ("msyh.ttc", "simsun.ttc", "simhei.ttf"):
            path = fonts / name
            if path.is_file():
                return path
    raise ValueError("请通过 --font 指定已安装且覆盖所需字符的字体文件。")


def create_plate(text, output, font_path, width, height, color, background):
    if not text.strip() or len(text) > 200:
        raise ValueError("牌匾正文须为 1 到 200 个字符。")
    if not 64 <= width <= 4096 or not 64 <= height <= 4096:
        raise ValueError("图像长和宽须在 64 到 4096 像素之间。")
    bg = (0, 0, 0, 0) if background == "transparent" else ImageColor.getcolor(background, "RGBA")
    image = Image.new("RGBA", (width, height), color=bg)
    draw = ImageDraw.Draw(image)
    left, right = 8, height
    fitted = None
    while left <= right:
        size = (left + right) // 2
        font = ImageFont.truetype(str(font_path), size)
        bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=6, align="center")
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if w <= width * 0.88 and h <= height * 0.82:
            fitted = font, bbox
            left = size + 1
        else:
            right = size - 1
    if fitted is None:
        raise ValueError("文字无法在指定分辨率和留边内布置。")
    font, (x0, y0, x1, y1) = fitted
    xy = ((width - x0 - x1) / 2, (height - y0 - y1) / 2)
    draw.multiline_text(xy, text, font=font, fill=ImageColor.getcolor(color, "RGBA"),
                        align="center", spacing=6)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        image.save(stream, "PNG")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--text", required=True)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--width", type=int, default=1800)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument("--color", default="#3d2b21")
    parser.add_argument("--background", default="#e0b276")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("输出名须以 .png 结尾。")
    try:
        create_plate(args.text, args.output, find_font(args.font), args.width, args.height,
                     args.color, args.background)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"生成失败：{type(exc).__name__}。请检查字体、尺寸、颜色和同名文件。\n")


if __name__ == "__main__":
    main()
