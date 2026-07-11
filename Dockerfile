ARG MINERU_IMAGE=mineru:latest
FROM ${MINERU_IMAGE}
LABEL org.opencontainers.image.title="MinerU Archival GUI" org.opencontainers.image.description="A one-document-at-a-time local web interface for MinerU" org.opencontainers.image.licenses="Apache-2.0"
WORKDIR /app
COPY app.py /app/app.py
COPY static /app/static
ENV MINERU_GUI_DATA=/data PYTHONUNBUFFERED=1
EXPOSE 8080
ENTRYPOINT ["/bin/bash", "-lc"]
CMD ["exec python3 -m uvicorn app:app --host 0.0.0.0 --port 8080"]
