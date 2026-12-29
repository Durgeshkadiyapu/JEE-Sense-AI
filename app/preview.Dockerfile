FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN npm install --global pnpm@11.25.0 && pnpm install --frozen-lockfile --ignore-scripts
COPY frontend/ ./
RUN pnpm run build

FROM python:3.13-slim-bookworm
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
RUN pip install --no-cache-dir fastapi==0.141.1 pydantic-settings==2.15.0 pillow==12.3.0 'google-auth[requests]==2.63.7' httpx==0.28.1 'psycopg[binary]==3.3.4' uvicorn==0.52.1
COPY app/ app/
# The shared scoring code expects maps. The preview has no private question IDs.
RUN for name in revision_items solution_checks question_guides tutor_exclusions; do \
    printf '{}\n' > "app/api/v1/endpoints/$name.json"; done
COPY scripts/syllabus_seed.json scripts/
COPY frontend/public/assets/home/DMSans_400Regular.ttf frontend/public/assets/home/
COPY --from=web /web/dist frontend/dist
USER 10001
CMD ["sh", "-c", "exec uvicorn app.preview:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log --proxy-headers --forwarded-allow-ips='*'"]
