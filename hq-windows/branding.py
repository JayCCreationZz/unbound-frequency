"""Unbound Frequency HQ application branding, derived from the public UF monogram.
This draws an icon locally; no private files or network requests are needed.
"""
from pathlib import Path
from PIL import Image, ImageDraw


def brand_icon():
    image = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    outline = [(38, 22), (229, 22), (297, 90), (297, 270),
               (270, 297), (91, 297), (22, 228), (22, 48)]
    pen.polygon(outline, fill="#120b19", outline="#8f5ba2", width=4)
    pen.line([(39, 22), (228, 22), (297, 91), (297, 114)],
             fill="#c66be8", width=9, joint="curve")
    pen.line([(297, 206), (297, 270), (270, 297), (92, 297)],
             fill="#9c43d5", width=9)
    pen.line([(22, 113), (22, 48), (39, 22)], fill="#cf87e9", width=9)
    pen.line([(70, 72), (70, 172)], fill="#f5edf6", width=27)
    pen.arc((70, 116, 178, 225), 0, 180, fill="#f5edf6", width=27)
    pen.line([(178, 72), (178, 172)], fill="#f5edf6", width=27)
    pen.line([(211, 72), (211, 223)], fill="#f5edf6", width=27)
    pen.line([(211, 85), (268, 85)], fill="#f5edf6", width=27)
    pen.line([(211, 149), (257, 149)], fill="#f5edf6", width=27)
    pulse = [(33, 244), (66, 244), (78, 231), (90, 262), (102, 219),
             (115, 252), (128, 242), (155, 242), (165, 234),
             (178, 260), (190, 224), (203, 245), (237, 245),
             (248, 232), (258, 245), (286, 245)]
    pen.line(pulse, fill="#b05cde", width=7, joint="curve")
    pen.line([(22, 272), (72, 272)], fill="#b879ce", width=2)
    pen.line([(248, 47), (297, 47)], fill="#b879ce", width=2)
    return image


if __name__ == "__main__":
    output = Path(__file__).with_name("uf-hq.ico")
    brand_icon().save(
        output, format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
               (64, 64), (128, 128), (256, 256)])
    print("Generated", output)
