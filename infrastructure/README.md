# Infrastructure

- **Local:** `docker-compose.yml` at the repo root (PostgreSQL + pgvector, Redis; API and web under
  the `app` profile). Images: `apps/api/Dockerfile`, `apps/web/Dockerfile`.
- **Target hosting (planned):** Vercel for the web app; container hosting for the API and workers;
  managed PostgreSQL with pgvector; managed Redis; S3-compatible object storage.
- **CI:** `.github/workflows/ci.yml` runs lint, typecheck, tests and build, and API integration tests
  against service containers.
