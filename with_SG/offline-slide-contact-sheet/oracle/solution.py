import os
import sys
import tempfile
import subprocess
from pathlib import Path


def execute_case(request):
    sys.path.insert(0, request["skill_scripts"])
    import thumbnail

    with tempfile.TemporaryDirectory(dir=request["output_dir"]) as scratch:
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
                "XDG_CONFIG_HOME": scratch + "/config",
                "XDG_CACHE_HOME": scratch + "/cache",
                "XDG_DATA_HOME": scratch + "/data",
                "FONTCONFIG_FILE": request["fontconfig_path"],
                "GSETTINGS_BACKEND": "memory",
            }
        )
        command = [
            "soffice",
            "-env:UserInstallation=" + (folder / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            scratch,
            request["input_path"],
        ]
        subprocess.run(command, env=env, capture_output=True, text=True, check=True)
        pdf = folder / (Path(request["input_path"]).stem + ".pdf")
        subprocess.run(
            ["pdftoppm", "-jpeg", "-r", "100", str(pdf), str(folder / "slide")],
            env=env,
            capture_output=True,
            check=True,
        )
        images = sorted(folder.glob("slide-*.jpg"))
        paths = thumbnail.create_grids(
            images,
            request["columns"],
            300,
            Path(request["output_dir"]) / "contact_sheet.jpg",
        )
    return {"grids": paths, "slide_count": len(images)}
