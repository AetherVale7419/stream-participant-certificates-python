from src.certificate_service import CertificateRequest, Participant, build_certificate_batch


def test_only_completed_participants_receive_a_certificate_message():
    request = CertificateRequest(
        event_id="event-1",
        event_name="Creator Checkout Live",
        creator_name="Ari",
        participants=(
            Participant("done@example.com", "Done", True),
            Participant("left@example.com", "Left", False),
        ),
    )

    batch = build_certificate_batch(request, {"done@example.com": "pdf://done"})

    assert [person.email for person in batch.eligible] == ["done@example.com"]
    assert [message["to"] for message in batch.messages] == ["done@example.com"]
