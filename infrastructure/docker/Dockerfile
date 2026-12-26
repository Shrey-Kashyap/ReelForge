FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core libsndfile1 libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /studio
COPY services/render-agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services services
COPY assets assets
USER 10001
ENTRYPOINT ["python","-u","services/render-agent/agent.py"]
