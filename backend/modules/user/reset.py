import hmac
import logging
import smtplib
import ssl
from datetime import timedelta
from email.message import EmailMessage
from secrets import randbelow

from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.common.api import api_error
from backend.common.model import utc_now
from backend.config import Settings

from .models import PasswordReset, User

log = logging.getLogger(__name__)
RESET_TTL = timedelta(minutes=10)
RESET_COOLDOWN = timedelta(minutes=1)


def digest(settings: Settings, user_id: str, code: str) -> str:
    secret = settings.jwt_secret.get_secret_value().encode()
    return hmac.digest(secret, f"reset:{user_id}:{code}".encode(), "sha256").hex()


def send_code(settings: Settings, email: str, code: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_sender
    message["To"] = email
    message["Subject"] = "TravelPlanner 密码重置"
    message.set_content(f"您的密码重置验证码是 {code}，10 分钟内有效。")
    context = ssl.create_default_context()
    if settings.smtp_ssl:
        transport = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=8, context=context)
    else:
        transport = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8)
    with transport as smtp:
        if not settings.smtp_ssl:
            smtp.starttls(context=context)
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        smtp.send_message(message)


def issue_code(db: Session, settings: Settings, user: User) -> None:
    code = f"{randbelow(1_000_000):06d}"
    hashed = digest(settings, user.id, code)
    now = utc_now()
    values = {"digest": hashed, "issued_at": now, "expires_at": now + RESET_TTL, "attempts_left": 5}
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    stmt = insert(PasswordReset).values(user_id=user.id, **values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[PasswordReset.user_id],
        set_=values,
        where=PasswordReset.issued_at <= now - RESET_COOLDOWN,
    ).returning(PasswordReset.user_id)
    issued = db.scalar(stmt)
    db.commit()
    if issued and user.email:
        try:
            send_code(settings, user.email, code)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            log.warning("密码重置邮件投递失败（%s）", type(exc).__name__)
            db.execute(
                delete(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.digest == hashed)
            )
            db.commit()


def consume_code(db: Session, settings: Settings, user_id: str, code: str) -> None:
    active = (
        PasswordReset.user_id == user_id,
        PasswordReset.expires_at > utc_now(),
        PasswordReset.attempts_left > 0,
    )
    hashed = digest(settings, user_id, code)
    if db.scalar(
        delete(PasswordReset).where(*active, PasswordReset.digest == hashed).returning(PasswordReset.user_id)
    ):
        return
    db.execute(update(PasswordReset).where(*active).values(attempts_left=PasswordReset.attempts_left - 1))
    db.commit()
    raise api_error(400, "invalid_captcha", "验证码无效或已过期")
