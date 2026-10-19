"""Public fixed project driver: run the submitted installer/report program."""
from pathlib import Path
import subprocess
import sys

project, request, result = map(Path, sys.argv[1:4])
subprocess.run([sys.executable, "-B", str(project / "build_report.py"),
                str(request), str(result)], check=True)
