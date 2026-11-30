window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["ab5372b3987ca5c2f9dac6591573d0e96946532a064003aea412b165c2ce0225"] = {"text": "#!/bin/sh\nset -eu\nSCRIPT_DIR=$(CDPATH= cd -- \"$(dirname -- \"$0\")\" && pwd)\nexec python -I -B \"$SCRIPT_DIR/verifier_launch.py\"\n"};
