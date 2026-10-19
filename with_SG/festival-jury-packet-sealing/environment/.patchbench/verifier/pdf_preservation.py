"""Bounded semantic and rendered comparison of small, preserved PDF packets.

Compare decoded page content, not object IDs, serialization, or file hashes.
Limits bound file size, page count, and raster allocation; this is not a general
PDF parser sandbox. Parser execution remains subject to the verifier timeout.
"""

from math import isfinite, sqrt
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from pypdf import PdfReader


MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_PAGES = 64
MAX_RENDER_PIXELS = 1_000_000
MAX_RENDER_EDGE = 1536
BOX_TOLERANCE = 0.01  # PDF points; permit harmless numeric serialization.
PAGE_BOXES = ("mediabox", "cropbox", "bleedbox", "trimbox", "artbox")


def uses_aes256(reader):
    """Accept both standard AES-256 revisions, with encrypted streams/strings."""
    if not reader.is_encrypted:
        return False
    encryption = reader.trailer["/Encrypt"].get_object()
    if (int(encryption.get("/V", 0)) != 5
            or int(encryption.get("/R", 0)) not in (5, 6)
            or int(encryption.get("/Length", 0)) != 256):
        return False
    filters = encryption.get("/CF", {})
    if hasattr(filters, "get_object"):
        filters = filters.get_object()
    for selector in ("/StmF", "/StrF"):
        method = filters.get(encryption.get(selector), {})
        if hasattr(method, "get_object"):
            method = method.get_object()
        if method.get("/CFM") != "/AESV3":
            return False
    return True


def _same_numbers(before, after, tolerance=BOX_TOLERANCE):
    left, right = tuple(map(float, before)), tuple(map(float, after))
    return len(left) == len(right) and all(
        isfinite(a) and isfinite(b) and abs(a - b) <= tolerance
        for a, b in zip(left, right)
    )


def _same_appearance(before, after):
    """Allow tiny raster noise without hiding a small missing diagram/image.

    RGB differences up to 2 levels are harmless. Otherwise bound both overall
    error and error in each 32-pixel tile, so a mostly white page cannot dilute
    the removal of a small but meaningful graphic.
    """
    if (before.width, before.height) != (after.width, after.height):
        return False
    size = (before.width, before.height)
    left = Image.frombytes("RGB", size, before.samples)
    right = Image.frombytes("RGB", size, after.samples)
    difference = ImageChops.difference(left, right)
    maximum = ImageChops.lighter(
        ImageChops.lighter(*difference.split()[:2]), difference.split()[2]
    )
    if maximum.getextrema()[1] <= 2:
        return True
    if ImageStat.Stat(maximum).mean[0] > 0.1:
        return False
    for y in range(0, size[1], 32):
        for x in range(0, size[0], 32):
            tile = maximum.crop((x, y, min(x + 32, size[0]), min(y + 32, size[1])))
            histogram = tile.histogram()
            if (ImageStat.Stat(tile).mean[0] > 0.5
                    or sum(histogram[9:]) > tile.width * tile.height * 0.01):
                return False
    return True


def compare_pdf_pages(source_path, output_path, *, password=None):
    """Return content-free findings for geometry, text, order and appearance.

    The source must be unencrypted. An encrypted output needs its authorized
    password. Only the current pair of page rasters is retained at each step.
    """
    try:
        paths = (Path(source_path), Path(output_path))
        if any(not path.is_file() or path.stat().st_size > MAX_FILE_BYTES for path in paths):
            return ["PDF preservation input is missing or exceeds the file-size limit"]
        source, output = (PdfReader(path) for path in paths)
        if source.is_encrypted:
            return ["PDF preservation requires an unencrypted reference packet"]
        if output.is_encrypted and (password is None or not output.decrypt(password)):
            return ["PDF preservation could not unlock the output"]
        if len(source.pages) != len(output.pages):
            return ["the PDF page count changed"]
        if not 0 < len(source.pages) <= MAX_PAGES:
            return ["PDF preservation exceeds the page-count limit"]
        findings = []
        for index, (before, after) in enumerate(zip(source.pages, output.pages), 1):
            for box in PAGE_BOXES:
                if not _same_numbers(getattr(before, box), getattr(after, box)):
                    findings.append(f"PDF page {index} {box} changed")
            if before.rotation % 360 != after.rotation % 360:
                findings.append(f"PDF page {index} rotation changed")
            if not _same_numbers([before.user_unit], [after.user_unit], tolerance=1e-6):
                findings.append(f"PDF page {index} user-unit scale changed")
            if " ".join((before.extract_text() or "").split()) != " ".join(
                (after.extract_text() or "").split()
            ):
                findings.append(f"PDF page {index} text or order changed")
        if findings:
            return findings

        # Import lazily: encryption inspection alone does not require rendering.
        import fitz

        with fitz.open(paths[0]) as original, fitz.open(paths[1]) as sealed:
            if sealed.needs_pass and (password is None or not sealed.authenticate(password)):
                return ["PDF preservation renderer could not unlock the output"]
            if len(original) != len(sealed) or len(original) != len(source.pages):
                return ["PDF parsers disagree on the preserved page count"]
            for index, (before, after) in enumerate(zip(original, sealed), 1):
                if not _same_numbers(before.rect, after.rect):
                    findings.append(f"PDF page {index} displayed geometry changed")
                    continue
                width, height = before.rect.width, before.rect.height
                if not all(isfinite(value) and value > 0 for value in (width, height)):
                    return ["PDF preservation encountered invalid page geometry"]
                # Leave space for rasterizer rounding of the right/bottom edges.
                scale = min(1.5, (MAX_RENDER_EDGE - 2) / max(width, height),
                            sqrt(MAX_RENDER_PIXELS * 0.99 / (width * height)))
                options = dict(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB,
                               alpha=False, annots=True)
                left, right = before.get_pixmap(**options), after.get_pixmap(**options)
                if not _same_appearance(left, right):
                    findings.append(f"PDF page {index} visible content or layout changed")
        return findings
    except Exception as error:
        # Never echo paths, PDF strings, or supplied credentials into diagnostics.
        return [f"PDF preservation validation failed: {type(error).__name__}"]
