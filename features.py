"""Small, non-identifying region descriptors and frame-to-frame changes."""
import base64
import numpy as np
from PIL import Image

WHOLE = [0, 0, 1000, 1000]
NAMES = ("black", "gray", "white", "red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink")
# Pillow uses a 0..255 hue scale.
BOUNDS = np.array([9, 26, 46, 108, 132, 175, 207, 242])


def crop(image, rect):
    w, h = image.size
    x, y, r, b = rect
    if not (0 <= x < r <= 1000 and 0 <= y < b <= 1000):
        raise ValueError("region")
    return image.crop((x * w // 1000, y * h // 1000, (r * w + 999) // 1000, (b * h + 999) // 1000))


def feature(image, box):
    small = crop(image, box).resize((48, 48), Image.Resampling.BILINEAR)
    h, s, v = np.asarray(small.convert("HSV")).transpose(2, 0, 1)
    bins = np.searchsorted(BOUNDS, h) % 8 + 3
    colors = np.where(v < 49, 0, np.where(s < 48, np.where(v > 188, 2, 1), bins))
    counts = np.bincount(colors.reshape(-1), minlength=len(NAMES))
    dominant = int(counts.argmax())
    if dominant < 3 and counts[3:].max() > 0.20 * colors.size:
        dominant = 3 + int(counts[3:].argmax())
    histogram = np.rint(255 * counts / colors.size).astype(np.uint8)
    gray = np.asarray(small.convert("L").resize((9, 8), Image.Resampling.BILINEAR), np.int16)
    edges = np.packbits(np.diff(gray, axis=1) > 4)
    levels = np.bincount((v.ravel() // 32), minlength=8)
    shade = np.rint(255 * levels / v.size).astype(np.uint8)
    signature = base64.b64encode(np.concatenate([histogram, shade, edges]).tobytes()).decode("ascii")
    return dict(color=NAMES[dominant], signature=signature)


def changes(prev, image, sensitivity):
    thumb = np.asarray(image.resize((96, 54), Image.Resampling.BILINEAR), dtype=np.int16)
    if prev is None:
        return thumb, [], 0
    delta = (thumb - prev).astype(np.float32)
    # Reduce the effect of an exposure jump shared by the whole image.
    delta -= np.median(delta.reshape(-1, 3), axis=0)
    strong = np.abs(delta).max(axis=2) > (62 - sensitivity * 5)
    grid = strong.reshape(18, 3, 32, 3).sum(axis=(1, 3)) >= 3
    windows = []
    for start_y, start_x in zip(*np.nonzero(grid)):
        if not grid[start_y, start_x]:
            continue
        todo = [(int(start_x), int(start_y))]
        points = []
        while todo:
            x, y = todo.pop()
            if not (0 <= x < 32 and 0 <= y < 18 and grid[y, x]):
                continue
            grid[y, x] = False
            points.append((x, y))
            todo.extend(((x+1, y), (x-1, y), (x, y+1), (x, y-1)))
        if len(points) >= (2 if sensitivity >= 5 else 4):
            xx, yy = zip(*points)
            rect = [min(xx) * 1000 // 32, min(yy) * 1000 // 18,
                    (max(xx) + 1) * 1000 // 32, (max(yy) + 1) * 1000 // 18]
            windows.append((len(points), rect))
    windows.sort(reverse=True)
    return thumb, [b for _, b in windows[:8]], round(float(strong.mean()), 4) if windows else 0
