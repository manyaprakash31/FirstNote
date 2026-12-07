import smtplib
import uuid
from dataclasses import dataclass
from email.message import EmailMessage

from app.config import settings


@dataclass
class SendResult:
    status: str  # "test_sent" | "failed" | "delivery_uncertain"
    delivery_target: str
    message_id: str
    transport_label: str
    error_message: str | None = None


def send_to_test_inbox(
    subject: str,
    body: str,
    founder_name: str,
    startup_name: str,
    outreach_id: int,
) -> SendResult:
    """Deliver plain-text message strictly to server-configured test inbox or isolated receipt."""
    delivery_target = settings.test_inbox_address
    message_id = f"<firstnote-{outreach_id}-{uuid.uuid4().hex[:12]}@firstnote.local>"

    if "\r" in subject or "\n" in subject:
        return SendResult(
            status="failed",
            delivery_target=delivery_target,
            message_id=message_id,
            transport_label="Rejected before transport",
            error_message="Rejected: subject contains invalid header newline characters.",
        )

    if settings.delivery_mode == "receipt_only":
        return SendResult(
            status="test_sent",
            delivery_target=delivery_target,
            message_id=message_id,
            transport_label="Isolated Preview Receipt (no external SMTP sent)",
        )

    transport_label = f"Local Mailpit SMTP ({settings.smtp_host}:{settings.smtp_port})"
    msg = EmailMessage()
    msg["From"] = settings.smtp_from_address
    msg["To"] = delivery_target
    msg["Subject"] = subject
    msg["Message-ID"] = message_id
    msg["X-FirstNote-Mode"] = "test-inbox-only"
    msg["X-FirstNote-Outreach-Id"] = str(outreach_id)
    msg["X-FirstNote-Context-Founder"] = " ".join(founder_name.split())[:100]
    msg["X-FirstNote-Context-Startup"] = " ".join(startup_name.split())[:100]
    msg.set_content(body)

    try:
        with smtplib.SMTP(
            host=settings.smtp_host,
            port=settings.smtp_port,
            timeout=settings.smtp_timeout_seconds,
        ) as smtp:
            refused = smtp.send_message(msg)
            if refused:
                return SendResult(
                    status="failed",
                    delivery_target=delivery_target,
                    message_id=message_id,
                    transport_label=transport_label,
                    error_message=f"SMTP server refused recipient: {list(refused.keys())}",
                )
        return SendResult(
            status="test_sent",
            delivery_target=delivery_target,
            message_id=message_id,
            transport_label=transport_label,
        )
    except TimeoutError as exc:
        # Never automatically retry when delivery outcome is uncertain.
        return SendResult(
            status="delivery_uncertain",
            delivery_target=delivery_target,
            message_id=message_id,
            transport_label=transport_label,
            error_message=(
                f"SMTP delivery timed out ({exc}). Delivery is uncertain; do not auto-retry "
                f"until checking the test inbox."
            ),
        )
    except (smtplib.SMTPException, OSError) as exc:
        return SendResult(
            status="failed",
            delivery_target=delivery_target,
            message_id=message_id,
            transport_label=transport_label,
            error_message=f"SMTP delivery failed: {exc}",
        )
