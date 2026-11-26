"""Sends password-reset emails. Without SMTP settings the link is written to the server log."""
from __future__ import annotations

import logging
import smtplib
import threading
from email.message import EmailMessage

log = logging.getLogger(__name__)


class Mailer:
    def __init__(self, config):
        self.cfg = config

    def send_reset(self, to: str, name: str, link: str, minutes: int) -> None:
        """Fire and forget on a background thread, so response time never reveals whether the account exists."""
        threading.Thread(target=self._send, args=(to, name, link, minutes), daemon=True).start()

    def _send(self, to: str, name: str, link: str, minutes: int) -> None:
        if not self.cfg.SMTP_HOST:
            log.warning("Password reset requested for %s. SMTP is not configured, so the link is logged: %s", to, link)
            return
        msg = EmailMessage()
        msg["Subject"] = "Reset your Smart Agriculture password"
        msg["From"] = self.cfg.MAIL_FROM
        msg["To"] = to
        msg.set_content(
            f"Hello {name},\n\n"
            f"We received a request to reset your password. Open this link to choose a new one. "
            f"It works for {minutes} minutes and can be used once:\n\n{link}\n\n"
            "If you did not ask for this, you can ignore this email. Your password has not changed.\n"
        )
        try:
            with smtplib.SMTP(self.cfg.SMTP_HOST, self.cfg.SMTP_PORT, timeout=10) as smtp:
                smtp.starttls()
                if self.cfg.SMTP_USER:
                    smtp.login(self.cfg.SMTP_USER, self.cfg.SMTP_PASSWORD)
                smtp.send_message(msg)
        except Exception:  # never let a mail problem surface to the user
            log.exception("Could not send reset email to %s", to)

    def send_text(self, to: str, subject: str, body: str) -> str:
        """Send one plain-text email now. Returns "sent", "not_configured" or "failed". Used by reminders."""
        if not self.cfg.SMTP_HOST:
            return "not_configured"
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, self.cfg.MAIL_FROM, to
        msg.set_content(body)
        try:
            with smtplib.SMTP(self.cfg.SMTP_HOST, self.cfg.SMTP_PORT, timeout=15) as smtp:
                smtp.starttls()
                if self.cfg.SMTP_USER:
                    smtp.login(self.cfg.SMTP_USER, self.cfg.SMTP_PASSWORD)
                smtp.send_message(msg)
            return "sent"
        except Exception:
            log.exception("Could not send reminder email to %s", to)
            return "failed"
