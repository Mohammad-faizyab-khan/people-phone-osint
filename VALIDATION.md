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

## Free-integration expansion — December 3, 2026

The expanded suites pass 37 Python tests and 24 JavaScript tests. Additional checks cover credential stripping, free-only service blocking, job-token authorization, cancellation concurrency, expiry, candidate URL deduplication, graph escaping, case restoration and evidence exchange.

Pinned Phunter, SearchPhone, Blackbird, Social Analyzer 0.45 and NExfil 1.0.6 were smoke-run with synthetic identifiers. Some upstream endpoints denied requests or produced weak candidate detections, so these remain PARTIAL or COMPLETED_UNVERIFIED rather than identity confirmation. PhoneInfoga 2.11.0 was checksum-verified and run with a reserved fictional number; generated search links are not search results. No paid endpoint or breach-data endpoint is enabled in the free configuration.

The new WhatsMyName checker uses 24 public-platform rules from the archived dataset with original attribution. Rule results are not verified identities. Report-exchange integrations remain external applications rather than automatic collectors.

The actual SpiderFoot sfp_phone plugin also executed headlessly against a reserved fictional number. Recon-ng is a Linux-only runtime adapter and is validated in the Codespace rather than represented as Windows-compatible.

Anonymous ORCID and OpenAlex searches returned HTTP 200 during live access checks with synthetic search strings; these no longer require configured credentials in free mode. Twilio/Vonage/Numverify remain disabled.
