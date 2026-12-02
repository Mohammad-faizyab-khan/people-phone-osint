# Signal Desk — People & Phone OSINT

A browser workbench for numbering-plan metadata, public profile leads, controlled public-record collectors and imported evidence. No installation is required to use the published browser-only dashboard.

[Open the website](https://Mohammad-faizyab-khan.github.io/people-phone-osint/) · [Open a Codespace](https://codespaces.new/Mohammad-faizyab-khan/people-phone-osint)

## What works where

| Capability | GitHub Pages | Python / Codespaces |
|---|---|---|
| Offline number parsing/validation, international/E.164 formatting | Yes | Yes |
| Candidate public profile links | Yes; links are not existence checks | Yes |
| JSON/CSV/TXT report imports, JSON/CSV exports, print/PDF | Yes | Yes |
| Wikidata public name search | Live browser API or manual link | Live server API |
| ORCID, OpenAlex, Twilio, Numverify, Vonage | Requires server | Implemented; needs provider credentials |
| Sherlock and Maigret | Requires server | Optional installed CLI adapters |
| PhoneInfoga | Requires server | Install separately; unmaintained upstream |
| Other 11 listed tools | Report import | Report import |

**Twenty tools in the catalog does not mean twenty live API integrations.** There are six API adapters, three CLI adapters and eleven report-import integrations. Phunter, SearchPhone, X-osint, Social Analyzer, Blackbird, NExfil, WhatsMyName, SpiderFoot, Recon-ng, Maltego and Hunchly are imported from their separately run applications. JSON/CSV/TXT are accepted; native proprietary graph/database formats and PDFs are not parsed.

## Run in the browser without installing on your laptop

1. Use the website for browser-only features.
2. For collectors, open the Codespaces link. GitHub may charge against your Codespaces quota; review its creation screen.
3. Wait for dependencies and port 8787. The full application starts automatically; open the forwarded port. Keep it private.
4. Put provider credentials in Codespaces secrets/environment variables, following `.env.example`. Restart the server after changing secrets. `.env` files are not loaded automatically. Never enter credentials in public client JavaScript.
5. Select ready collectors after analyzing your inputs. Calls go only to the selected providers. Their quotas and charges apply.

The public Pages link and private Codespaces URL are different. GitHub Pages cannot execute Python. Closing or stopping a Codespace stops its collectors.

## Local development

Requires Python 3.10+ and Node 18+ for JS tests.

```sh
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:8787`. For CLI adapters install `requirements-tools.txt` and set `ENABLE_CLI=1`. PhoneInfoga must be separately installed on PATH. Adapters use fixed argument arrays, temporary directories and timeouts; they do not execute user-provided shell commands. Sherlock is bounded to GitHub/GitLab; Maigret uses a small site set without recursion.

## Tests

```sh
python -m unittest discover -s tests -v
node --test tests/core.test.mjs
```

The CI workflow checks both suites before deploying only `web/` to GitHub Pages. Live smoke tests use a public historical figure; provider accounts are not included. Credential-dependent services cannot be live-verified without valid credentials. Mocked API tests validate parsing and failure behavior, not upstream coverage or account access.

## Evidence and privacy

- Each finding retains its source, timestamp and status. Name/username matches remain unverified candidates.
- Number validity does not prove ownership, service activity, present carrier or physical location.
- No cases, raw identifiers, provider keys or reports are committed or deployed. The app does not log request bodies or query identifiers. External providers receive identifiers only when selected and run. On Pages, selecting Wikidata sends the public professional name directly to Wikidata. Opening external profile links sends the username to that website.
- Imports render as text, never executable HTML. CSV exports guard against spreadsheet formula execution. Imported data is not assumed accurate or safe to share; review before export/publication.
- Use self-audits, consenting subjects and appropriate public professional records. The app does not collect CNICs, home addresses, religious/caste attributes, family dossiers or character judgments.
- This is a personal research workspace, not a multi-user public API. The Python service binds to localhost by default; use private Codespaces forwarding for remote operation. Browser requests must be same-origin. Do not publish the backend port with provider secrets configured.

## Upstream status and licenses

See `web/catalog.json` for all 20 primary-source links. PhoneInfoga is unmaintained; WhatsMyName is archived. Vonage Identity Insights replaces the retiring Number Insight API. Import-only tools are not redistributed. Vendored `libphonenumber-js` is MIT-licensed; its version and license are under `web/vendor/`. Python dependencies retain their upstream licenses. Review licenses before redistributing any external CLI.
