FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates procps strace && apt-get clean
RUN pip install --no-cache-dir 'PyMuPDF==1.25.5' 'pdfplumber==0.11.6' 'reportlab==4.4.0'
