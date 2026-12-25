FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.13-slim-bookworm
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PRODUCTION=1 PORT=8000
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check && useradd -M -u 10001 twiggy
COPY app app
COPY migrations migrations
COPY alembic.ini .
COPY --from=ui /ui/dist web/dist
RUN PRODUCTION=0 python -c "from app.seed import data,URL; import urllib.request; urllib.request.urlretrieve(URL,'twiggy.zip'); data()"
USER twiggy
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=6s --start-period=60s CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health',timeout=5)"
CMD ["sh","-ec","alembic upgrade head && python -m app.seed && exec uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log"]

