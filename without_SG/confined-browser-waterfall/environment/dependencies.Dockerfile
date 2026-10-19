FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates chromium procps strace && apt-get clean
RUN pip install --no-cache-dir playwright==1.62.0 'Pillow==11.2.1'
