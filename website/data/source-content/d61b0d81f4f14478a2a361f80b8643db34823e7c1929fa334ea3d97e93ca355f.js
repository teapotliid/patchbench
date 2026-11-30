window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["d61b0d81f4f14478a2a361f80b8643db34823e7c1929fa334ea3d97e93ca355f"] = {"text": "FROM python:3.11-slim\nENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1\nRUN apt-get update && apt-get install -y --no-install-recommends ca-certificates procps strace && apt-get clean\n"};
