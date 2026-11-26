"""SMS sending. Providers: "log" (writes to the server log, for testing) and "africastalking" (Rwanda is supported).
Nothing is sent unless SMS_PROVIDER is set, so a fresh install never sends a message by accident."""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)


def normalize_phone(raw: str | None) -> str | None:
    """Turn what a farmer typed into +E.164, or None if it does not look like a real number.
    Rwandan numbers can be written 0788 123 456, 788123456, 250788123456 or +250 788 123 456."""
    if not raw:
        return None
    digits = re.sub(r"[^\d+]", "", raw)
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if digits.startswith("+"):
        body = digits[1:]
    elif digits.startswith("250") and len(digits) == 12:
        body = digits
    elif digits.startswith("07") and len(digits) == 10:
        body = "250" + digits[1:]
    elif digits.startswith("7") and len(digits) == 9:
        body = "250" + digits
    else:
        return None
    if not body.isdigit() or not 8 <= len(body) <= 15:
        return None
    return "+" + body


class SmsSender:
    def __init__(self, config):
        self.cfg = config

    @property
    def provider(self) -> str:
        return (self.cfg.SMS_PROVIDER or "").lower()

    @property
    def enabled(self) -> bool:
        if self.provider == "log":
            return True
        return self.provider == "africastalking" and bool(self.cfg.AT_USERNAME and self.cfg.AT_API_KEY)

    def send(self, to: str, message: str) -> str:
        """Returns "sent", "not_configured" or "failed"."""
        if not self.enabled:
            return "not_configured"
        if self.provider == "log":
            log.warning("SMS to %s: %s", to, message)
            return "sent"
        return self._africastalking(to, message)

    # kept separate so tests can replace the network call
    def _post(self, url: str, headers: dict, data: dict) -> dict:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 (fixed https URL)
            return json.loads(resp.read().decode("utf-8"))

    def _africastalking(self, to: str, message: str) -> str:
        host = "api.sandbox.africastalking.com" if self.cfg.AT_USERNAME == "sandbox" else "api.africastalking.com"
        data = {"username": self.cfg.AT_USERNAME, "to": to, "message": message}
        if self.cfg.AT_SENDER_ID:
            data["from"] = self.cfg.AT_SENDER_ID
        try:
            result = self._post(f"https://{host}/version1/messaging",
                                {"apiKey": self.cfg.AT_API_KEY, "Accept": "application/json",
                                 "Content-Type": "application/x-www-form-urlencoded"}, data)
            recipients = (result.get("SMSMessageData") or {}).get("Recipients") or []
            if recipients and all(str(r.get("statusCode")) in ("100", "101", "102") for r in recipients):
                return "sent"
            log.error("Africa's Talking did not accept the message: %s", result)
            return "failed"
        except (urllib.error.URLError, TimeoutError, ValueError):
            log.exception("Could not reach Africa's Talking")
            return "failed"
