FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /repo
COPY ferramentas/requisitos.txt /tmp/requisitos.txt
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r /tmp/requisitos.txt
ENV PYTHONDONTWRITEBYTECODE=1
USER 1000
ENTRYPOINT ["python"]
