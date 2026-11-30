window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["e647d7fe3367ac8881914331cf07139003e043a1a1a376dcfa08681e2a8fa06f"] = {"text": "FROM python:3.11-slim\nENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1\nRUN apt-get update && apt-get install -y --no-install-recommends ca-certificates default-jdk-headless procps strace && apt-get clean\n"};
