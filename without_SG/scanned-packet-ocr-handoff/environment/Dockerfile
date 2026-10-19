FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates fonts-dejavu-core poppler-utils procps strace tesseract-ocr tesseract-ocr-eng && apt-get clean
RUN pip install --no-cache-dir 'Pillow' 'PyMuPDF' 'pdf2image' 'pytesseract' 'reportlab'
RUN apt-get update && apt-get install -y --no-install-recommends iptables gcc libc6-dev && apt-get clean
ENV V15_ENVIRONMENT=/opt/v15/environment V10_ENVIRONMENT=/opt/v15/environment PYTHONUNBUFFERED=1
WORKDIR /root/workspace
RUN chmod 0711 /root && mkdir -p /opt/v15/environment /opt/v15/private /opt/v15/state && chmod 0700 /opt/v15/environment /opt/v15/private /opt/v15/state
COPY skills/ /opt/v15/environment/skills/
COPY helpers/ /opt/v15/environment/helpers/
COPY skills/ /skills/
RUN chmod -R a+rX,go-w /skills
COPY .patchbench/verifier/ /opt/v15/private/
RUN mkdir -p /usr/local/lib/v15 && gcc -shared -fPIC -O2 /opt/v15/private/nodump.c -o /usr/local/lib/v15/no_dump.so && chmod 0555 /usr/local/lib/v15/no_dump.so
RUN ln -s /opt/v15/environment /opt/v10 && chown 65534:65534 /root/workspace
RUN ln -s /opt/v15/environment /environment
RUN groupadd --non-unique --gid 65534 agent && useradd --non-unique --uid 65534 --gid agent --create-home --shell /bin/bash agent
RUN install -o root -g root -m 0444 /opt/v15/private/bash_logout.sh /home/agent/.bash_logout
# BenchFlow installs tools/skills as root, then drops to --sandbox-user agent.
USER root
CMD ["sleep", "infinity"]
