from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import ReconXException
from app.core.security import constant_time_compare, generate_otp_code, hash_token
from app.models.base import utc_now
from app.models.user import EmailOTP
from app.services.email_service import mail_provider


class OTPService:
    @staticmethod
    async def create_and_send_otp(db: Session, email: str, purpose: str, user_id: str = None) -> str:
        normalized_email = email.strip().lower()
        now = utc_now()

        # Check rate-limit cooldown
        recent_otp = db.query(EmailOTP).filter(
            EmailOTP.email == normalized_email,
            EmailOTP.purpose == purpose,
            EmailOTP.consumed_at.is_(None)
        ).order_by(EmailOTP.created_at.desc()).first()

        if recent_otp:
            time_since_creation = (now - recent_otp.created_at).total_seconds()
            if time_since_creation < settings.OTP_RESEND_COOLDOWN_SECONDS:
                remaining = int(settings.OTP_RESEND_COOLDOWN_SECONDS - time_since_creation)
                raise ReconXException(
                    429,
                    "OTP_COOLDOWN_ACTIVE",
                    f"Please wait {remaining} seconds before requesting a new verification code."
                )

        # Invalidate existing active OTPs for this email and purpose
        db.query(EmailOTP).filter(
            EmailOTP.email == normalized_email,
            EmailOTP.purpose == purpose,
            EmailOTP.consumed_at.is_(None)
        ).update({"consumed_at": now})

        # Generate 6-digit numeric OTP
        raw_code = generate_otp_code(6)
        hashed_code = hash_token(raw_code)
        expires_at = now + timedelta(seconds=settings.OTP_TTL_SECONDS)

        otp_record = EmailOTP(
            email=normalized_email,
            user_id=user_id,
            purpose=purpose,
            otp_hash=hashed_code,
            expires_at=expires_at,
            attempt_count=0
        )
        db.add(otp_record)
        db.commit()

        # Dispatch branded HTML + plain-text email
        is_verify = purpose == "email_verification"
        subject = "Your ReconX Verification Code" if is_verify else "ReconX Password Reset Code"
        heading = "Verify Your ReconX Account" if is_verify else "Reset Your ReconX Password"
        intro = (
            "Use the one-time verification code below to confirm your email address and activate your ReconX workspace."
            if is_verify
            else "Use the one-time security code below to reset your ReconX account password."
        )
        ttl_mins = max(1, settings.OTP_TTL_SECONDS // 60)
        text = (
            f"Hello,\n\n"
            f"Your one-time verification code is: {raw_code}\n\n"
            f"This code will expire in {ttl_mins} minutes.\n"
            f"If you did not request this, please ignore this email.\n\n"
            f"Best regards,\nReconX Security Operations"
        )
        body_html = (
            "<div style='font-family:Inter,Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;padding:28px;background:#0B0B0C;color:#F4F4F5;border-radius:14px;border:1px solid #27272A;'>"
            "<div style='display:flex;align-items:center;margin-bottom:18px;'>"
            "<span style='font-size:18px;font-weight:800;letter-spacing:-0.02em;color:#FFFFFF;'>Recon<span style='color:#C6F432;'>X</span></span>"
            "<span style='margin-left:auto;font-size:11px;font-family:monospace;color:#A1A1AA;text-transform:uppercase;letter-spacing:0.08em;'>Security Identity</span>"
            "</div>"
            f"<h2 style='margin:0 0 10px;font-size:20px;color:#FFFFFF;'>{heading}</h2>"
            f"<p style='margin:0 0 22px;color:#D4D4D8;font-size:14px;line-height:1.6;'>{intro}</p>"
            "<div style='margin:0 0 22px;padding:18px 20px;background:#141416;border:1px solid rgba(198,244,50,0.35);border-radius:12px;text-align:center;'>"
            "<div style='font-size:11px;font-family:monospace;color:#A1A1AA;text-transform:uppercase;letter-spacing:0.12em;margin-bottom:8px;'>One-Time Verification Code</div>"
            f"<div style='font-size:30px;font-weight:800;font-family:Consolas,Monaco,monospace;letter-spacing:0.28em;color:#C6F432;'>{raw_code}</div>"
            "</div>"
            f"<p style='margin:0 0 12px;color:#A1A1AA;font-size:12px;line-height:1.5;'>This code expires in <strong style='color:#FFFFFF;'>{ttl_mins} minutes</strong> and can only be used once. Never share this code with anyone.</p>"
            "<p style='margin:0;color:#71717A;font-size:12px;line-height:1.5;border-top:1px solid #27272A;padding-top:14px;'>If you did not request this, you can safely ignore this message.<br/><strong style='color:#D4D4D8;'>Best regards,</strong><br/>ReconX Security Operations</p>"
            "</div>"
        )
        await mail_provider.send_mail(
            normalized_email,
            subject,
            text,
            body_html=body_html,
            from_email=settings.EMAIL_FROM_SUPPORT,
        )
        return raw_code

    @staticmethod
    def verify_otp(db: Session, email: str, raw_code: str, purpose: str) -> EmailOTP:
        normalized_email = email.strip().lower()
        normalized_code = raw_code.strip().upper()
        now = utc_now()

        otp_record = db.query(EmailOTP).filter(
            EmailOTP.email == normalized_email,
            EmailOTP.purpose == purpose,
            EmailOTP.consumed_at.is_(None)
        ).order_by(EmailOTP.created_at.desc()).first()

        if not otp_record:
            raise ReconXException(400, "INVALID_OTP", "Invalid or expired verification code.")

        if otp_record.expires_at < now:
            otp_record.consumed_at = now
            db.commit()
            raise ReconXException(400, "EXPIRED_OTP", "Verification code has expired. Please request a new one.")

        if otp_record.attempt_count >= settings.OTP_MAX_ATTEMPTS:
            otp_record.consumed_at = now
            db.commit()
            raise ReconXException(429, "MAX_ATTEMPTS_EXCEEDED", "Too many invalid attempts. Code invalidated.")

        # Constant-time verify
        expected_hash = hash_token(normalized_code)
        if not constant_time_compare(expected_hash, otp_record.otp_hash):
            otp_record.attempt_count += 1
            db.commit()
            raise ReconXException(400, "INVALID_OTP", "Invalid verification code.")

        # Mark consumed atomically
        otp_record.consumed_at = now
        db.commit()
        return otp_record
