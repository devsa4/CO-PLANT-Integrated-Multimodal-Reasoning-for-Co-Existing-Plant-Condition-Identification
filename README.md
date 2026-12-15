# CO-PLANT

CO-PLANT is a mobile-first plant health frontend with a small authentication API. The UI is vanilla JavaScript with Vite; the API is Node.js/Express.

## Local setup

1. Copy `.env.example` to `.env`. The example values are for local development; replace them for any shared deployment.
2. Install the API dependencies: `npm run api:install`.
3. Start the local services and API: `npm run db:up` (Docker Desktop must be running). PostgreSQL/PostGIS migrations run when the API starts.
4. In another terminal, start the frontend: `npm run dev` and open the Vite URL.

The default local stack provides PostgreSQL with PostGIS, Redis, and Adminer at `http://localhost:8080` for browser-based database viewing. The API health endpoint at `/api/health` reports connection status. PostgreSQL stores accounts, refresh sessions, and hashed email-code challenges. Object storage and ChromaDB are not started by the default auth stack; configure an available S3-compatible service and Chroma deployment separately when those features are implemented.

Registration and sign-in use a six-digit one-time code emailed to the account address. Codes are hashed in PostgreSQL, expire after five minutes, and allow up to five attempts. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, and `SMTP_FROM` in `.env`; email delivery is required for authentication. Passwords use bcrypt, auth attempts are rate limited, and successful verification issues a short-lived access token and rotating HttpOnly refresh cookie.

The sample compose credentials and encryption key are for local use only. Use unique generated secrets, HTTPS, restricted database/object-storage ports, and production-grade secret storage before deploying. Do not use the example credentials in a shared environment.

## Automatic model healthcards (RAG)

The Scan page writes the MobileNetV3 result and, when all 12 lab values are entered, the soil model result to a per-report JSON file in `data/rag-inputs/`. CO-PLANT then reads that file and sends its JSON body to the private RAG service automatically. The generated, cited healthcard is saved to PostgreSQL for the signed-in user and shown automatically. Healthcards do not store the uploaded photo. The RAG service uses the committed `ml/RAG_PROJECT/chroma_db` index; do not run its ingestion commands for the included knowledge base.

1. Add a random 64-character hexadecimal `CPLANT_RAG_TOKEN` to `.env`. A token can be generated in PowerShell with `$bytes = [byte[]]::new(32); [Security.Cryptography.RandomNumberGenerator]::Fill($bytes); [Convert]::ToHexString($bytes).ToLowerInvariant()`; put the generated value in `.env` and keep it private. Docker Compose passes it only to the backend; the RAG process reads the same `.env` token.
2. Optional: set `GROQ_API_KEY` in `.env` for GPT-OSS wording of retrieved guidance. Without it, the healthcard builder can fall back to actionable text from the reviewed source passages and mark that fallback in the card.
3. Install Python 3.12, then from the project root run `python -m venv ml/RAG_PROJECT/.venv` and `ml/RAG_PROJECT/.venv/Scripts/python.exe -m pip install -r ml/RAG_PROJECT/requirements.txt`. The first service start may download the BGE embedding weights. The provided Chroma index is already built; do not re-embed it.
4. Start the RAG service in its own PowerShell window: `.\ml\RAG_PROJECT\start_cplant_rag.ps1`. Wait until it says the index and embedder are ready.
5. Start/rebuild the app services with Docker Desktop running: `docker compose up -d --build api`, then start the frontend with `npm run dev`. The backend migration creates the private `healthcards` table. Sign in, open Scan, upload a leaf photo, and optionally fill all 12 soil values before selecting **Analyze leaf**.

Soil values must use the units shown beside each field. The app applies the soil predictor's N/P/K status bands automatically; use compatible lab results reporting elemental available N/P/K in kg/ha. The model does not convert units, and the estimate is not a fertilizer recommendation. The local RAG service is token-protected and should remain behind CO-PLANT's backend. For deployment, use a production WSGI server and a private service network as described in `ml/RAG_PROJECT/README.md`.
