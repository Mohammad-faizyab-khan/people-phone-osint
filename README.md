# Signal Desk — People & Phone OSINT

A browser workbench for numbering-plan metadata, public profile leads, controlled public-record collectors and imported evidence. No installation is required to use the published browser-only dashboard.

[Open the website](https://Mohammad-faizyab-khan.github.io/people-phone-osint/) · [Open a Codespace](https://codespaces.new/Mohammad-faizyab-khan/people-phone-osint)

## What works where

| Capability | GitHub Pages | Python / Codespaces |
|---|---|---|
| Offline number parsing/validation, international/E.164 formatting | Yes | Yes |
| Candidate public profile links | Yes; links are not existence checks | Yes |
| Hashed JSON/CSV/TXT imports, case restore, JSON/CSV/GraphML exports, print/PDF | Yes | Yes |
| Wikidata public name search | Live browser API or manual link | Live server API |
| ORCID / OpenAlex | Public name searches where browser access is available | Anonymous public API searches, subject to provider limits |
| Twilio, Numverify, Vonage | Disabled in free-only mode | Disabled in free-only mode |
| Sherlock, Maigret, Phunter, SearchPhone, Social Analyzer, Blackbird and NExfil | Requires server | Scoped upstream adapters installed in the Codespace |
| PhoneInfoga | Requires server | Pinned official binary with SHA-256 verification; upstream unmaintained |
| WhatsMyName | Report import | Live rule checks on 24 selected public platforms; archived dataset |
| SpiderFoot / Recon-ng | Requires server | Actual sfp_phone / profiler modules; Recon-ng requires Linux |
| X-osint, Maltego and Hunchly | Report exchange | External applications remain separate |

The 20-tool catalog now has **six API adapters, ten scoped CLI/module adapters, one dataset checker and three report-exchange connections**. Twilio, Vonage and Numverify are disabled by default in free-only mode. ORCID/OpenAlex currently accept anonymous public searches, subject to provider limits. X-osint is interactive, and Maltego/Hunchly remain external applications. SpiderFoot runs its offline sfp_phone plugin; Recon-ng runs its profiler on the curated dataset in Linux. These are scoped module integrations, not all-module scans. No import or export is represented as execution of those programs. Proprietary graph databases and PDF imports are not parsed.

## Run in the browser without installing on your laptop

1. Use the website for browser-only features.
2. For collectors, open the Codespaces link. Verify remaining included compute/storage quota and a $0 Codespaces budget before creating one. Storage consumes quota even while stopped.
3. Wait for dependencies and port 8787. The full application starts automatically; open the forwarded port. Keep it private.
4. Free-only mode is enabled. ORCID and OpenAlex use anonymous requests; account-based services are disabled. Third-party collector processes receive a sanitized environment without Codespaces/GitHub tokens or provider credentials.
5. Analyze your inputs, choose Select available and run. A token-protected background job shows progress and per-tool coverage. Clear case cancels further collection/results; running requests may finish before cancellation takes effect. Temporary server job results expire after 15 minutes.

The public Pages link and private Codespaces URL are different. GitHub Pages cannot execute Python. Closing or stopping a Codespace stops its collectors.

## Local development

Requires Python 3.10+ and Node 18+ for JS tests.

```sh
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:8787`. For CLI adapters install `requirements-tools.txt`, run `python setup_tools.py`, and set `ENABLE_CLI=1`. The setup pins reviewed upstream Git revisions and verifies the PhoneInfoga binary archive checksum. Adapters use fixed arguments, isolated run directories, a credential-free environment and timeouts. Public-profile platform sets are bounded; no recursive identity expansion, login cookies, AI profiling or browser security bypass is enabled. Upstream requests that disable TLS verification are overridden to require verified HTTPS.

## Tests

```sh
python -m unittest discover -s tests -v
node --test tests/core.test.mjs
```

The CI workflow checks both suites before deploying only `web/` to GitHub Pages. Live smoke tests use a public historical figure; provider accounts are not included. Credential-dependent services cannot be live-verified without valid credentials. Mocked API tests validate parsing and failure behavior, not upstream coverage or account access.

## Evidence and privacy

- Each finding retains its source, timestamp and status. Name/username matches remain unverified candidates. Deduplicated URLs retain all reporting sources without implying independent corroboration. The GraphML export links sources to unverified URLs; it does not assert personal relationships.
- Number validity does not prove ownership, service activity, present carrier or physical location.
- No cases, raw identifiers, provider keys or reports are committed or deployed. The app does not log request bodies or query identifiers. External providers receive identifiers only when selected and run. On Pages, selecting Wikidata sends the public professional name directly to Wikidata. Opening external profile links sends the username to that website.
- Imports render as text, never executable HTML, and receive a SHA-256 integrity hash. CSV exports guard against spreadsheet formula execution. Imported data is not assumed accurate or safe to share; review before export/publication.
- Use self-audits, consenting subjects and appropriate public professional records. The app does not collect CNICs, home addresses, religious/caste attributes, family dossiers or character judgments.
- This is a personal research workspace, not a multi-user public API. The Python service binds to localhost by default; use private Codespaces forwarding for remote operation. Browser requests must be same-origin. Do not publish the backend port with provider secrets configured.

## Upstream status and licenses

See `web/catalog.json` for all 20 primary-source links. PhoneInfoga is unmaintained; WhatsMyName is archived. Vonage Identity Insights replaces the retiring Number Insight API. External tools are fetched at pinned revisions into ignored `.tools/` directories, not committed. The selected WhatsMyName dataset retains its CC BY-SA 4.0 notice, original authors, upstream link, source checksum and modification notice in its JSON file. Vendored `libphonenumber-js` is MIT-licensed; its version and license are under `web/vendor/`. Python dependencies retain their upstream licenses. Review licenses before redistributing any external CLI.
