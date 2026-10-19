FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates procps strace && apt-get clean
RUN pip install --no-cache-dir 'pymatgen==2026.5.4' 'pymatgen-core==2026.8.30' 'numpy==2.4.6' 'scipy==1.17.1' 'spglib==2.7.0' 'monty==2026.7.16'
