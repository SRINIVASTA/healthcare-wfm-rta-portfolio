# scripts/send_email_report.py
"""
SMTP Pipeline supporting multi-part payloads for automated 24/7 Healthcare WFM & RTA
Shift Handover Report distribution. Reads credentials from `st.secrets` (`[gmail]`, `[smtp]`, or `[header]`).
"""

from __future__ import annotations

from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import smtplib
from typing import Tuple

import streamlit as st


class WFMHandoverEmailService:
    """SMTP Pipeline supporting multi-part payloads for automated WFM & RTA PDF distribution."""

    @staticmethod
    def send_pdf_bytes(
        recipient_string: str,
        pdf_bytes: bytes,
        filename: str,
        sender_email: str,
        app_password: str,
        subject: str | None = None,
        body: str | None = None,
    ) -> int:
        if not pdf_bytes:
            raise ValueError("PDF payload is empty.")

        recipient_list = [
            email.strip()
            for email in recipient_string.split(",")
            if email.strip()
        ]
        if not recipient_list:
            raise ValueError("No valid recipient email addresses found.")

        email_subject = (
            subject
            or "24/7 Healthcare WFM & RTA Shift Handover Report"
        )
        email_body = (
            body
            or (
                "Hello,\n\n"
                "Please find attached the automated 24/7 WFM & RTA Shift Handover Report.\n\n"
                "Regards,\n"
                "WFM & RTA Command Center"
            )
        )

        clean_sender = sender_email.strip()
        clean_pwd = app_password.strip().replace(" ", "")

        msg = MIMEMultipart()
        msg["From"] = clean_sender
        msg["To"] = ", ".join(recipient_list)
        msg["Subject"] = email_subject

        msg.attach(MIMEText(email_body, "plain"))

        part = MIMEApplication(pdf_bytes, Name=filename)
        part["Content-Disposition"] = f'attachment; filename="{filename}"'
        msg.attach(part)

        server = smtplib.SMTP("smtp.gmail.com", 587, timeout=20)
        try:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(clean_sender, clean_pwd)
            server.sendmail(clean_sender, recipient_list, msg.as_string())
        finally:
            server.quit()

        return len(recipient_list)


def send_handover_email(
    selected_date: str,
    handover_text: str,
    pdf_bytes: bytes,
    recipient_email: str | None = None,
    filename: str | None = None,
) -> Tuple[bool, str]:
    """Helper wrapper called by `app.py` using credentials stored in `st.secrets`."""
    try:
        gmail_cfg = st.secrets.get("gmail", {})
        smtp_cfg = st.secrets.get("smtp", {})
        header_cfg = st.secrets.get("header", {})

        sender_email = (
            gmail_cfg.get("username")
            or gmail_cfg.get("sender_email")
            or smtp_cfg.get("sender_email")
            or smtp_cfg.get("username")
            or header_cfg.get("username", "")
        )
        app_password = (
            gmail_cfg.get("app_password")
            or gmail_cfg.get("password")
            or smtp_cfg.get("app_password")
            or smtp_cfg.get("password")
            or header_cfg.get("app_password", "")
        )
        target_recipients = (
            (recipient_email or "").strip()
            or gmail_cfg.get("recipients")
            or smtp_cfg.get("recipients")
            or sender_email
        )

        if not sender_email or not app_password:
            return (
                False,
                "Missing `[gmail]` (`username`, `app_password`) or `[smtp]` in `.streamlit/secrets.toml`.",
            )

        safe_filename = filename or f"WFM_Handover_Report_{selected_date}.pdf"
        company_title = header_cfg.get("company_name", "Healthcare WFM & RTA Command Center")
        founder_sig = header_cfg.get("founder_name", "")

        subject = f"24/7 WFM & RTA Shift Handover ({selected_date}) | {company_title}"
        body = (
            f"Dear Operations Team / Stakeholders,\n\n"
            f"Please find attached the 24/7 WFM & RTA Shift Handover Report for {selected_date}, "
            f"including 3-shift live headcount, call volume variance, real-time SLA, and mitigation actions.\n\n"
            f"--- EXECUTIVE SUMMARY ---\n"
            f"{handover_text}\n\n"
            f"Best regards,\n"
            f"{founder_sig}\n"
            f"{company_title}"
        )

        sent_count = WFMHandoverEmailService.send_pdf_bytes(
            recipient_string=target_recipients,
            pdf_bytes=pdf_bytes,
            filename=safe_filename,
            sender_email=sender_email,
            app_password=app_password,
            subject=subject,
            body=body,
        )
        return True, f"Shift Handover PDF successfully emailed to {sent_count} recipient(s)!"
    except Exception as exc:
        return False, f"Email delivery failed: {exc}"
