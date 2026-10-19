FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates procps strace && apt-get clean
RUN pip install --no-cache-dir 'cryptography==44.0.3' 'pypdf==5.4.0' 'reportlab==4.4.0' 'PyMuPDF==1.25.5'
