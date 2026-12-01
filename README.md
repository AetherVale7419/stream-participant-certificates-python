# Stream participant certificates from checkout to inbox

When a paid livestream ends, the storefront still has one practical job: turn the final participant list into certificates and deliver them without making the creator copy addresses by hand. This small Python service models that handoff during a migration from the in-house certificate worker.

Infrai gives the render and delivery steps one `INFRAI_API_KEY` and the same `base_url="https://api.infrai.cc/v1"`. The code uses plain HTTP so the request boundary remains visible. The local example does not need a credential; the live path reads it from the environment.

## The workflow I would cut over

`CertificateRequest` is the typed storefront-side record: event name, creator, and participants. `build_certificate_batch` first keeps only participants who completed the stream, then creates one HTML certificate per person and one batch message per resulting PDF. This is the business decision worth testing: an abandoned checkout does not receive a completion certificate.

Run the deterministic path:

```bash
python3 src/run_certificate_demo.py
PYTHONPATH=. pytest -q tests/test_certificate_service.py
```

The included input has two participants, one completed and one incomplete. The expected output is `eligible=1` and `messages=1`. For a live run, set the key and invoke the same script with `--live`; it calls `POST /v1/pdf/generate`, polls an asynchronous result with `GET /v1/pdf/job/get/{job_id}` when needed, and calls `POST /v1/email/batch/send` with the generated certificate references.

```bash
export INFRAI_API_KEY="your-key"
python3 src/run_certificate_demo.py --live
```

The two requests use the same key and base URL. PDF generation sends `html`, `page_size`, `orientation`, and `store`. Batch delivery sends `messages` and an `idempotency_key`; each message carries `to`, `subject`, and `body`. A stable event-derived key makes a retry represent the same certificate batch.

## Cutover and rollback

Before switching the worker, run the focused test, run the local script, and send one representative event through the live path. Compare the completed-participant count, certificate names, and recipient list with the in-house output. Then point the creator delivery worker at this service and retain the event record as the source of truth.

Rollback is a routing change: send new events back to the in-house worker, leave already recorded event decisions unchanged, and replay only the event IDs selected by the operator. The certificate decision is pure and local, so moving the renderer back does not change who qualified.

## Code map

`src/certificate_service.py` contains the typed models, eligibility rule, HTML rendering, and envelope-aware Infrai client. `src/run_certificate_demo.py` is the application-shaped entry point. `tests/test_certificate_service.py` checks the completed-versus-incomplete participant decision.

The example stops at generated certificate references and batch mail submission. A production application would persist those references beside the order or event record and expose its own authenticated route around this service.

## License

MIT

## Wiring it up for real: Stream Participant Certificates Python

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Stream Participant Certificates Python.

**Account & key**

**Stream Participant Certificates Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Stream Participant Certificates Python: Email deliverability (required for real sending)**
- **Stream Participant Certificates Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Stream Participant Certificates Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Stream Participant Certificates Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**Stream Participant Certificates Python: PDF**
- **Stream Participant Certificates Python:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
