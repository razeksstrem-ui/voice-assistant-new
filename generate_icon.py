from PIL import Image, ImageDraw, ImageFont

W = 256
img = Image.new("RGBA", (W, W), (0, 0, 0, 0))

grad = Image.new("RGBA", (W, W))
px = grad.load()
for y in range(W):
    for x in range(W):
        d = (x / W + y / W) / 2
        r = int(124 + (236 - 124) * d)
        g = int(58 + (72 - 58) * d)
        b = int(237 + (153 - 237) * d)
        px[x, y] = (r, g, b, 255)

mask = Image.new("L", (W, W), 0)
md = ImageDraw.Draw(mask)
md.ellipse((8, 8, W - 8, W - 8), fill=255)
img.paste(grad, (0, 0), mask)

draw = ImageDraw.Draw(img)
font = None
for path in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"):
    try:
        font = ImageFont.truetype(path, 150)
        break
    except Exception:
        pass
if font is None:
    font = ImageFont.load_default()

bbox = draw.textbbox((0, 0), "N", font=font)
tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
draw.text(((W - tw) / 2, (W - th) / 2 - 10), "N", font=font, fill=(255, 255, 255, 255))

img.save("icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon.ico создан")
