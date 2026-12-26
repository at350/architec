# Contribute to Architec

Architec is a free energy audit tool for commercial buildings. Corrections, tests, documents and new features help.

## Start

Follow [Getting Started](README.md#getting-started). You can run the site and the backend without an API key. Without `ANTHROPIC_API_KEY`, the backend reads only some PDF bills that contain text, and it writes the report from a template.

## Where things are

| Path | Contents |
| --- | --- |
| `src/app` | Pages, and the API routes that the browser calls |
| `src/lib` | Shared frontend code, and the calls to the backend |
| `backend/app/main.py` | Backend API |
| `backend/app/pipeline.py` | The steps of an audit, in sequence |
| `backend/app/analytics` | Calculations: weather model, unusual months, comparison with similar buildings, costs |
| `backend/app/services` | Bill reading, weather data, findings and report |
| `backend/tests` | Backend tests |

This project uses a Next.js version with changes from earlier versions. Read the guide in `node_modules/next/dist/docs/` before you change frontend code.

## Make a change

1. Make a branch from `main`.
2. Make one change in each pull request, and keep it small.
3. Add a test that fails without your change.
4. Run the checks in the [README](README.md#checks). CI runs the same checks.
5. Open a pull request. Tell what changes for a visitor, and how you tested it.

Your contribution gets the same [MIT license](LICENSE) as the project.

## Rules for audit results

People use the results to decide how to spend money.

- Give the source of each constant, factor or data set in the code.
- Do not show invented data as if it were the visitor's data. If a value is an estimate, say so on the page.
- If data is missing, tell the visitor. Do not use a default value without a message.

## Private data

- Do not commit real utility bills, API keys or `.env` files. Use invented bills in tests.
- Do not write bill contents, addresses or access tokens to a log.
