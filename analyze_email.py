"""Email analysis pipeline.

Analyzes an inbound email, scrubs PII, extracts the prospect's website,
determines fit for Site Impact, and (optionally) sends a reply via Gmail.

Wire your existing analyzer into `run_analysis()`. The CLI loop will print
the result and prompt you to send the drafted reply.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from typing import Optional

from send_email import EmailConfigError, send_email


EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
URL_RE = re.compile(r"https?://[^\s<>\"']+|\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>\"']*)?", re.I)


@dataclass
class AnalysisResult:
    sender_email: str
    sender_name: str
    subject: str
    scrubbed_body: str
    website: Optional[str]
    is_good_fit: bool
    fit_reason: str
    draft_subject: str
    draft_body: str
    extra: dict = field(default_factory=dict)


def scrub_pii(text: str) -> str:
    text = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = PHONE_RE.sub("[REDACTED_PHONE]", text)
    return text


def extract_website(text: str) -> Optional[str]:
    for match in URL_RE.finditer(text):
        url = match.group(0)
        if "@" in url:
            continue
        if not url.startswith("http"):
            url = "https://" + url
        return url.rstrip(".,);:")
    return None


def assess_fit(website: Optional[str], body: str) -> tuple[bool, str]:
    """Replace with your real Site Impact fit logic."""
    if not website:
        return False, "No website found in the email."
    text = body.lower()
    good_signals = ["marketing", "leads", "campaign", "audience", "advertising", "b2c", "email"]
    if any(s in text for s in good_signals):
        return True, f"Mentions marketing/lead-gen language; website {website} is reachable."
    return True, f"Website {website} present; defaulting to good fit for initial outreach."


def draft_reply(result_partial: dict) -> tuple[str, str]:
    name = result_partial.get("sender_name") or "there"
    website = result_partial.get("website") or "your website"
    fit = result_partial.get("is_good_fit")

    subject = f"Re: {result_partial.get('subject', 'Your inquiry')}"
    if fit:
        body = (
            f"Hi {name},\n\n"
            f"Thanks for reaching out. I took a look at {website} and I think Site Impact "
            f"could be a strong fit for what you're working on. We help brands like yours "
            f"reach high-intent audiences through targeted email campaigns.\n\n"
            f"Are you open to a 15-minute call this week to walk through what we'd recommend?\n\n"
            f"Best,\nChase\nSite Impact"
        )
    else:
        body = (
            f"Hi {name},\n\n"
            f"Thanks for reaching out. After reviewing your note, I don't think we're the "
            f"right fit at this time, but I appreciate you considering Site Impact.\n\n"
            f"Best,\nChase\nSite Impact"
        )
    return subject, body


def run_analysis(raw_email: str, sender_email: str, sender_name: str, subject: str) -> AnalysisResult:
    """Main analysis entry point. Swap in your real LLM/heuristic logic here."""
    scrubbed = scrub_pii(raw_email)
    website = extract_website(raw_email)
    is_fit, reason = assess_fit(website, raw_email)

    draft_subject, draft_body = draft_reply({
        "sender_name": sender_name,
        "subject": subject,
        "website": website,
        "is_good_fit": is_fit,
    })

    return AnalysisResult(
        sender_email=sender_email,
        sender_name=sender_name,
        subject=subject,
        scrubbed_body=scrubbed,
        website=website,
        is_good_fit=is_fit,
        fit_reason=reason,
        draft_subject=draft_subject,
        draft_body=draft_body,
    )


def print_analysis(r: AnalysisResult) -> None:
    line = "=" * 60
    print(f"\n{line}\nEMAIL ANALYSIS\n{line}")
    print(f"From:        {r.sender_name} <{r.sender_email}>")
    print(f"Subject:     {r.subject}")
    print(f"Website:     {r.website or '(none found)'}")
    print(f"Good fit:    {r.is_good_fit}  — {r.fit_reason}")
    print(f"\n--- Scrubbed body ---\n{r.scrubbed_body}")
    print(f"\n--- Drafted reply ---")
    print(f"To:      {r.sender_email}")
    print(f"Subject: {r.draft_subject}\n")
    print(r.draft_body)
    print(line)


def prompt_and_send(r: AnalysisResult) -> None:
    try:
        answer = input("\nWould you like to send this email response? (y/n) ").strip().lower()
    except EOFError:
        answer = "n"

    if answer != "y":
        print("Skipped. No email sent.")
        return

    try:
        send_email(to=r.sender_email, subject=r.draft_subject, body=r.draft_body)
    except EmailConfigError as e:
        print(f"Could not send: {e}", file=sys.stderr)
        return
    except Exception as e:
        print(f"Send failed: {e}", file=sys.stderr)
        return

    print(f"Sent to {r.sender_email}.")


def _demo() -> AnalysisResult:
    raw = (
        "Hi Chase, I'm Jane Doe from Acme Co (https://acme.example.com). "
        "We're looking to grow our marketing list and run email campaigns to "
        "our audience. You can reach me at jane@acme.example.com or 555-123-4567."
    )
    return run_analysis(
        raw_email=raw,
        sender_email="jane@acme.example.com",
        sender_name="Jane",
        subject="Interested in Site Impact",
    )


if __name__ == "__main__":
    result = _demo()
    print_analysis(result)
    prompt_and_send(result)
