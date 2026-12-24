FROM python:3.13-slim
WORKDIR /repo
COPY ferramentas/requisitos.txt /tmp/requisitos.txt
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r /tmp/requisitos.txt
ENV PYTHONDONTWRITEBYTECODE=1
USER 1000
ENTRYPOINT ["python"]
