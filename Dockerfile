# Image Docker de Bug Predictor : l'interface Streamlit, l'API REST et le modèle, prêts à lancer.
#   docker build -t bug-predictor .
#   docker run -p 8501:8501 -v bug_predictor_data:/app/instance bug-predictor              (interface)
#   docker run -p 8000:8000 -v bug_predictor_data:/app/instance bug-predictor \
#          uvicorn app.api:app --host 0.0.0.0 --port 8000                                  (API REST)
# Les données brutes, le notebook et l'entraînement ne sont pas dans l'image : seul le modèle entraîné y est.
FROM python:3.13-slim

# git : nécessaire pour l'import d'un dépôt par son lien (US3)
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BUG_PREDICTOR_DB=/app/instance/bug_predictor.db

WORKDIR /app

# Les dépendances d'abord : cette couche reste en cache tant que requirements.txt ne change pas
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ app/
COPY core/ core/
COPY pipeline/ pipeline/
COPY utils/ utils/
COPY data/modele/ data/modele/
COPY .streamlit/ .streamlit/

# Utilisateur sans privilèges ; la base SQLite vit dans un volume pour survivre aux redémarrages
RUN useradd --create-home --uid 1000 bugpredictor \
    && mkdir -p /app/instance \
    && chown -R bugpredictor /app/instance
USER bugpredictor
VOLUME ["/app/instance"]

EXPOSE 8501 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

CMD ["streamlit", "run", "app/interface_utilisateur.py", \
     "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
