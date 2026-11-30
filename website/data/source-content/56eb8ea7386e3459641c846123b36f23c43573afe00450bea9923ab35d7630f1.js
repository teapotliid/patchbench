window.PATCHBENCH_SOURCE = window.PATCHBENCH_SOURCE || {};
window.PATCHBENCH_SOURCE["56eb8ea7386e3459641c846123b36f23c43573afe00450bea9923ab35d7630f1"] = {"text": "FROM python:3.11-slim\nENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1\nRUN apt-get update && apt-get install -y --no-install-recommends ca-certificates file procps strace && apt-get clean\n"};
