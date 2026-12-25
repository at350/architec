# Architec

Architec is a next-generation energy audit platform that transforms hours of manual utility bill analysis and building inspections into a 10-minute automated pipeline. By combining high-accuracy OCR with site-specific AI reasoning and interactive 3D visualizations, Architec provides building owners with professional-grade energy insights at zero cost.

## The Product

Traditional commercial energy audits cost between $15,000 and $50,000 and take months to complete. Architec bypasses this overhead by allowing users to simply describe their building and upload 12 months of utility bills. 

### Key Features
- **AI Bill Parsing**: Automatically extracts kWh, therms, peak demand, and costs from PDF and image-based utility bills using Google Gemini 3.8 Flash.
- **Weather-Aware Normalization**: Separates heating, cooling, and baseload consumption using statistical regression and local weather data.
- **3D Digital Twin**: An interactive MapLibre and Three.js visualization that layers solar heatmaps and volumetric thermal plumes onto building models to show energy loss and upgrade potential.
- **AI Analysis Manager**: A conversational voice assistant powered by ElevenLabs that allows owners to explore their audit results and conservation measures through natural dialogue.
- **Prioritized ECMs**: Ranked Energy Conservation Measures (ECMs) with estimated annual savings, simple payback periods, and implementation complexity.

## The Tech Stack

AuditAI was built using a modern, agentic development workflow and high-performance AI services.

### AI & Reasoning
- **Google Gemini 3.8 Flash**: Acts as the core intelligence layer for high-accuracy bill OCR and for generating expert-level engineering reports (ASHRAE Level II style).
- **ElevenLabs**: Powers the "AI Analysis Manager" using unbeatable voice quality and low-latency interaction. We used the Conversational AI widget with Dynamic Variables to inject site-specific audit data into the agent's context window.
- **Claude / Claude Code**: Served as our agentic team-programmer for architecting complex Three.js thermal mapping shaders and orchestrating the multi-stage AI pipeline.
- **Appifex AI**: Leveraged for rapid UI and backend prototyping directly from natural language prompts, bypassing manual boilerplate setup.

### Visualization & Spatial Data
- **MapLibre GL & Three.js**: Deliver the 3D building shell and spatial rendering. The map data comes from [OpenFreeMap](https://openfreemap.org), which is free and needs no key.
- **Solar estimate**: A simple calculation from the floor area, the number of floors and the location, with solar data from PVWatts. It does not use roof images.

### Infrastructure
- **Next.js 16 (Turbopack)**: Modern, high-velocity frontend framework.
- **FastAPI (Python)**: High-performance backend for energy analytics and data processing.
- **DigitalOcean App Platform**: Reliable, fast deployment pipeline for both frontend and backend services.

## Getting Started

### With Docker

This command starts the website, the backend and a Postgres database:

```bash
docker compose up --build
```

Then open http://localhost:3000 in Chrome or Firefox. Safari can refuse the access cookie of an audit on this address, because it has no HTTPS. API keys are optional. If you have them, put them in a `.env` file, as shown below.

To change the code, use the steps below. They show each change immediately.

### Prerequisites
- Node.js (Latest LTS)
- Python 3.11+

### Installation

1. **Clone the repository and install dependencies**:
   ```bash
   npm ci
   python3 -m venv .venv
   .venv/bin/pip install -r backend/requirements.txt
   ```

2. **Configure Environment Variables**:
   Create a `.env` file in the root directory:
   ```bash
   GEMINI_API_KEY=your_key
   NEXT_PUBLIC_ELEVENLABS_AGENT_ID=your_id
   # Add other keys as needed, such as NOAA_API_TOKEN
   # On a public site, set its address before the build, for the preview image of shared links:
   # SITE_URL=https://your-domain
   ```

   The backend stops AI calls when their cost in a calendar month reaches $50. Audits then use the calculated report, but they cannot read scanned bills. If you change the model, change the prices also.
   ```bash
   AUDITAI_MONTHLY_AI_LIMIT_USD=50
   AUDITAI_AI_INPUT_USD_PER_MILLION=1.50
   AUDITAI_AI_OUTPUT_USD_PER_MILLION=7.50
   ```

   The maps need no key. To use a different map provider, or one that you host, set these addresses to MapLibre styles that use the OpenMapTiles data format:
   ```bash
   NEXT_PUBLIC_MAP_STYLE_LIGHT=https://tiles.openfreemap.org/styles/positron
   NEXT_PUBLIC_MAP_STYLE_DARK=https://tiles.openfreemap.org/styles/dark
   ```

   To keep uploaded bills in Supabase Storage, also set these variables for the backend. Without them, bills stay on the backend's disk.
   ```bash
   SUPABASE_URL=https://your-project.supabase.co
   # Secret. Give it only to the backend, and never use a NEXT_PUBLIC_ name for it.
   SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
   ```
   Run `supabase/schema.sql` and `supabase/storage.sql` in the Supabase SQL editor. They keep the bills and tables private. You can run them again on an existing project.

   The backend limits uploads. You can change the limits:
   ```bash
   AUDITAI_MAX_FILES_PER_AUDIT=24
   AUDITAI_MAX_FILE_MB=10
   ```
   Each visitor can start 3 audits and make 10 new audits in 24 hours. Use 0 for no limit. These limits do not apply on your own computer.
   ```bash
   AUDITAI_DAILY_AUDITS_PER_VISITOR=3
   AUDITAI_DAILY_NEW_AUDITS_PER_VISITOR=10
   ```
   For a public site:
   - Put the website behind a proxy that sets `X-Forwarded-For`, or name a different header in `VISITOR_IP_HEADER`. On DigitalOcean App Platform, use `VISITOR_IP_HEADER=do-connecting-ip`.
   - Do not make the backend public. It trusts the visitor address that the website sends.

   If the website runs separately from the backend, set the same values for both.

   The backend keeps audits in a SQLite file, `backend/data/auditai.db`. On a host that deletes local files at each release, use a Postgres database instead. The backend makes its tables in a schema with the name `architec`.
   ```bash
   DATABASE_URL=postgresql://user:password@host:5432/database
   ```

   The address search needs no key. It sends the typed address to [Photon](https://photon.komoot.io), and to [Nominatim](https://operations.osmfoundation.org/policies/nominatim/) if Photon has no answer after the visitor pushes the search button. Both are free for reasonable use only. For a site with many visitors, host your own and set these variables:
   ```bash
   PHOTON_URL=https://photon.komoot.io/api
   # "off" stops the use of Nominatim. The public server permits one request each second for the full site,
   # so set "off" if you run more than one copy of the frontend.
   NOMINATIM_URL=https://nominatim.openstreetmap.org/search
   # Add a contact address, so that the services can tell you about problems.
   GEOCODER_USER_AGENT="Architec/1.0 (energy audit web app)"
   ```

   The backend writes a log line for each step of an audit, without data from the bills. Set `AUDITAI_LOG_LEVEL=WARNING` to see only problems.

3. **Run the Application**:
   Open two terminals from the repository root:

   **Terminal 1 (Backend API):**
   ```bash
   npm run backend:dev
   ```

   **Terminal 2 (Frontend Interface):**
   ```bash
   npm run dev
   ```

4. **Access the App**:
   Visit http://localhost:3000 for your local copy, or architec.tech, to start your first audit.

### Privacy

An audit needs no account. The browser that starts an audit gets a private access cookie, and only that browser can open the audit or its bills. The cookie lasts 30 days.

The backend deletes each audit and its bills 30 days after the start of the audit. It looks for old audits when it starts, and then each hour. `AUDITAI_KEEP_AUDITS_DAYS` changes the number of days, and `0` keeps all audits.

To limit misuse, the backend records the IP address of a visitor who makes or starts an audit. It deletes addresses that are older than 24 hours when the next audit starts.

---
*Built for WildHacks 2026.*

## Checks

CI runs these checks on each pull request:

```bash
npm run lint
npm test
npm run build
.venv/bin/pip install -r backend/requirements-dev.txt
npm run backend:lint
npm run backend:test
# A full audit in a browser. It uses the last build, and no service on the internet.
npx playwright install chromium
npm run test:browser
```

To run the database tests with Postgres too, set `TEST_DATABASE_URL`. The tests delete the `architec` schema of that database, so use an empty one.
