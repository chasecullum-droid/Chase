"""Send emails via Gmail SMTP using an App Password.

Env vars required:
    GMAIL_ADDRESS   - your full Gmail address (e.g. you@gmail.com)
    GMAIL_APP_PASSWORD - 16-char App Password (no spaces)

Optional:
    GMAIL_FROM_NAME - display name shown in the From header
"""

from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Iterable

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


class EmailConfigError(RuntimeError):
    pass


def _get_credentials() -> tuple[str, str, str | None]:
    address = os.environ.get("GMAIL_ADDRESS")
    password = os.environ.get("GMAIL_APP_PASSWORD")
    from_name = os.environ.get("GMAIL_FROM_NAME")
    if not address or not password:
        raise EmailConfigError(
            "Missing GMAIL_ADDRESS or GMAIL_APP_PASSWORD. "
            "Set them in your environment or a .env file."
        )
    return address, password, from_name


def send_email(
    to: str | Iterable[str],
    subject: str,
    body: str,
    *,
    cc: str | Iterable[str] | None = None,
    bcc: str | Iterable[str] | None = None,
    reply_to: str | None = None,
    html: bool = False,
) -> None:
    """Send an email via Gmail SMTP. Raises on failure."""
    address, password, from_name = _get_credentials()

    msg = EmailMessage()
    msg["From"] = f"{from_name} <{address}>" if from_name else address
    msg["To"] = ", ".join([to] if isinstance(to, str) else list(to))
    msg["Subject"] = subject
    if cc:
        msg["Cc"] = ", ".join([cc] if isinstance(cc, str) else list(cc))
    if reply_to:
        msg["Reply-To"] = reply_to

    if html:
        msg.set_content("This message requires an HTML-capable email client.")
        msg.add_alternative(body, subtype="html")
    else:
        msg.set_content(body)

    recipients: list[str] = []
    recipients += [to] if isinstance(to, str) else list(to)
    if cc:
        recipients += [cc] if isinstance(cc, str) else list(cc)
    if bcc:
        recipients += [bcc] if isinstance(bcc, str) else list(bcc)

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context) as server:
        server.login(address, password)
        server.send_message(msg, from_addr=address, to_addrs=recipients)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Send an email via Gmail SMTP.")
    parser.add_argument("--to", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body", required=True, help="Body text, or '-' to read from stdin")
    parser.add_argument("--cc")
    parser.add_argument("--reply-to")
    parser.add_argument("--html", action="store_true")
    args = parser.parse_args()

    body = args.body
    if body == "-":
        import sys
        body = sys.stdin.read()

    send_email(
        to=args.to,
        subject=args.subject,
        body=body,
        cc=args.cc,
        reply_to=args.reply_to,
        html=args.html,
    )
    print(f"Sent to {args.to}")
