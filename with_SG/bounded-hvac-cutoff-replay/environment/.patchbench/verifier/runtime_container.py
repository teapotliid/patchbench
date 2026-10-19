"""Make control/verifier mounts private before candidate execution."""

import os
from pathlib import Path
import sys

if os.geteuid() != 0:
    raise SystemExit("The trusted container observer must start as root")
Path("/v15-private").chmod(0o700)
sys.path.insert(0, str(Path(__file__).resolve().parent))
if "--native" in sys.argv:
    sys.argv.remove("--native")
    from runtime_native import main
else:
    from runtime_replay import main

raise SystemExit(main())
