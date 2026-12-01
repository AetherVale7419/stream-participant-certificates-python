from __future__ import annotations

import argparse

from certificate_service import CertificateRequest, InfraiClient, Participant, build_certificate_batch, api_key_from_environment


def sample_request(recipient: str = "lin@example.com") -> CertificateRequest:
    return CertificateRequest(
        event_id="stream-2026-10-25",
        event_name="Storefront Live: Autumn Merch Drop",
        creator_name="Mina Chen",
        participants=(
            Participant(recipient, "Lin Zhao", True),
            Participant("rui@example.com", "Rui Wang", False),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--recipient")
    args = parser.parse_args()
    if args.live and not args.recipient:
        parser.error("--recipient is required with --live")
    request = sample_request(args.recipient) if args.recipient else sample_request()
    if not args.live:
        refs = {person.email: f"local://certificate/{person.email}" for person in request.participants}
        batch = build_certificate_batch(request, refs)
        print(f"eligible={len(batch.eligible)} messages={len(batch.messages)}")
        return

    client = InfraiClient(api_key_from_environment())
    refs: dict[str, str] = {}
    for person in request.participants:
        if person.completed:
            result = client.generate_certificate(request, person)
            if isinstance(result, dict) and result.get("job_id"):
                result = client.get_job(str(result["job_id"]))
            refs[person.email] = str(result)
    batch = build_certificate_batch(request, refs)
    print(client.send_batch(request, batch.messages))


if __name__ == "__main__":
    main()
