# C-PLANT

C-PLANT is a mobile-first plant health frontend with a small authentication API. The UI is vanilla JavaScript with Vite; the API is Node.js/Express.

## Local setup

1. Copy `.env.example` to `.env`. The example values are for local development; replace them for any shared deployment.
2. Install the API dependencies: `npm run api:install`.
3. Start the local services and API: `npm run db:up` (Docker Desktop must be running). PostgreSQL/PostGIS migrations run when the API starts.
4. In another terminal, start the frontend: `npm run dev` and open the Vite URL.

The default local stack provides PostgreSQL with PostGIS, Redis, and Adminer at `http://localhost:8080` for browser-based database viewing. The API health endpoint at `/api/health` reports connection status. PostgreSQL stores accounts, refresh sessions, and hashed email-code challenges. Object storage and ChromaDB are not started by the default auth stack; configure an available S3-compatible service and Chroma deployment separately when those features are implemented.

Registration and sign-in use a six-digit one-time code emailed to the account address. Codes are hashed in PostgreSQL, expire after five minutes, and allow up to five attempts. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, and `SMTP_FROM` in `.env`; email delivery is required for authentication. Passwords use bcrypt, auth attempts are rate limited, and successful verification issues a short-lived access token and rotating HttpOnly refresh cookie.

The sample compose credentials and encryption key are for local use only. Use unique generated secrets, HTTPS, restricted database/object-storage ports, and production-grade secret storage before deploying. Do not use the example credentials in a shared environment.
