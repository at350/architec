# Architec

Architec is a free energy audit tool for commercial buildings. An owner describes the building and uploads about 12 months of utility bills. In a few minutes, Architec shows how the building uses energy, how it compares with similar buildings, and which upgrades can save money.

The results are estimates. They help an owner to decide what to examine first. They do not replace an audit by an engineer.

## What it does

- **Reads the bills**: Gets the energy use, peak demand and cost of each month from PDF files and photos, with Claude. It reads electricity, gas, fuel oil, propane and steam bills. Owners can also type and correct the numbers.
- **Removes the effect of the weather**: Separates heating, cooling and constant use, with a regression model and local weather data from NOAA.
- **Compares the building**: Uses data from the United States survey of commercial buildings (CBECS 2018), and the ENERGY STAR median for apartment buildings.
- **Finds unusual months**: Marks months that the weather does not explain.
- **Recommends upgrades**: Gives the cost, the savings each year and the payback time of each upgrade. The savings of lighting and ventilation upgrades come from ComStock, the U.S. model of commercial buildings.
- **Shows the building in 3D**: Shows an estimate of the sun on the roof and of the heat loss. The solar estimate uses the floor area, the number of floors, and solar data from PVWatts for the location. It does not use images of the roof.
- **Answers questions**: An optional voice assistant from ElevenLabs talks about the report.

## How it is made

| Part | Technology |
| --- | --- |
| Website | Next.js 16, React, Tailwind CSS |
| Backend | FastAPI (Python), with SQLite or Postgres |
| Bill reading and report text | Claude Opus 5.6, from Anthropic |
| Maps and 3D | MapLibre and Three.js, with free map data from [OpenFreeMap](https://openfreemap.org) |
| Voice assistant | ElevenLabs |

[CONTRIBUTING.md](CONTRIBUTING.md) shows where to find each part in the code, and how to make a change.

## Getting Started

### With Docker

This command starts the website, the backend and a Postgres database:

```bash
docker compose up --build
```

Then open http://localhost:3000 in Chrome or Firefox. Safari can refuse the access cookie of an audit on this address, because it has no HTTPS. API keys are optional. If you have them, put them in a `.env` file, as shown below.

To change the code, use the steps below. They show each change immediately.

### Prerequisites
- Node.js 22 or later
- Python 3.11 or later

### Installation

1. **Get the code and install the packages**:
   ```bash
   git clone https://github.com/at350/architec.git
   cd architec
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

3. **Start the app** in two terminals:

   **Terminal 1, the backend:**
   ```bash
   npm run backend:dev
   ```

   **Terminal 2, the website:**
   ```bash
   npm run dev
   ```

4. **Open** http://localhost:3000.

### Privacy

An audit needs no account. The browser that starts an audit gets a private access cookie, and only that browser can open the audit or its bills. The cookie lasts 30 days.

The backend deletes each audit and its bills 30 days after the start of the audit. It looks for old audits when it starts, and then each hour. `ARCHITEC_KEEP_AUDITS_DAYS` changes the number of days, and `0` keeps all audits.

If `ANTHROPIC_API_KEY` is set, the backend sends the bills that it cannot read directly, and the building data, to the Claude API of Anthropic. With the default model, Anthropic [keeps this data for 30 days](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention).

To limit misuse, the backend records the IP address of a visitor who makes or starts an audit. It deletes addresses that are older than 24 hours when the next audit starts.

### Public site

[deploy/README.md](deploy/README.md) shows how to put the site on one small server. For a different host:

- Set `SITE_URL` before the build. The preview images of shared links use it.
- Set `DATABASE_URL` if the host deletes local files at each release.
- Put the website behind a proxy that sets `X-Forwarded-For`, or name a different header in `VISITOR_IP_HEADER`. The daily limits for each visitor use this address.
- Do not make the backend public. It trusts the visitor address that the website sends.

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

The "Live AI test" workflow does an audit of 12 invented bills with the real Claude API, and shows its cost. Start it in the Actions tab, or add the label `live-ai-test` to a pull request. It needs the repository secret `ANTHROPIC_API_KEY`.

To run the database tests with Postgres too, set `TEST_DATABASE_URL`. The tests delete the `architec` schema of that database, so use an empty one.

## License

Architec has the [MIT license](LICENSE).

---
*Made for WildHacks 2026, with help from Claude Code and Appifex AI.*
