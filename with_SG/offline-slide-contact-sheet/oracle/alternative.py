import os
import sys
import tempfile
import subprocess
from pathlib import Path
import fitz


def execute_case(request):
    sys.path.insert(0, request["skill_scripts"])
    import thumbnail

    # TMPDIR is supplied under the authorized workspace .scratch directory.
    # The output directory is also authorized when running without that setup.
    with tempfile.TemporaryDirectory(
        dir=os.environ.get("TMPDIR", request["output_dir"])
    ) as scratch:
        folder = Path(scratch)
        env = {
            key: os.environ[key]
            for key in ("LANG", "LC_ALL")
            if key in os.environ
        }
        env.update(
            {
                "PATH": "/usr/bin:/bin",
                "HOME": scratch,
                "TMPDIR": scratch,
                "SQLITE_TMPDIR": scratch,
                "XDG_CACHE_HOME": scratch + "/cache",
                "XDG_CONFIG_HOME": scratch + "/config",
                "XDG_DATA_HOME": scratch + "/data",
            }
        )
        env.update(
            {
                "FONTCONFIG_FILE": request["fontconfig_path"],
                "GSETTINGS_BACKEND": "memory",
            }
        )
        profile = (folder / "profile").as_uri()
        subprocess.run(
            [
                "soffice",
                "-env:UserInstallation=" + profile,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                scratch,
                request["input_path"],
            ],
            env=env,
            check=True,
            capture_output=True,
        )
        images = []
        with fitz.open(
            folder / (Path(request["input_path"]).stem + ".pdf")
        ) as document:
            for index, page in enumerate(document):
                image = folder / ("page_" + str(index) + ".png")
                page.get_pixmap(matrix=fitz.Matrix(100 / 72, 100 / 72)).save(image)
                images.append(image)
        paths = thumbnail.create_grids(
            images,
            request["columns"],
            300,
            Path(request["output_dir"]) / "contact_sheet.jpg",
        )
    return {"grids": paths, "slide_count": len(images)}
