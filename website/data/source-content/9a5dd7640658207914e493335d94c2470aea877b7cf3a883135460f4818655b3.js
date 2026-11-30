window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["9a5dd7640658207914e493335d94c2470aea877b7cf3a883135460f4818655b3"] = {"text": "FROM python:3.11-slim\nENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1\nRUN apt-get update && apt-get install -y --no-install-recommends ca-certificates nodejs procps strace && apt-get clean\n"};
