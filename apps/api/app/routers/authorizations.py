"""Client authorization letter upload, status, signed file access, and approved domains."""

import json
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApprovedDomain, Authorization, FileObject, UserRole
from app.db.session import get_db_session
from app.schemas.authorizations import ApprovedDomainPublic, AuthorizationPublic
from app.security.rbac import AuthenticatedPrincipal, assert_row_ownership, get_current_principal
from app.services.authorizations_service import submit_authorization_request
from app.services.storage_service import (
    read_decrypted_object,
    sign_object_url,
    verify_signed_object_params,
)

router = APIRouter(tags=["authorizations"])


def _to_public(auth_obj: Authorization) -> AuthorizationPublic:
    url, _ = sign_object_url(str(auth_obj.letter_file_id))
    model = AuthorizationPublic.model_validate(auth_obj)
    model.signed_letter_url = url
    return model


@router.post(
    "/authorizations",
    response_model=AuthorizationPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_authorization(
    submitted_company: str = Form(..., min_length=2, max_length=200),
    submitted_signer: str = Form(..., min_length=2, max_length=200),
    submitted_domains: str = Form(...),
    submitted_paths: str = Form(default="/"),
    letter: UploadFile = File(...),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> AuthorizationPublic:
    """Upload an authorization letter and submit scope for Moderator review."""
    raw_bytes = await letter.read()

    def _parse_list(raw: str) -> list[str]:
        stripped = raw.strip()
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        return [item.strip() for item in stripped.split(",") if item.strip()]

    auth_obj = await submit_authorization_request(
        db,
        client_user=principal.user,
        file_bytes=raw_bytes,
        submitted_company=submitted_company,
        submitted_signer=submitted_signer,
        submitted_domains=_parse_list(submitted_domains),
        submitted_paths=_parse_list(submitted_paths) or ["/"],
    )
    return _to_public(auth_obj)


@router.get("/authorizations", response_model=list[AuthorizationPublic])
async def list_authorizations(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> list[AuthorizationPublic]:
    """List authorizations owned by caller (or all if Moderator)."""
    stmt = select(Authorization).order_by(Authorization.created_at.desc())
    if principal.user.role != UserRole.MODERATOR:
        stmt = stmt.where(Authorization.client_id == principal.user.id)
    rows = (await db.execute(stmt)).scalars().all()
    return [_to_public(row) for row in rows]


@router.get("/authorizations/files/{file_id}")
async def download_signed_letter(
    file_id: uuid.UUID,
    exp: int = Query(...),
    sig: str = Query(...),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Download encrypted letter via short-lived HMAC signed URL + RBAC ownership check."""
    if not verify_signed_object_params(str(file_id), exp, sig):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Signed URL is invalid or expired.",
        )

    file_obj = (
        await db.execute(select(FileObject).where(FileObject.id == file_id))
    ).scalar_one_or_none()
    if file_obj is None:
        raise HTTPException(status_code=404, detail="File not found.")

    assert_row_ownership(
        principal,
        file_obj.owner_id,
        bypass_roles=(UserRole.MODERATOR,),
    )
    raw = read_decrypted_object(file_obj.storage_key)
    return Response(
        content=raw,
        media_type=file_obj.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="letter-{file_id}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/domains", response_model=list[ApprovedDomainPublic])
async def list_approved_domains(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> list[ApprovedDomainPublic]:
    """List approved domains owned by caller (or all if Moderator)."""
    stmt = select(ApprovedDomain).order_by(ApprovedDomain.created_at.desc())
    if principal.user.role != UserRole.MODERATOR:
        stmt = stmt.where(ApprovedDomain.client_id == principal.user.id)
    rows = (await db.execute(stmt)).scalars().all()
    return [ApprovedDomainPublic.model_validate(row) for row in rows]
