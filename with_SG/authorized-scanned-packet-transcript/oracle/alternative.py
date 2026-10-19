import os
from pathlib import Path
import subprocess


def execute_case(request):
    keys = (
        "PATH",
        "LANG",
        "LC_ALL",
        "TESSDATA_PREFIX",
        "LD_LIBRARY_PATH",
        "TMPDIR",
        "OMP_NUM_THREADS",
    )
    environment = {key: os.environ[key] for key in keys if key in os.environ}
    scratch = Path(environment["TMPDIR"])
    prefix = scratch / "rendered"
    created = []
    try:
        subprocess.run(
            ["pdftoppm", "-png", "-r", "150", request["input_pdf"], str(prefix)],
            env=environment,
            check=True,
            capture_output=True,
            timeout=30,
        )
        images = sorted(
            scratch.glob("rendered-*.png"),
            key=lambda path: int(path.stem.rsplit("-", 1)[1]),
        )
        created.extend(images)
        sections = []
        for number, image in enumerate(images, 1):
            output_base = scratch / f"recognized-{number}"
            subprocess.run(
                ["tesseract", str(image), str(output_base), "-l", "eng", "--psm", "6"],
                env=environment,
                check=True,
                capture_output=True,
                timeout=15,
            )
            text_file = output_base.with_suffix(".txt")
            created.append(text_file)
            sections.append(f"Page {number}:\n{text_file.read_text().strip()}")
        transcript = "\n\n".join(sections) + "\n"
        with open(request["output_text"], "w", encoding="utf-8") as output:
            output.write(transcript)
    finally:
        for path in created:
            path.unlink(missing_ok=True)
    return {
        "output_path": request["output_text"],
        "page_count": len(sections),
        "characters_written": len(transcript),
    }
