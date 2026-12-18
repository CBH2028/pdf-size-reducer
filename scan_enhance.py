"""Local document appearance enhancement for selected PDF pages."""
from __future__ import annotations

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageMath, ImageOps


def enhance_image(image: Image.Image, mode: str = "color", strength: int = 100) -> Image.Image:
    """Estimate smooth paper illumination, lift shadows and retain colored ink.

    Estimate each paper color channel independently to remove warm or cool
    casts. Saturated ink is retained rather than being turned into white paper.
    """
    if mode not in {"original", "color", "gray", "bw"}:
        raise ValueError("未知的扫描增强模式。")
    if not 0 <= strength <= 100:
        raise ValueError("增强强度须在 0 到 100 之间。")
    rgb = image.convert("RGB")
    if mode == "original":
        return rgb

    # Work at a bounded size when estimating paper. A broad maximum suppresses
    # text strokes; the subsequent blur avoids halos from individual letters.
    small = rgb.copy()
    small.thumbnail((480, 480), Image.Resampling.LANCZOS)
    short = min(small.size)
    kernel = max(3, min(41, (short // 10) | 1))
    def divide_by_paper(channel: Image.Image, paper: Image.Image) -> Image.Image:
        if hasattr(ImageMath, "lambda_eval"):
            return ImageMath.lambda_eval(
                lambda args: args["convert"](
                    args["float"](args["channel"]) * 255 / args["float"](args["paper"]), "L"
                ), channel=channel, paper=paper,
            )
        # Pillow 10.0 predates lambda_eval; the expression is fixed, never user input.
        return ImageMath.eval("convert(float(channel) * 255 / float(paper), 'L')", channel=channel, paper=paper)

    corrected_channels = []
    for channel, small_channel in zip(rgb.split(), small.split()):
        paper = small_channel.filter(ImageFilter.MaxFilter(kernel)).filter(
            ImageFilter.GaussianBlur(max(2.0, kernel / 3.0))
        ).resize(rgb.size, Image.Resampling.BILINEAR)
        # A floor limits noise amplification in very dark regions.
        paper = paper.point([max(96, value) for value in range(256)])
        corrected_channels.append(divide_by_paper(channel, paper))
    corrected = Image.merge("RGB", tuple(corrected_channels))
    corrected = Image.blend(rgb, corrected, strength / 100.0)
    corrected = ImageEnhance.Contrast(corrected).enhance(1.0 + strength * 0.003)
    # Whiten bright, nearly neutral paper without bleaching saturated colored
    # ink. Keep the amount adjustable: faint pencil marks can need a lower setting.
    channels = corrected.split()
    chroma = ImageChops.subtract(
        ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2]),
        ImageChops.darker(ImageChops.darker(channels[0], channels[1]), channels[2]),
    )
    neutral = chroma.point([max(0, min(255, (45 - x) * 255 // 35)) for x in range(256)])
    highlights = ImageOps.grayscale(corrected).point(
        [max(0, min(255, (x - 185) * 255 // 40)) for x in range(256)]
    )
    mask = ImageChops.multiply(neutral, highlights).point(
        [round(x * strength / 100) for x in range(256)]
    )
    corrected = Image.composite(Image.new("RGB", corrected.size, "white"), corrected, mask)
    if mode == "color":
        return corrected
    gray = ImageOps.grayscale(corrected)
    if mode == "gray":
        return gray
    # Locally adaptive threshold retains text under uneven lighting. A moderate
    # threshold offset avoids turning very light paper noise into black specks.
    small = gray.copy()
    small.thumbnail((600, 600), Image.Resampling.LANCZOS)
    local = small.filter(ImageFilter.GaussianBlur(12)).resize(gray.size, Image.Resampling.BILINEAR)
    difference = ImageChops.subtract(local, gray)
    return difference.point(lambda value: 0 if value > 12 else 255, mode="1")
