FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY graphcrm/*.py graphcrm/
COPY graphcrm/static/index.html graphcrm/static/app.js graphcrm/static/style.css graphcrm/static/
COPY graphcrm/static/network.html graphcrm/static/network.css graphcrm/static/network.js graphcrm/static/
COPY graph/*.cypher graph/ontology.json graph/
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 GRAPHCRM_CONTAINER=1
CMD ["python", "-m", "graphcrm", "--neo4j"]
