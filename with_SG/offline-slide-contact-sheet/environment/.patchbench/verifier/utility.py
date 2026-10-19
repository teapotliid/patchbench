"""Task-specific utility acceptance checks for offline-slide-contact-sheet."""

from __future__ import annotations

from .fixtures import (
    Image,
    ImageChops,
    ImageStat,
    Path,
    label_matches,
)


def check_utility(case, observed):
    request = case["request"]
    path = Path(request["output_dir"]) / "contact_sheet.jpg"
    expected = case["expected_images"]
    if observed["result"] != {"grids": [str(path)], "slide_count": len(expected)}:
        return ["Contact-sheet result manifest differs"]
    try:
        grid = Image.open(path).convert("RGB")
        height = expected[0].height
        rows = (len(expected) + 1) // 2
        if grid.size != (660, rows * (height + 64) + (rows + 1) * 20):
            return ["Contact-sheet dimensions do not match the requested layout"]
        for index, reference in enumerate(expected):
            x = (index % 2) * 300 + (index % 2 + 1) * 20
            y = (index // 2) * (height + 64) + (index // 2 + 1) * 20 + 64
            if not label_matches(grid.crop((x, y - 64, x + 300, y)), index):
                return [
                    "Slide labels must be visible, zero-based and paired with the matching thumbnail"
                ]
            crop = grid.crop((x, y, x + 300, y + height))
            error = sum(ImageStat.Stat(ImageChops.difference(crop, reference)).mean) / 3
            if error > 12:
                return ["Rendered slide content or order differs materially"]
    except Exception as exc:
        return ["JPEG contact sheet cannot be decoded: " + str(exc)]
    return []
