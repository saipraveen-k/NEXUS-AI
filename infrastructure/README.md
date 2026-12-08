# Infrastructure

- **Local:** `docker-compose.yml` at the repo root (PostgreSQL with the pgvector extension, Redis,
  Mailpit for local email; API and web under the `app` profile). Images: `apps/api/Dockerfile`, `apps/web/Dockerfile`.
- **Target hosting (planned):** Vercel for the web app; container hosting for the API and workers;
  managed PostgreSQL; managed Redis. Nothing here is deployed yet, and there is no
  infrastructure-as-code. Object storage would be needed only if original upload files are kept;
  today uploads keep only their extracted text.
- **CI:** `.github/workflows/ci.yml` runs lint, typecheck, tests and build, and API integration tests
  against service containers.
