"""Send password reset codes by email with Resend when RESEND_API_KEY is set."""

import json
import os
import urllib.error
import urllib.request

RESEND_ENDPOINT = "https://api.resend.com/emails"
DEFAULT_FROM = "Cypher <onboarding@resend.dev>"


def is_configured() -> bool:
    return bool(os.environ.get("RESEND_API_KEY", "").strip())


def send_reset_code(email: str, code: str) -> bool:
    api_key = os.environ.get("RESEND_API_KEY", "").strip()
    if not api_key:
        return False
    sender = os.environ.get("RESEND_FROM", "").strip() or DEFAULT_FROM
    payload = {
        "from": sender,
        "to": [email],
        "subject": "Your Cypher password reset code",
        "text": (
            "Your Cypher password reset code is: %s\n\n"
            "Enter it on the reset page within 15 minutes.\n"
            "If you did not ask for this, ignore this email and your password stays the same.\n"
        ) % code,
    }
    request = urllib.request.Request(
        RESEND_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
