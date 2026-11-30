window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["82153238f125412cd6bb73b03b6da5ac65dda3f09b4abed0af8436d04994bc01"] = {"text": "#!/bin/sh\n# Deterministic harness shell; task commands and their effects remain captured.\nexport HISTFILE=/dev/null INPUTRC=/dev/null\nexec /usr/bin/bash --noprofile --norc --noediting \"$@\"\n"};
