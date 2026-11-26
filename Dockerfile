FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

# CPU-only PyTorch keeps the image small
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY backend ./backend
COPY templates ./templates
COPY static ./static
COPY knowledge ./knowledge
COPY models ./models
COPY reports ./reports
COPY scripts ./scripts
COPY database ./database
COPY supabase ./supabase

RUN useradd --create-home appuser && mkdir -p /app/data && chown appuser /app/data
USER appuser
VOLUME ["/app/data"]
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:5000/api/health')"
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "2", "--timeout", "120", "backend.app:create_app()"]
