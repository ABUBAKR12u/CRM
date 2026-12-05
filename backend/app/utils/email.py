import logging
import smtplib
from email.message import EmailMessage

from app.utils.config import settings

logger = logging.getLogger(__name__)

RESET_TEXT = {
    "uz": ("Parolni tiklash", "Parolni tiklash uchun havola ({minutes} daqiqa amal qiladi):\n{link}"),
    "ru": ("Сброс пароля", "Ссылка для сброса пароля (действует {minutes} минут):\n{link}"),
    "en": ("Password reset", "Use this link to reset your password (valid for {minutes} minutes):\n{link}"),
}
INVITE_TEXT = {
    "uz": ("Korxonaga taklif", 'Sizni "{organization}" korxonasiga taklif qilishdi. Qo\'shilish uchun:\n{link}'),
    "ru": ("Приглашение", 'Вас пригласили в компанию "{organization}". Чтобы присоединиться:\n{link}'),
    "en": ("Invitation", 'You have been invited to "{organization}". To join, open:\n{link}'),
}


def send_email(to: str, subject: str, body: str) -> None:
    if not settings.SMTP_HOST:
        logger.info("SMTP sozlanmagan, xat yuborilmadi: %s", subject)
        return
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD.get_secret_value())
            smtp.send_message(message)
    except OSError, smtplib.SMTPException:
        logger.exception("Xat yuborilmadi: %s", subject)


def send_reset_email(email: str, token: str, locale: str) -> None:
    subject, body = RESET_TEXT.get(locale, RESET_TEXT["uz"])
    link = f"{settings.FRONTEND_URL}/{locale}/reset-password?token={token}"
    send_email(email, subject, body.format(minutes=settings.RESET_TOKEN_MINUTES, link=link))


def send_invite_email(email: str, token: str, organization: str, locale: str) -> None:
    subject, body = INVITE_TEXT.get(locale, INVITE_TEXT["uz"])
    link = f"{settings.FRONTEND_URL}/{locale}/accept-invite?token={token}"
    send_email(email, subject, body.format(organization=organization, link=link))
