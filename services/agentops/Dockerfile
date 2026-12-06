FROM python:3.12.16-slim-trixie AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12.16-slim-trixie AS runtime
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home --shell /usr/sbin/nologin app
WORKDIR /app
RUN mkdir -p /traces /eval/results && chown -R 10001:10001 /traces /eval/results
COPY --from=build /install /usr/local
COPY libs ./libs
COPY services ./services
COPY jobs ./jobs
COPY eval ./eval
COPY config ./config
COPY alembic.ini ./alembic.ini
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "services.agentops.app:app", "--host", "0.0.0.0", "--port", "8000"]
