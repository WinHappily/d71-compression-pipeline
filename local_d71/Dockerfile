FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends wget ca-certificates libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "jupyterlab==4.6.6"
WORKDIR /workspace
