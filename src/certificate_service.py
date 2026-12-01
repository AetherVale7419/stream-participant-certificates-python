from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from html import escape
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


base_url="https://api.infrai.cc/v1"


@dataclass(frozen=True)
class Participant:
    email: str
    display_name: str
    completed: bool


@dataclass(frozen=True)
class CertificateRequest:
    event_id: str
    event_name: str
    creator_name: str
    participants: tuple[Participant, ...]


@dataclass(frozen=True)
class CertificateBatch:
    eligible: tuple[Participant, ...]
    messages: tuple[dict[str, str], ...]


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(str(detail))
        self.code = code
        self.detail = detail
        self.status = status


def certificate_html(request: CertificateRequest, participant: Participant) -> str:
    return (
        "<html><body><h1>Completion Certificate</h1>"
        f"<p>This certifies that <strong>{escape(participant.display_name)}</strong> "
        f"completed <strong>{escape(request.event_name)}</strong>.</p>"
        f"<p>Creator: {escape(request.creator_name)}</p></body></html>"
    )


def build_certificate_batch(request: CertificateRequest, pdf_refs: dict[str, str]) -> CertificateBatch:
    eligible = tuple(person for person in request.participants if person.completed)
    messages = tuple(
        {
            "to": person.email,
            "subject": f"Your {request.event_name} completion certificate",
            "body": f"Your certificate is ready: {pdf_refs[person.email]}",
        }
        for person in eligible
    )
    return CertificateBatch(eligible=eligible, messages=messages)


class InfraiClient:
    def __init__(self, api_key: str, opener=urlopen):
        self.api_key = api_key
        self.opener = opener

    def _post(self, path: str, payload: dict[str, Any], idempotency_key: str) -> Any:
        for attempt in range(4):
            request = Request(
                f"{base_url}{path}",
                data=json.dumps(payload).encode(),
                method="POST",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": idempotency_key,
                },
            )
            try:
                response = self.opener(request)
                status = response.status
                envelope = json.loads(response.read().decode())
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode())
            except URLError as error:
                raise InfraiError("transport", str(error), 0) from error

            if status == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After", "") if hasattr(response, "headers") else ""
                delay = float(retry_after) if retry_after.isdigit() else 0.25 * (2**attempt)
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {"message": "request rejected"}
                raise InfraiError(str(error.get("code", "request_rejected")), error, status)
            if status >= 500:
                raise InfraiError("transport", envelope, status)
            return envelope.get("data")
        raise InfraiError("rate_limited", {"message": "retry limit reached"}, 429)

    def generate_certificate(self, request: CertificateRequest, participant: Participant) -> Any:
        return self._post(
            "/pdf/generate",
            {
                "html": certificate_html(request, participant),
                "page_size": "A4",
                "orientation": "portrait",
                "store": True,
            },
            f"certificate-{request.event_id}-{participant.email}",
        )

    def get_job(self, job_id: str) -> Any:
        request = Request(
            f"{base_url}/pdf/job/get/{job_id}",
            method="GET",
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        with self.opener(request) as response:
            envelope = json.loads(response.read().decode())
        if not envelope.get("ok"):
            error = envelope.get("error") or {"message": "job rejected"}
            raise InfraiError(str(error.get("code", "job_rejected")), error, response.status)
        return envelope.get("data")

    def send_batch(self, request: CertificateRequest, messages: tuple[dict[str, str], ...]) -> Any:
        return self._post(
            "/email/batch/send",
            {"messages": list(messages), "idempotency_key": f"certificate-batch-{request.event_id}"},
            f"certificate-batch-{request.event_id}",
        )


def api_key_from_environment() -> str:
    value = os.environ.get("INFRAI_API_KEY")
    if not value:
        raise RuntimeError("INFRAI_API_KEY is required for a live run")
    return value
