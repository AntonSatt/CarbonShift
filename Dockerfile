FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS source
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/

# The web app: docker build --target web
FROM source AS web
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir ".[web]" && pip uninstall -y pip
USER 10001
EXPOSE 8000
CMD ["uvicorn", "carbonshift.web.app:app", "--host", "0.0.0.0", "--port", "8000"]

# The command line, built by default
FROM source AS cli
RUN pip install --no-cache-dir .
ENTRYPOINT ["carbonshift"]
