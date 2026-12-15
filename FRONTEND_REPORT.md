# CO-PLANT Frontend Guide

## What this report covers

This guide describes the frontend that is present in the repository: its screens, how they work, the technologies they use, where they keep information, and how they connect to the backend and model services. “Frontend” means the part that runs in a browser and that a grower sees and uses. The backend and machine-learning services are described only where the browser talks to them.

## In a few words

CO-PLANT is a mobile-friendly web app for checking leaves and soil, keeping field notes, viewing shared grower reports, and accessing an agricultural assistant screen. It is built with plain JavaScript, HTML templates, and CSS, bundled by Vite. It is not built with React, Angular, or Vue.

## Tech stack

| Part | What is used | In everyday language |
| --- | --- | --- |
| Page structure | HTML (`index.html`) | The starting page and the empty place where the app is drawn. |
| App behavior | Modern JavaScript modules | The code that draws screens, responds to clicks, stores notes, and calls services. |
| Styling | CSS (`style.css`, `auth.css`, `brand.css`) | Colors, spacing, layouts, responsive behavior, and animation. |
| Local development/build | Vite 8 | Starts the frontend during development and packages it for deployment. |
| Interactive map | Leaflet 1.9 | Displays a draggable, zoomable map and its markers. Map tiles come from OpenStreetMap. |
| Other map packages | MapLibre GL and `@maplibre/maplibre-gl-leaflet` are listed as dependencies | The current map page imports Leaflet; these other packages are not used by the inspected frontend source. |
| Browser storage | `localStorage`, `sessionStorage`, IndexedDB | Saves preferences and notes in the browser, either across visits or just for the current browser session; IndexedDB stores photo files. |
| Browser APIs | File input, geolocation, visual viewport, fetch, timers | Lets the app select photos, ask for location, adapt to the phone keyboard, and communicate with services. |
| Translation | MyMemory translation API | Requests English-to-Hindi translations when the Hindi control is used. |

The app is a single-page application: the browser loads one HTML page, and JavaScript swaps the visible screen as the URL hash changes (for example, `#scan` or `#journal`). Vite proxies `/api` requests to the local backend at `http://localhost:3000` during development.

## How the app is organized

- `index.html` creates the app mount point, page title, mobile viewport settings, and Hindi/English button.
- `src/main.js` is the entry point. It chooses the screen, renders the shared top bar and bottom navigation, handles sign-in state, switches language, and mounts each screen's click handlers.
- `src/pages/` contains one module for each screen: Scan, Journal, Map, Assistant, Login, Register, and Verify.
- `src/components/BrandLogo.js` creates the shared logo and loading mark.
- `src/data/fieldJournal.js` reads and writes local journal records.
- `src/data/scanPhotos.js` stores and retrieves photo files in browser IndexedDB.
- `src/assets/` contains the logo artwork, crop illustrations, and page imagery.
- The three CSS files provide general layout, account-screen styles, and branding styles. Leaflet's own CSS is imported by the map page.

Most screen markup is built as HTML strings and put into the page with `innerHTML`. Each page then attaches event listeners to its buttons and forms. In practical terms, JavaScript redraws the screen when the user navigates, and wires up the controls after drawing it.

## Screens and what they do

### 1. Scan / home (`#scan`)

This is the main landing screen. It lets a grower:

- Choose Tomato, Maize, Rice, or another crop.
- Select or take a JPG, PNG, or WEBP leaf photo (the form says up to 10 MB), preview it, or remove it.
- Add a short written observation and use quick tags such as yellowing, spots, wilting, pests, and dry soil.
- Submit the photo to `/api/scan`. The frontend sends it as form data, waits up to about two minutes, and shows the returned prediction and model score. The page describes the prediction as preliminary, not a confirmed diagnosis.
- Save the photo and field notes on this device for the local journal. The photo file goes into IndexedDB; its related record and notes go into `localStorage`.
- Enter all 12 soil measurements and request `/api/soil-predict`. The frontend checks that the fields are present and valid, then shows the model's fertility result, nutrient statuses, and influences. The interface warns that results depend on compatible units and are not fertilizer prescriptions.
- If signed in, request a sourced healthcard through `/api/healthcards`; the card can include diagnosis, soil interpretation, concerns, actions, follow-up, and cited sources. The page can also retrieve the user's latest saved card.
- Mark three routine field-check tasks complete. Their state is saved on this device.
- Browse rotating field tips and shortcuts to the other screens.

The leaf scan and soil estimate call backend/model endpoints; those models do not run in the browser. The frontend displays their responses.

### 2. Plant journal (`#journal`)

The journal reads field-check records from this browser's `localStorage`. It can:

- Show total checks and checks with soil readings.
- Filter records by crop.
- Display crop, date, photo availability, notes, readings, and a diagnosis summary.
- Export the journal records as a downloadable JSON file.
- Show a selected soil metric over time when enough readings have been saved. Otherwise it explains that more readings are needed.
- Pass a summary of local notes to the Assistant screen for the current browser session.

The current journal source explicitly says the readings stay on this device. It is a local browser journal, not a cloud-synced journal.

### 3. Community map (`#map`)

This screen combines an interactive map with reports returned by the backend. It provides:

- A map centered on India, with zoom, pan, location, and report-pin selection controls.
- OpenStreetMap background tiles displayed by Leaflet. The page loads an India boundary GeoJSON file to help constrain map/report interactions.
- Filters for crop, time period, and area; a refresh button; and periodic report refresh while the page is open.
- A report feed, map pins/heat visualization, and summaries of issues, crop, status, and reporting activity.
- A report form with crop, field status, issue, area, notes, and a location. Posting requires sign-in and explicit consent to share an approximate pin. The UI says the shared coordinate is rounded to about 1 km; showing the user's name is optional.
- Links to India's National Pest Surveillance System and ISRO's Bhuvan portal.

The frontend fetches reports from `/api/community/reports` and posts new ones to the same endpoint. Reports are presented as unverified community observations. An empty area does not mean there is no crop problem there; the page says government surveillance data is not connected to this map.

### 4. Assistant (`#assistant`)

The screen includes example question buttons, a text box, and an option to attach field-note summaries. Attached summaries come from the local journal and are held in `sessionStorage` for the current session. The current submit handler shows the typed question and a message saying the sourced assistant service is not connected yet. So the interface exists, but sending a question does not currently produce an AI/agricultural answer.

### 5. Sign in, register, and verify (`#login`, `#register`, `#verify`)

- Registration collects a name, email, and password, then asks the backend to send a six-digit email code.
- Sign-in also starts an email-code challenge.
- Verify submits the code and then sets the access token/user state in the running app.
- Challenge details and the email are kept temporarily in `sessionStorage` so the verify screen can continue the flow.
- The app refreshes an existing session through `/api/auth/refresh` on startup. Authenticated API calls send a bearer access token; refresh/logout also use browser credentials for the HttpOnly cookie.

The frontend does not store the password as a remembered preference. Account creation, password checking, code email, and token issuance belong to the backend.

## How data moves

1. A user interacts with a screen in the browser.
2. JavaScript validates simple input and either updates the page or calls a service with `fetch`.
3. Small preferences and journal metadata stay in browser storage. Selected photos stay in IndexedDB.
4. Authentication, community reports, scan predictions, soil predictions, and generated healthcards are requested from backend endpoints.
5. The frontend displays the returned data. It does not implement the plant/soil prediction model itself.

## Where information is stored

| Information | Browser/service location |
| --- | --- |
| Journal entries and soil readings | `localStorage` on this device (up to 100 entries in the helper). |
| Scan photo blobs | IndexedDB on this device, associated with a journal record. |
| Routine checkboxes | `localStorage` on this device. |
| Language preference and cached translations | `localStorage` on this device. |
| Sign-in challenge and temporary Assistant context | `sessionStorage`, which is scoped to the browser tab/session. |
| Account, auth sessions, community reports, saved healthcards | Backend/database, according to the README and API behavior. |

Browser data can be cleared by the user or browser, and this frontend does not show a cross-device sync feature for journal data. The README says healthcards are saved for signed-in users and do not store the uploaded photo.

## Design, mobile use, and accessibility

The UI is designed mobile-first. It has a bottom navigation bar, crop buttons, cards, a photo upload area, and layouts that adapt to screen size. The navigation position follows the visual viewport so it can remain usable when a mobile keyboard opens. CSS also provides transitions, loading indicators, backgrounds, and responsive layouts.

The markup uses labels for many fields, accessible names for icon-only buttons, status/live regions for results and errors, and `aria-current` on the active navigation item. The page has a Hindi toggle; translations are requested as text from an external translation service and cached. Some content is intentionally skipped by the translation routine, and failures are silently ignored, so Hindi coverage can be incomplete when translation requests fail.

## Q&A

**Is this built with React?**  
No. It uses browser JavaScript modules and HTML strings, with Vite for development and builds.

**Does the browser run the AI models?**  
No. It sends a leaf image or soil values to backend endpoints, and displays the returned model result. The healthcard flow also asks the backend to prepare a sourced card.

**Does the journal sync across devices?**  
The inspected journal implementation saves entries in local browser storage. No journal sync flow is visible in the frontend.

**Does the Assistant answer questions today?**  
Not from the current frontend. It accepts input and shows a message that the sourced assistant service is not connected yet.

**Are map reports confirmed disease outbreaks?**  
No. The app labels them unverified grower observations and uses approximate map pins. The map's summaries describe the reports it received, not all farms or official surveillance.

**What happens to a scan photo?**  
The browser submits it for leaf analysis and saves a local copy in IndexedDB for the local journal. The README says generated healthcards do not retain the uploaded photo.

**Can the app work without the backend?**  
Some interface functions and local journal features can. Sign-in, server-backed scans, soil analysis, community reports, and saved healthcards need their relevant services available.

**How does Hindi work?**  
The UI asks an external translation API to translate eligible visible text and caches successful results in the browser. It is not a separately authored Hindi interface.

## Practical limitations to keep in mind

- Journal records and scan photos are tied to the current browser/device unless separately exported; exporting the journal downloads JSON records.
- Assistant chat is a placeholder until its sourced answering service is connected.
- Prediction values are model outputs and need appropriate interpretation; the UI itself warns against treating them as confirmed diagnoses or fertilizer recommendations.
- Community-map conclusions depend on growers choosing to share reports. They are not official surveillance and do not establish that an area is safe or affected.
- Hindi translation needs internet access to the translation service and may be partial.
- Map imagery depends on network access to OpenStreetMap tiles; report data depends on the CO-PLANT API.

## Main frontend files

- [`index.html`](index.html)
- [`src/main.js`](src/main.js)
- [`src/pages/ScanPage.js`](src/pages/ScanPage.js)
- [`src/pages/JournalPage.js`](src/pages/JournalPage.js)
- [`src/pages/MapPage.js`](src/pages/MapPage.js)
- [`src/pages/AssistantPage.js`](src/pages/AssistantPage.js)
- [`src/pages/LoginPage.js`](src/pages/LoginPage.js), [`src/pages/RegisterPage.js`](src/pages/RegisterPage.js), [`src/pages/VerifyPage.js`](src/pages/VerifyPage.js)
- [`src/data/fieldJournal.js`](src/data/fieldJournal.js), [`src/data/scanPhotos.js`](src/data/scanPhotos.js)
- [`package.json`](package.json), [`vite.config.js`](vite.config.js)

## Glossary

- **API:** A defined way for the browser to ask another program for data or an action.
- **Backend:** The server-side part of CO-PLANT that handles accounts, data, and model requests.
- **Build:** The optimized files Vite creates for hosting the frontend.
- **Endpoint:** One API address, such as `/api/scan`.
- **IndexedDB:** Browser storage suited to larger structured data, including photo files.
- **Local storage:** Browser storage that usually stays after a tab is closed, until cleared.
- **Session storage:** Browser storage intended for temporary data during a session.
- **Single-page app:** A website that changes screens without loading a new HTML page each time.
- **Vite proxy:** A development convenience that forwards browser API requests to the local backend.

---

# Project and implementation deep dive

The sections below explain the moving parts behind the screens. They describe the repository as it exists and call out where a component is available but optional, or where a screen is still a placeholder.

## Project overview: how the pieces fit together

CO-PLANT has four cooperating layers:

1. **Browser app:** Vite serves the JavaScript, HTML, CSS, pictures, and screen interactions.
2. **Node.js API:** Express receives browser requests, checks access, reads/writes application data, and forwards model requests.
3. **Data services:** PostgreSQL stores users, sessions, community reports, and healthcards. PostGIS adds location-aware storage and spatial indexes. Redis is included in the local Docker stack as an optional service. Adminer provides a browser UI to inspect PostgreSQL.
4. **Python model services:** A MobileNetV3 leaf classifier and soil predictor return model outputs. A separate RAG service finds relevant agricultural source passages and builds a cited healthcard.

For local development, the usual path is: Vite on port 5173 → Express on port 3000 → PostgreSQL/Redis in Docker, plus the Python services when model features are being used. Vite forwards `/api/...` calls to Express, so browser code can use same-origin paths. The API forwards leaf and soil work to the Python model service; the healthcard path can also send the model results to the private RAG service. The Python services are separate processes and are not started by the default Docker Compose auth stack.

```text
Phone or desktop browser
  ├─ Vite frontend (development/build)
  └─ /api calls → Express API
                    ├─ PostgreSQL + PostGIS
                    ├─ Redis (optional service connection)
                    ├─ Python leaf + soil model service
                    └─ Private Python RAG healthcard service
                         └─ Chroma document index + optional Groq wording
```

### What is actually persisted where

- PostgreSQL migrations define user accounts, email-code challenges, refresh sessions, community reports, and healthcards.
- Community report coordinates use PostGIS `GEOGRAPHY(POINT, 4326)` and a spatial index, which is designed for searches and maps involving latitude/longitude.
- The API checks Redis, S3-compatible object storage, and Chroma as optional services. The default README says the auth stack does not start object storage or Chroma. Redis is in Compose, but frontend features do not directly talk to Redis.
- Scan photos are stored locally by the browser and streamed through the API to the leaf model; the API source says it does not persist the uploaded image. The healthcard record contains model outputs and card JSON, not the uploaded photo.
- RAG input JSON files are written under `data/rag-inputs/` for the private service integration, as documented in the project README.

## Frontend: how it was made, and why these choices help

### Vite in plain language

Vite is the frontend development server and build tool. During development it serves the source files, notices edits quickly, and reloads or updates the page without requiring a manual packaging step. For deployment, `vite build` bundles and optimizes the browser files into `dist/`; `vite preview` serves that built output for a local preview. The project uses JavaScript modules and CSS imports that the browser can work with after Vite processes them.

The config binds the development server to port 5173 and proxies `/api` to `localhost:3000`. That means the browser can request `/api/me` from the same origin it loaded the UI from, while Vite relays the request to Express. The long proxy timeout is useful for the slower healthcard/model workflow. Vite is a build/development tool; it is not the application server for production API data.

Why this is a reasonable fit for this project: it keeps a small vanilla-JavaScript app quick to start and bundle, without requiring a UI framework or a separate frontend compilation system. Vite is already used by the project scripts and its production output is static browser assets.

### Screen rendering and navigation

`src/main.js` has a page registry connecting route names to render and mount functions. The browser hash (`#scan`, `#journal`, etc.) selects a page; `hashchange` triggers rendering. The selected module returns markup, which the app inserts into `#app`. The module's `mount()` function then connects form submissions, buttons, and other interactions. Shared navigation, sign-in/sign-out actions, current user, and background videos live in `main.js`.

The UI uses native browser controls where practical: HTML forms, `input type=file`, selects, checkboxes, textareas, and links. This keeps the app light and gives phones native photo chooser/camera affordances. CSS handles the visual design and breakpoints; JavaScript handles state and service calls.

The `escapeHTML()` helpers in pages that print user or server text convert special HTML characters before building markup. This helps prevent user-provided strings from being interpreted as page markup. Static template strings are also used for known UI. As the app grows, a component framework or consistent DOM rendering approach could make larger dynamic screens easier to maintain; the current code is hand-built modules and HTML strings.

### How the scan feature works end to end

1. The Scan screen presents a crop picker, image input, preview, observation field, tags, and optional soil form.
2. The browser checks file type/size and disables analysis until a usable photo is selected.
3. It creates `FormData` and sends the photo to `POST /api/scan`. The browser does not need to know the model server URL.
4. Express streams the multipart request to the Python `/predict` route. The Python service loads the trained MobileNetV3-Large model and returns a diagnosis label and confidence score.
5. The browser displays the prediction and saves the photo blob to IndexedDB plus the crop, observation, and result metadata to localStorage.
6. When signed in, the browser can send the prediction and optional complete 12-field soil profile to `/api/healthcards`. The backend forwards these outputs to the private RAG service, then stores the returned card under the signed-in account.

Soil prediction follows a parallel route: the browser validates all 12 values, calls `/api/soil-predict`, and Express forwards JSON to the Python `/soil/predict` endpoint. The predictor returns a fertility class, a model score, nutrient status, and optional feature contributions. The page explains that the score is not a calibrated probability and that the output is not a fertilizer prescription.

Why put inference behind the API: the browser has one API origin to call, the model server stays private to the application network, and model configuration/secrets do not need to be exposed in JavaScript. The API also puts request size/time limits around photo inference and rate-limits soil/healthcard requests.

### How the map was made

The map page imports **Leaflet** and its CSS. Leaflet creates the map, handles pan/zoom/touch/keyboard input, and places layers. The page uses OpenStreetMap raster tiles for the visible background, plus an India boundary GeoJSON file to draw the outline, keep the view focused, and reject pins outside India. The source comments explain that direct raster tiles are used to avoid a blank canvas if a remote vector map style/worker fails.

The report display is assembled in layers:

- **Base layer:** OpenStreetMap tiles with required contributor attribution.
- **Boundary layer:** India GeoJSON outline, used for drawing and point-in-polygon checks.
- **Report markers:** Leaflet markers/layers for individual shared observations.
- **Heat display:** A browser canvas drawn over the map. For each report location, code projects its latitude/longitude into screen coordinates and paints a radial color gradient. Red/yellow/green indicate reported field status; they are not disease severity or verified outbreak data.
- **Local/selected location marker:** A Leaflet marker for the grower's own current location or chosen report pin. GPS is not requested on initial load unless the browser already indicates permission was granted; explicit buttons can ask for it.
- **Filters/feed/analysis:** The browser requests reports from `/api/community/reports`, filters crop/time/area, and computes descriptive counts for cards and charts. The screen refreshes the report data approximately every 30 seconds while open.

When a grower chooses to post, the location stays in page memory until submission. The browser rounds latitude/longitude to two decimal places (roughly kilometer-scale, varying by latitude) and sends it only after the user checks the location-consent box. The API stores the report and its location. The user can choose to show a name; unchecked reports use the community label. The form and map intentionally call these observations unverified.

Why Leaflet and canvas make sense here: Leaflet supplies map interaction and layer management; the canvas gives this particular screen a simple way to paint soft heat areas without adding a dedicated heatmap library. OpenStreetMap avoids requiring a proprietary map SDK key in the frontend. It still depends on internet access and the OpenStreetMap tile service's usage terms.

### Journal, local browser storage, and export

Journal entries are small JSON objects in localStorage, capped at 100 by the helper. Photo files are too large for localStorage, so the app uses IndexedDB for blobs. When rendering a journal item, it retrieves the referenced photo and builds a temporary object URL for display. Filtering and the soil trend are computed in the browser from the saved records. Export creates a JSON blob, temporarily points a download link at it, clicks the link, and then releases the object URL.

This design avoids sending personal field notes and photos to the server just to review a personal journal. The trade-off is that clearing browser site data or moving to another device will not automatically move those records. The Assistant attachment copies selected note summaries into sessionStorage; it does not upload them, and the current assistant does not call a question-answering endpoint.

### Styling, language, and motion

CSS is split into broad app styles, account/auth styles, and brand styles. The app uses responsive CSS and browser viewport measurements rather than a CSS framework. Motion includes page transitions, animated brand/loading treatments, background videos, and small interaction effects. The page attempts to keep navigation docked as the visual viewport changes on mobile.

The language button changes the document language and asks MyMemory for translations of eligible text nodes. Successful translations are cached locally. It is a dynamic translation layer, so translated text may vary and some text is skipped; it is not a fully reviewed translated copy of every screen.

## Authentication explained: password, one-time email code, JWT, refresh cookie

### Terms in simple language

- **Authentication** asks “who is signing in?”
- **Authorization** asks “is this signed-in person allowed to do this?”
- **Hashing** turns a password or random secret into a one-way value for checking later. A good password hash is deliberately slow to make password guessing more expensive.
- **bcrypt** is a password-hashing method that stores a salted hash, not the original password. CO-PLANT uses `bcryptjs` with work factor 12. During login, `bcrypt.compare()` checks the submitted password against the stored hash.
- **SMTP** is the standard protocol a server uses to hand email to an email provider. Nodemailer is the Node.js library used here to connect to that SMTP server and send the sign-in code.
- **JWT (JSON Web Token)** is a signed token containing a few claims. The signature lets the API detect changes; it does not make the token contents secret. CO-PLANT checks signature, issuer, audience, expiry, and token type.

### Registration and sign-in flow

1. **Register or start sign-in.** The browser sends the form to `/api/auth/register` or `/api/auth/login`. Passwords are sent over the app connection to the backend; they are not stored in localStorage.
2. **Store/check password.** On registration, the server validates name/email/password and stores a bcrypt hash (cost/work factor 12). On login, it loads the account and compares the submitted password with that hash.
3. **Make a six-digit one-time code.** The server generates a random six-digit code, hashes it with SHA-256, and stores only that hash plus expiry and attempt count in PostgreSQL. The code expires after five minutes and has at most five verification attempts.
4. **Send email through SMTP.** Nodemailer uses `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, and `SMTP_FROM` from server environment settings. Port 465 is treated as secure TLS; otherwise the transport requires STARTTLS when configured. The email includes the code and expiry reminder. If email delivery fails during registration, the just-created account is removed so the user is not left with an unusable unverified account.
5. **Return a short-lived challenge JWT.** The API signs a five-minute token with a dedicated challenge secret. The frontend keeps it in sessionStorage while the user enters the code. It is marked `mfa-challenge`, and it is not accepted as an access token.
6. **Verify the code.** The server checks the challenge JWT, checks code format/expiry/attempt count, hashes the submitted code, and compares fixed-length hash bytes using a timing-safe comparison. A successful code is deleted so it cannot be reused.
7. **Issue the access and refresh credentials.** The API returns an access JWT (default lifetime 15 minutes) for bearer authorization and sets a random refresh token in an HttpOnly cookie (default lifetime 14 days). The refresh token itself is stored in PostgreSQL only as a SHA-256 hash.
8. **Use protected features.** The browser sends `Authorization: Bearer <access token>` for protected API actions. Express verifies the access JWT and checks the required token type. For example, posting a community report and saving/retrieving a healthcard require an authenticated user.
9. **Refresh/rotate.** At startup, the browser asks `/api/auth/refresh`; the browser sends the refresh cookie automatically. If valid, the server revokes that refresh session, creates a new random refresh token, stores its hash, updates the cookie, and returns a fresh short-lived access JWT. Rotating makes a previously used refresh token invalid.
10. **Sign out.** The API revokes the stored refresh session and clears the cookie; the browser clears its in-memory access token and user state.

### Why use both JWT and a refresh cookie?

The short-lived access JWT is convenient for API calls: the backend can check its signature and claims without looking up a session on every request. Its short expiry limits the time a stolen access token can be reused. A longer-lived refresh token keeps the user signed in between visits, but is kept in an HttpOnly cookie so browser JavaScript cannot read it. The server stores only its hash and rotates it when used, allowing revocation.

Access-token claims include the user's ID (`sub`), email, token type, issuer, and audience. Challenge JWTs use a different secret and type. Separate secrets/types help prevent a verification token from being mistaken for a login credential. The browser currently keeps its access token in JavaScript memory, not persistent browser storage; a page reload uses the refresh cookie to obtain another.

### Additional API protections present in the code

- Express Helmet sets browser security headers and a Content Security Policy.
- Authentication requests are rate-limited to 10 requests per 15 minutes; soil and healthcard endpoints have their own limits.
- The API sets `Cache-Control: no-store` on responses.
- The refresh cookie is HttpOnly, SameSite Strict, limited to `/api/auth`, and Secure in production (or when explicitly configured).
- SQL calls use parameterized queries for user-provided values.
- Sensitive secrets and SMTP credentials are read from environment variables; they should be kept server-side.

These mechanisms reduce common risks, but they do not by themselves prove a production deployment is secure. The root README specifically says to replace local/example secrets, use HTTPS, restrict service ports, and store production secrets appropriately.

## Backend and database in everyday language

The backend is Node.js with Express. Express routes are the API's doors: each route accepts a method and path, validates a request, invokes database/service code, and returns JSON or a status code. `pg` manages a PostgreSQL connection pool. SQL migrations create/update the tables as the app starts. Docker Compose provides local PostgreSQL/PostGIS, Redis, Adminer, and the API container.

Main browser-facing routes include:

| Route | Purpose |
| --- | --- |
| `POST /api/auth/register` | Create an account, send verification code, return challenge token. |
| `POST /api/auth/login` | Check password and send code. |
| `POST /api/auth/verify-otp` | Verify code and issue access JWT plus refresh cookie. |
| `POST /api/auth/refresh` | Rotate refresh session and return a new access JWT. |
| `POST /api/auth/logout` | Revoke refresh session and clear cookie. |
| `GET /api/me` | Return the current account for a valid access token. |
| `POST /api/scan` | Stream leaf image to Python inference. |
| `POST /api/soil-predict` | Forward 12 measurements to soil model. |
| `POST /api/healthcards`, `GET /api/healthcards/latest` | Generate/persist or load a user's cited healthcard. |
| `GET/POST /api/community/reports` | List/filter or create community field reports. |
| `GET /api/health` | Report database and optional-service connectivity. |

## Machine-learning and sourced-guidance components

- **Leaf diagnosis:** `ml/MobileNetV3/` contains a Python FastAPI service, preprocessing/prediction code, and trained `best.pt` weights. The service loads the MobileNetV3-Large classifier and returns a label and confidence value. Express streams the photo through rather than saving it.
- **Soil estimate:** `ml/Soil_predictor/` contains a portable Python predictor and model artifacts. It accepts 12 measurements. The frontend asks for all values because incomplete lab readings should not be silently filled with zero. The UI and README state unit/model limitations clearly.
- **Healthcard/RAG:** `ml/RAG_PROJECT/` contains a Python service, retrieval components, a prebuilt Chroma vector index, healthcard builder, and source metadata. “RAG” means the system first retrieves relevant passages from its document collection and uses those passages as evidence for a response. The generated healthcard includes source citations and can use fallback wording when a language model is not configured. Groq wording is optional; the service uses a private shared token between API and RAG process. The README warns not to re-embed the existing index during normal setup.
- **Assistant page:** This separate chat screen is not currently connected to that RAG endpoint. The integrated RAG flow described in the README is the scan-to-healthcard workflow. The UI's free-form question-and-answer assistant explicitly reports that its answer service is not connected.

## Why the project uses these technologies

| Choice | Practical reason in this project |
| --- | --- |
| Vanilla JavaScript + HTML/CSS | Direct browser features and small screen modules without a framework runtime. It also keeps the static frontend easy to build and serve. |
| Vite | Fast local serving, module/CSS handling, production bundling, and a convenient API proxy. |
| Express/Node.js | A straightforward HTTP API layer that can handle auth, database calls, and proxying requests to Python. |
| Python for ML | The included model/inference ecosystem and model artifacts are Python-based, so Python services host prediction separately from the browser. |
| PostgreSQL | Durable relational records for accounts, sessions, reports, and healthcards. |
| PostGIS | Adds geographic point types and spatial indexes for map reporting. |
| Leaflet + OpenStreetMap | Interactive map controls/layers with tile imagery and no frontend proprietary map token. |
| localStorage + IndexedDB | Quick local note/preferences storage, with IndexedDB available for larger photo blobs. |
| SMTP + one-time email code | Delivers address verification and a second sign-in step using standard mail infrastructure. |
| bcrypt | Stores a one-way, salted password hash that is deliberately expensive to guess. |
| JWT + rotating refresh cookie | Short-lived authorization for API requests, with a server-controlled longer session that can be revoked/rotated. |

## Setup map: which commands start which parts

- `npm run dev`: starts the Vite browser frontend.
- `npm run build`: writes the production frontend bundle to `dist/`.
- `npm run api:dev`: runs the Express API in watch mode (the backend package must be installed and database available).
- `npm run db:up`: builds/starts the local PostgreSQL, Redis, API, and Adminer stack via Docker Compose.
- `npm run db:migrate`: runs backend SQL migrations.
- The Python model services have their own requirements and start commands in their respective README files; they are not automatically launched by Vite.
- Email authentication requires real SMTP settings. Without them, code delivery fails by design.
- Healthcards additionally require the RAG service and shared token. Groq is optional for wording, per the RAG documentation.

## Expanded Q&A

**What does Vite mean?**  
Vite is a tool name for the frontend's local development server and build pipeline. It serves the source app quickly while coding, proxies API calls in development, and creates optimized static files for release. It does not replace Express or PostgreSQL.

**What is the difference between bcrypt and JWT?**  
bcrypt protects passwords at rest by turning a password into a one-way hash. JWT is a signed credential used after login to prove who the API caller is for a limited time. They solve different problems.

**Does JWT encrypt the email or user ID?**  
No. A normal signed JWT is readable by its holder; its signature helps detect tampering. CO-PLANT puts only identity/authorization claims in it and signs it with server secrets.

**Is SMTP the email company?**  
SMTP is the protocol. The app's configured provider supplies the SMTP server/credentials; Nodemailer connects to it and hands off the one-time email.

**Why is the code stored as a hash?**  
If the database is exposed, a stored hash avoids directly revealing still-valid one-time codes. It also lets the server compare a submitted code without keeping the original code in the challenge table.

**Why does sign-in need a password and email code?**  
The password checks account knowledge; the email code adds a second verification step tied to access to the account's email inbox. The user must finish both stages before receiving an access JWT.

**Why use an HttpOnly cookie for refresh?**  
Browser scripts cannot read an HttpOnly cookie, which makes it harder for injected JavaScript to steal the long-lived refresh credential. The cookie is restricted with SameSite and path settings; the short-lived access JWT is handled separately.

**Why doesn't the frontend call the model server directly?**  
The backend acts as a controlled gateway: it hides internal service locations, applies limits, and keeps private tokens/configuration out of browser code. The API streams/forwards the request and returns the model response.

**What does the map heat color prove?**  
Nothing beyond the status labels on shared reports. It is a visualization of report locations/status; reports are voluntary and unverified, and the underlying observations are not official outbreak confirmation.

**Does Redis or S3 store the browser's journal?**  
No. The journal is in browser localStorage/IndexedDB. Redis and S3 are optional backend integrations; the root README says object storage is not started by the default auth stack.

**Is every visible feature fully connected?**  
No. Scan, soil, auth, map reports, and healthcards have API paths, though they need their services configured. The Assistant free-form Q&A is currently a UI placeholder. Some visual states (empty journal/trend, loading, errors) are expected states rather than separate services.

---

# Viva walkthrough: explain what runs, step by step

This section is a presentation guide based on the current code. Follow the sequence from services starting, to browser loading, to the main user journeys. Model and RAG services are separate processes; they are not automatically started by Vite or the default auth stack.

## 1. What starts first

1. **Start infrastructure:** Docker Compose starts PostgreSQL with PostGIS, Redis, Adminer, and the Express API. PostgreSQL stores durable records. PostGIS adds geographic point support for the map. Redis is available as an optional backend service. Adminer is a local database viewer, not part of the grower-facing app.
2. **Prepare the database:** The API container runs `npm start`. Its script runs `src/migrate.js` first, which applies the numbered SQL migrations in order, creating/updating account, email-code, session, community-report, and healthcard tables. The API then starts Express on port 3000 and attempts to connect optional services.
3. **Start the Python model service when needed:** The leaf and soil predictors run as a separate Python service, configured by `MODEL_SERVICE_URL` (the Compose default points to host port 8000). It loads the model artifacts for inference. The browser does not call it directly; Express forwards model requests.
4. **Start RAG for sourced healthcards:** Run the documented RAG PowerShell script separately. It loads the prebuilt Chroma index and embedding model. The backend and RAG process must share the private `CPLANT_RAG_TOKEN`. A Groq API key is optional; without it the card builder can use its reviewed-source fallback. Do not re-embed the committed knowledge index for normal startup.
5. **Start the frontend:** `npm run dev` launches Vite on port 5173. Vite serves the HTML, JavaScript modules, CSS, and assets. Its proxy forwards `/api` requests to Express on port 3000.
6. **Load the browser app:** `index.html` creates the `#app` mount point and loads `src/main.js`. That module imports the page modules/styles, reads the URL hash, draws the chosen page and shared navigation, then attaches event handlers. It also calls `/api/auth/refresh`; a valid refresh cookie can restore the signed-in session and provide a new in-memory access token.

For manual development, note that `npm run api:dev` starts Express in watch mode but does not apply migrations first; run `npm run db:migrate` when needed. `npm run build` packages static frontend files into `dist/`. Vite is a development/build tool, not the production API or database.

## 2. Sign-in, step by step

1. The browser submits email and password to `POST /api/auth/login` (registration uses `/api/auth/register`). Vite forwards the request to Express.
2. On registration, Express validates inputs and stores a bcrypt password hash. On login, it compares the submitted password with the stored hash; the original password is never saved.
3. Express generates a random six-digit code, stores its SHA-256 hash in PostgreSQL with a five-minute expiry and attempt counter, and asks Nodemailer to send the code through the configured SMTP server.
4. The API returns a short-lived challenge JWT. The browser holds it in sessionStorage while the user enters the code. It is marked as a challenge and cannot authorize normal API actions.
5. The browser submits the code and challenge token to `/api/auth/verify-otp`. The server validates expiry, attempt count, token and code hash. A successful code is deleted to prevent reuse.
6. The server returns a short-lived access JWT (15-minute default) and sets a random refresh token in an HttpOnly cookie (14-day default). PostgreSQL stores only a hash of the refresh token.
7. The browser keeps the access JWT in memory and sends it as a Bearer token to protected routes. On reload, the refresh cookie can obtain a new access JWT. Refresh tokens are rotated, and logout revokes the stored refresh session and clears the cookie.

**Say it in the viva:** “bcrypt protects saved passwords. SMTP delivers our one-time email verification code. After verification, JWT gives the browser short-lived API identity, while a rotating HttpOnly refresh cookie can renew the session without exposing the long-lived token to JavaScript.”

## 3. Leaf scan: click to prediction

1. The user picks a crop, chooses/takes a leaf photo, and can add observation text/tags.
2. The browser validates the file and sends multipart form data to `POST /api/scan`.
3. Express checks the upload and streams it to the Python `/predict` service.
4. Python preprocesses the image and runs the loaded MobileNetV3-Large classifier. It returns a diagnosis label and confidence.
5. Express relays the JSON response; the browser displays it as a preliminary prediction.
6. The browser saves the photo blob in IndexedDB and the scan metadata/notes in localStorage, so the local Journal can show them later. The API scan route does not persist the photo.
7. If signed in, the user can request a healthcard from the prediction, optionally including the complete soil profile.

**Say it in the viva:** “The model is not embedded in the frontend. The browser uploads to our API, the API forwards the image to Python inference, and the model response returns as JSON. This keeps model configuration behind the backend and separates interface work from inference.”

## 4. Soil prediction and cited healthcard

1. The user enters all 12 soil measurements with the units shown in the UI.
2. The browser checks for missing or invalid values and sends JSON to `/api/soil-predict`.
3. Express rate-limits the request and forwards it to the Python soil predictor.
4. Python returns fertility class, nutrient statuses, a model score, and optional model influences. The frontend displays them with unit/model caveats.
5. For a signed-in healthcard request, Express combines the leaf prediction and optional soil result, prepares the per-report JSON input, and sends it to the private RAG service using a server-side token.
6. RAG retrieves relevant passages from the prebuilt Chroma agricultural knowledge index. The healthcard builder creates structured guidance and citations. Optional Groq wording can phrase the retrieved guidance; fallback wording is available without that optional key.
7. Express stores the card and model outputs for the signed-in account in PostgreSQL and returns the card for display.

**Say it in the viva:** “RAG means Retrieval-Augmented Generation. We retrieve relevant source passages first and build a cited healthcard from them. That flow is implemented for scan healthcards; the free-form Assistant chat screen is a separate UI whose answering service is not connected yet.”

## 5. Community map and report flow

1. When the Map screen mounts, JavaScript creates a Leaflet map centered on India and loads OpenStreetMap background tiles.
2. It loads India boundary GeoJSON, draws an outline, and checks whether a selected point is inside India.
3. It requests shared reports from `GET /api/community/reports`; Express reads the database records, whose positions use PostGIS geographic points.
4. The browser draws Leaflet markers, a canvas heat layer colored by reported field status, a feed, and simple counts by issue/crop/status/time. It refreshes periodically while the page stays open.
5. GPS is requested only by a user action (or reused if browser permission was already granted). Viewing the map does not itself publish the user's location.
6. To submit, the user signs in, fills the report, sets a location by GPS or map click, and checks the sharing consent. The browser rounds the coordinates to two decimals and calls `POST /api/community/reports` with a Bearer token.
7. The API stores the report. The map displays it as an unverified community observation.

**Say it in the viva:** “Leaflet handles map controls and markers; OpenStreetMap supplies the map tiles; PostGIS stores report coordinates; and our canvas paints the status heat layer. It visualizes reports people chose to share, not confirmed disease outbreaks.”

## 6. Journal and Assistant

The Journal reads field-check metadata from localStorage and photo blobs from IndexedDB. It filters records, shows soil readings/trends, and exports JSON. This keeps private journal material on the current browser, but it does not automatically sync across devices.

The Assistant can accept a question and attach a local journal summary for the current session. At present it displays a notice that the sourced assistant service is not connected. In a viva, distinguish this placeholder chat from the implemented scan-to-healthcard RAG integration.

## 7. One-minute project speech

> “CO-PLANT is a mobile-first plant-health web app. The frontend uses plain JavaScript, HTML, and CSS and is developed and bundled by Vite. Vite proxies API requests to a Node.js and Express backend. PostgreSQL stores accounts, sessions, community reports, and healthcards; PostGIS supports map locations. Sign-in uses bcrypt password hashes, an emailed one-time code through SMTP, a short-lived JWT access token, and a rotating HttpOnly refresh cookie. For plant analysis, Express forwards leaf photos and soil values to separate Python model services. A private retrieval service uses a prebuilt Chroma agricultural knowledge index to produce cited healthcards. Leaflet and OpenStreetMap power the community map, while personal journal records and photos stay in the browser. Community map entries are approximate, voluntary, and unverified.”

## 8. Viva questions: short answers

**Why Vite?** It serves module-based frontend code quickly during development, proxies API calls, and bundles static files for release.

**Why separate frontend and backend?** The API protects database access/secrets, checks authentication, applies request limits, and provides controlled access to Python services.

**Why PostgreSQL and PostGIS?** PostgreSQL stores structured records; PostGIS adds geographic point types and spatial indexing for map reports.

**What is the difference between bcrypt and JWT?** bcrypt hashes passwords before storage; JWT is a signed, expiring credential used after sign-in for API identity.

**What does SMTP do?** It is the protocol used by Nodemailer to hand the one-time code email to the configured mail provider.

**Does JWT encrypt its contents?** No. It is signed so tampering can be detected; its claims are readable by whoever holds it.

**Does AI run in the browser?** No. Express forwards the request to Python inference and returns its result.

**How is the heat map calculated?** The browser projects report points onto a canvas and paints radial gradients according to their reported status. It is a report visualization, not an official disease measurement.

**What is local versus cloud data?** The personal journal and photos are stored in browser localStorage/IndexedDB. Accounts, shared reports, and healthcards are backend/database records.

**What are the limitations?** Predictions are preliminary, soil input units must match the model, community reports are unverified, the journal is local-only, and free-form Assistant answers are not connected.
