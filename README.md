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

2. **Choose your settings** (optional):
   ```bash
   cp .env.example .env
   ```
   The app runs without API keys. [.env.example](.env.example) explains each setting and shows its default value.

   The address search sends the typed address to [Photon](https://photon.komoot.io), and to [Nominatim](https://operations.osmfoundation.org/policies/nominatim/) if Photon has no answer after the visitor pushes the search button.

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

### Public site

- Set `SITE_URL` before the build. The preview images of shared links use it.
- Set `DATABASE_URL` if the host deletes local files at each release.
- Put the website behind a proxy that sets `X-Forwarded-For`, or name a different header in `VISITOR_IP_HEADER`. The daily limits for each visitor use this address.
- Do not make the backend public. It trusts the visitor address that the website sends.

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
