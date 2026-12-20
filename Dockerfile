FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates tesseract-ocr tesseract-ocr-eng fonts-dejavu-core libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m decklens && mkdir -p cache && chown -R decklens:decklens /app && sed -i 's/\r$//' run.sh && chmod +x run.sh
USER decklens
ENV HOST=0.0.0.0 OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=2
# Build the index at image build time so App Service's startup probe isn't blocked by it.
RUN python prepare.py
VOLUME /app/cache
EXPOSE 3000
CMD ["sh","-c","if [ ! -s cache/local.ivf ]; then python bootstrap.py || exit 1; fi; exec ./run.sh"]
