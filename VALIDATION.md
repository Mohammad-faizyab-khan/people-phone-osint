# Validation record

Validated on December 2, 2026. This record distinguishes executed checks from integrations that require external configuration.

## Automated checks

- 31 Python unit/HTTP tests passed locally: input validation, consent, unsupported fields, credential states, all six API response parsers, API failures, request limits, same-origin enforcement, secret-path isolation and safe CLI argument/encoding configuration.
- 16 JavaScript tests passed locally: international and Pakistan number parsing, invalid input, unverified profile links, JSON/CSV/text handling, malformed and oversized imports, spreadsheet formula neutralization, evidence export and browser Wikidata parsing/error handling.
- GitHub Actions runs both suites before deployment.

## Executed browser checks

- Python-backed and static-only versions loaded successfully.
- The example produced E.164 and international phone formats and unverified profile links.
- A live server Wikidata query and a live browser-only Wikidata query for the historical figure Ada Lovelace returned records including Q7259. Other name matches remained separate candidate results.
- JSON download, file-chooser import and CSV download completed successfully.
- The 390-pixel mobile viewport had a 375-pixel content area and 375-pixel scroll width after the layout fix, with no horizontal overflow. No console errors were observed on the static app.

## Optional CLI smoke checks

- Sherlock 0.16.2 ran against the synthetic username `signaldesk-demo-20261202` with GitHub/GitLab scope. It completed with zero candidate accounts. This does not prove that all sites are reachable.
- Maigret 0.6.7 initially failed on Windows console encoding. Explicit UTF-8 child-process output, disabled progress rendering and a bounded site selection fixed execution. Its live run produced a JSON report with zero accounts and reported access-denied coverage errors. The application labels such output PARTIAL.
- PhoneInfoga is an optional separately installed adapter and was not live-tested.

## Configuration-dependent checks

Twilio, Vonage, Numverify, ORCID and OpenAlex were tested with mocked responses, authentication states and failures. No provider credentials were supplied, and these services were not live-validated. Their UI states remain Needs server credentials.

The eleven report-import integrations preserve generic JSON/CSV/TXT as unverified evidence. They do not claim to execute the external applications, parse all proprietary export formats, or prove correctness of upstream findings.

No real person's private phone number or private dossier was used in testing. No provider secrets, downloaded reports or private case inputs are published by the deployment workflow.
