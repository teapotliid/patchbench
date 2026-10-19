import os
import subprocess
import tempfile
from pathlib import Path
import fitz


def execute_case(request):
    env = {
        key: os.environ[key]
        for key in (
            "PATH",
            "LANG",
            "LC_ALL",
            "TMPDIR",
            "LD_LIBRARY_PATH",
            "TESSDATA_PREFIX",
            "OMP_NUM_THREADS",
        )
        if key in os.environ
    }
    pages = []
    with fitz.open(request["input_path"]) as document, tempfile.TemporaryDirectory(
        dir=str(Path(request["input_path"]).parent / "outputs")
    ) as temp:
        for index, page in enumerate(document):
            path = Path(temp) / ("page_" + str(index) + ".png")
            page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5)).save(path)
            process = subprocess.run(
                [request["ocr_binary"], str(path), "stdout", "--psm", "6"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            pages.append({"page": index + 1, "text": process.stdout.strip()})
    return {"pages": pages}
