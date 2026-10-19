FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates fonts-dejavu-core poppler-utils procps strace tesseract-ocr tesseract-ocr-eng && apt-get clean
RUN pip install --no-cache-dir 'Pillow' 'PyMuPDF' 'pdf2image' 'pytesseract' 'reportlab'
