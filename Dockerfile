FROM python:3.13-slim
WORKDIR /app
COPY graphcrm/ graphcrm/
COPY graph/ graph/
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 GRAPHCRM_CONTAINER=1
CMD ["python", "-m", "graphcrm", "--neo4j"]
