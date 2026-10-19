FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates procps strace && apt-get clean
RUN pip install --no-cache-dir astropy==8.0.1 numpy==2.4.6
