import html
import re
import uuid
from datetime import timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import ConflictError, PermissionDeniedError, ReconXException
from app.core.security import generate_secure_token, hash_token
from app.models.base import utc_now
from app.models.organization import Organization, OrganizationInvitation, OrganizationMembership
from app.models.user import User
from app.services.email_service import LocalMailProvider, mail_provider


def slugify(text: str) -> str:
    slug = re.sub(r'[^a-zA-Z0-9\-_]+', '-', text.strip().lower())
    return re.sub(r'-+', '-', slug).strip('-')

class OrganizationService:
    @staticmethod
    def create_organization(db: Session, user: User, name: str, slug: Optional[str] = None) -> Organization:
        base_slug = slugify(slug or name)
        final_slug = base_slug
        count = 1
        while db.query(Organization).filter(Organization.slug == final_slug).first():
            final_slug = f"{base_slug}-{count}"
            count += 1

        org = Organization(
            name=name.strip(),
            slug=final_slug,
            status="active",
            created_by=user.id
        )
        db.add(org)
        db.flush()

        membership = OrganizationMembership(
            organization_id=org.id,
            user_id=user.id,
            role="OWNER",
            status="active",
            joined_at=utc_now()
        )
        db.add(membership)
        db.commit()
        db.refresh(org)
        return org

    @staticmethod
    def get_user_organizations(db: Session, user_id: uuid.UUID) -> List[dict]:
        memberships = db.query(OrganizationMembership).filter(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active"
        ).all()

        results = []
        for m in memberships:
            results.append({
                "id": m.organization.id,
                "name": m.organization.name,
                "slug": m.organization.slug,
                "status": m.organization.status,
                "created_at": m.organization.created_at,
                "role": m.role
            })
        return results

    @staticmethod
    def get_user_role_in_org(db: Session, user_id: uuid.UUID, org_id: uuid.UUID) -> Optional[str]:
        membership = db.query(OrganizationMembership).filter(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active"
        ).first()
        return membership.role if membership else None

    @staticmethod
    async def invite_member(
        db: Session,
        inviter: User,
        org_id: uuid.UUID,
        email: str,
        role: str,
        frontend_origin: Optional[str] = None,
        custom_subject: Optional[str] = None,
        custom_message: Optional[str] = None,
        resend_reason: Optional[str] = None,
    ) -> dict:
        inviter_role = OrganizationService.get_user_role_in_org(db, inviter.id, org_id)
        if inviter_role not in ("OWNER", "ADMIN") and inviter.platform_role != "SUPER_ADMIN":
            raise PermissionDeniedError("Only organization Owners and Admins can invite new members.")

        normalized_email = email.strip().lower()

        # Check existing active membership
        existing_user = db.query(User).filter(User.email == normalized_email).first()
        if existing_user:
            existing_member = db.query(OrganizationMembership).filter(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == existing_user.id,
                OrganizationMembership.status == "active"
            ).first()
            if existing_member:
                raise ConflictError("User is already an active member of this organization.")

        # Require an explicit reason before replacing an existing active pending invitation
        existing_pending = db.query(OrganizationInvitation).filter(
            OrganizationInvitation.organization_id == org_id,
            OrganizationInvitation.email == normalized_email,
            OrganizationInvitation.accepted_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None),
            OrganizationInvitation.expires_at > utc_now(),
        ).all()
        if existing_pending:
            if not resend_reason or len(resend_reason.strip()) < 5:
                raise ReconXException(
                    400,
                    "DUPLICATE_INVITE_REASON_REQUIRED",
                    "An active invitation already exists for this email. Please provide a reason (at least 5 characters) to resend it.",
                )
            for old_inv in existing_pending:
                old_inv.revoked_at = utc_now()

        raw_token = generate_secure_token(32)
        token_hash = hash_token(raw_token)
        expires_at = utc_now() + timedelta(days=7)

        invitation = OrganizationInvitation(
            organization_id=org_id,
            email=normalized_email,
            role=role,
            token_hash=token_hash,
            expires_at=expires_at,
            invited_by=inviter.id
        )
        db.add(invitation)
        db.commit()
        db.refresh(invitation)

        org = db.query(Organization).filter(Organization.id == org_id).first()
        base_url = (frontend_origin or settings.FRONTEND_BASE_URL or "http://localhost:3000").rstrip("/")
        invite_url = f"{base_url}/accept-invite?token={raw_token}"

        safe_email = html.escape(normalized_email)
        safe_url = html.escape(invite_url)

        org_label = org.name if org else "ReconX Organization"
        inviter_label = inviter.display_name or inviter.email
        subject = (custom_subject or "").strip() or f"Invitation to join {org_label} on ReconX"
        if custom_message and custom_message.strip():
            msg_body = custom_message.strip()
            if "{{INVITE_LINK}}" in msg_body:
                text = msg_body.replace("{{INVITE_LINK}}", invite_url)
            elif invite_url not in msg_body:
                text = f"{msg_body}\n\nAccept your one-time invitation link:\n{invite_url}"
            else:
                text = msg_body
            if "Best regards," not in text:
                text = f"{text}\n\nBest regards,\n{inviter_label}\n{org_label}"
        else:
            text = (
                f"Hello,\n\n"
                f"You have been invited by {inviter_label} to join {org_label} on ReconX as a {role}.\n\n"
                f"Click this one-time link to accept your invitation:\n{invite_url}\n\n"
                f"Important: Only the verified account registered with {normalized_email} can accept this link, and it works once.\n"
                f"This invitation will expire in 7 days.\n\n"
                f"Best regards,\n{inviter_label}\n{org_label}"
            )
        safe_org = html.escape(org_label)
        safe_inviter = html.escape(inviter_label)
        safe_body_html = html.escape(text).replace("\n", "<br/>")
        body_html = (
            f"<div style='font-family:Inter,Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;padding:28px;background:#0B0B0C;color:#FFFFFF;border-radius:14px;border:1px solid #27272A;'>"
            f"<div style='font-size:11px;font-family:monospace;color:#A1A1AA;text-transform:uppercase;letter-spacing:0.1em;margin-bottom:6px;'>{safe_org}</div>"
            f"<h2 style='margin:0 0 14px;color:#C6F432;'>ReconX Organization Invitation</h2>"
            f"<p style='color:#D4D4D8;line-height:1.6;font-size:14px;'>{safe_body_html}</p>"
            f"<p style='margin:24px 0;'><a href='{safe_url}' style='display:inline-block;padding:12px 22px;background:#C6F432;color:#0B0B0C;font-weight:700;text-decoration:none;border-radius:8px;'>Accept One-Time Invitation</a></p>"
            f"<p style='color:#A1A1AA;font-size:12px;margin-top:20px;border-top:1px solid #27272A;padding-top:12px;'>Invited by <strong style='color:#FFFFFF;'>{safe_inviter}</strong> ({safe_org}). Restricted to <strong>{safe_email}</strong> — one-time use only, expires in 7 days.</p>"
            f"</div>"
        )
        sent_ok = await mail_provider.send_mail(
            normalized_email,
            subject,
            text,
            body_html,
            from_email=settings.EMAIL_FROM_NOTIFICATIONS,
            reply_to=inviter.email,
        )
        is_local_mail = isinstance(mail_provider, LocalMailProvider)
        email_error = getattr(mail_provider, "last_error", None)
        return {
            "id": invitation.id,
            "organization_id": invitation.organization_id,
            "email": invitation.email,
            "role": invitation.role,
            "expires_at": invitation.expires_at,
            "created_at": invitation.created_at,
            "accepted_at": invitation.accepted_at,
            "revoked_at": invitation.revoked_at,
            "email_sent": bool(sent_ok and not is_local_mail),
            "email_error": email_error,
            "sender_email": settings.EMAIL_FROM_NOTIFICATIONS,
            "rendered_message": text,
            "invite_url": invite_url,
        }

    @staticmethod
    def preview_invitation(db: Session, raw_token: str) -> dict:
        token_hash = hash_token(raw_token.strip())
        invitation = db.query(OrganizationInvitation).filter(
            OrganizationInvitation.token_hash == token_hash
        ).first()
        if not invitation:
            raise ReconXException(404, "INVALID_INVITATION", "Invitation link is invalid or does not exist.")

        org = db.query(Organization).filter(Organization.id == invitation.organization_id).first()
        now = utc_now()
        if invitation.accepted_at is not None:
            inv_status = "accepted"
        elif invitation.revoked_at is not None:
            inv_status = "revoked"
        elif invitation.expires_at < now:
            inv_status = "expired"
        else:
            inv_status = "valid"

        return {
            "organization_id": invitation.organization_id,
            "organization_name": org.name if org else "Organization",
            "invited_email": invitation.email,
            "role": invitation.role,
            "status": inv_status,
            "expires_at": invitation.expires_at,
        }

    @staticmethod
    def list_invitations(db: Session, user: User, org_id: uuid.UUID) -> List[OrganizationInvitation]:
        role = OrganizationService.get_user_role_in_org(db, user.id, org_id)
        if role not in ("OWNER", "ADMIN") and user.platform_role != "SUPER_ADMIN":
            raise PermissionDeniedError("Only organization Owners and Admins can view invitations.")
        return (
            db.query(OrganizationInvitation)
            .filter(OrganizationInvitation.organization_id == org_id)
            .order_by(OrganizationInvitation.created_at.desc())
            .limit(50)
            .all()
        )

    @staticmethod
    def accept_invitation(db: Session, user: User, raw_token: str) -> OrganizationMembership:
        token_hash = hash_token(raw_token.strip())
        now = utc_now()

        invitation = db.query(OrganizationInvitation).filter(
            OrganizationInvitation.token_hash == token_hash,
            OrganizationInvitation.accepted_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None)
        ).first()

        if not invitation:
            raise ReconXException(400, "INVALID_INVITATION", "Invalid or expired organization invitation.")

        if invitation.expires_at < now:
            invitation.revoked_at = now
            db.commit()
            raise ReconXException(400, "INVITATION_EXPIRED", "This organization invitation has expired.")

        # Verified email must match invitation email
        if not user.email_verified_at:
            raise PermissionDeniedError(
                "Please verify your email address before accepting this organization invitation."
            )
        if user.email.lower() != invitation.email.lower():
            raise PermissionDeniedError(
                f"This invitation was sent to {invitation.email}. Your account email is {user.email}."
            )

        # Check existing membership
        existing_membership = db.query(OrganizationMembership).filter(
            OrganizationMembership.organization_id == invitation.organization_id,
            OrganizationMembership.user_id == user.id
        ).first()

        if existing_membership:
            existing_membership.role = invitation.role
            existing_membership.status = "active"
            membership = existing_membership
        else:
            membership = OrganizationMembership(
                organization_id=invitation.organization_id,
                user_id=user.id,
                role=invitation.role,
                status="active",
                joined_at=now
            )
            db.add(membership)

        invitation.accepted_at = now
        db.commit()
        db.refresh(membership)
        return membership
