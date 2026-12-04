"""Team management, invitations, agent activity statistics and usage."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import (
    FactoryDep,
    OrgContextDep,
    OrgDbDep,
    PrincipalDep,
    RequestContextDep,
    SettingsDep,
    resolve_org_context,
)
from app.api.v1.routes.organizations import PathOrgDep
from app.core.errors import ForbiddenError
from app.db.session import system_session, tenant_session
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.team import (
    InvitationAccepted,
    InvitationCreate,
    InvitationCreated,
    InvitationOut,
    InvitationPreview,
    InvitationToken,
    RoleChange,
)
from app.services import insights
from app.services import team as team_service

router = APIRouter(tags=["team"])


def _require_admin(role: MembershipRole) -> None:
    if not role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only admins and owners can manage the team.")


@router.post(
    "/organizations/{organization_id}/invitations",
    response_model=InvitationCreated,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409),
    summary="Invite someone by email (the link is returned once)",
)
async def create_invitation(
    body: InvitationCreate,
    org: PathOrgDep,
    factory: FactoryDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> InvitationCreated:
    _require_admin(org.role)
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        return await team_service.create_invitation(
            session,
            org=org,
            email=body.email,
            role=body.role,
            web_url=settings.public_web_url,
            ctx=ctx,
        )


@router.get(
    "/organizations/{organization_id}/invitations",
    response_model=list[InvitationOut],
    responses=error_responses(401, 403, 404),
)
async def list_invitations(org: PathOrgDep, factory: FactoryDep) -> list[InvitationOut]:
    _require_admin(org.role)
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        return await team_service.list_invitations(session)


@router.delete(
    "/organizations/{organization_id}/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409),
)
async def revoke_invitation(
    invitation_id: uuid.UUID, org: PathOrgDep, factory: FactoryDep, ctx: RequestContextDep
) -> Response:
    _require_admin(org.role)
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        await team_service.revoke_invitation(session, org=org, invitation_id=invitation_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/organizations/{organization_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409),
    summary="Change a member's role",
)
async def change_role(
    user_id: uuid.UUID,
    body: RoleChange,
    org: PathOrgDep,
    factory: FactoryDep,
    ctx: RequestContextDep,
) -> Response:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        await team_service.change_role(session, org=org, user_id=user_id, role=body.role, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/organizations/{organization_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409),
    summary="Remove a member (or leave, when removing yourself)",
)
async def remove_member(
    user_id: uuid.UUID, org: PathOrgDep, factory: FactoryDep, ctx: RequestContextDep
) -> Response:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        await team_service.remove_member(session, org=org, user_id=user_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/invitations/preview",
    response_model=InvitationPreview,
    responses=error_responses(401, 404),
    summary="What an invitation link grants (requires sign-in)",
)
async def preview_invitation(
    body: InvitationToken, principal: PrincipalDep, factory: FactoryDep
) -> InvitationPreview:
    async with system_session(factory) as session:
        return await team_service.preview_invitation(session, token=body.token, principal=principal)


@router.post(
    "/invitations/accept",
    response_model=InvitationAccepted,
    responses=error_responses(401, 403, 404),
)
async def accept_invitation(
    body: InvitationToken,
    principal: PrincipalDep,
    factory: FactoryDep,
    ctx: RequestContextDep,
    settings: SettingsDep,
) -> InvitationAccepted:
    if settings.require_email_verification and not principal.email_verified:
        raise ForbiddenError(
            "Verify your email address first: it proves this invitation reached you.",
            code="email_unverified",
        )
    async with system_session(factory) as session:
        organization_id = await team_service.accept_invitation(
            session, token=body.token, principal=principal, ctx=ctx
        )
    # Membership now exists: confirm through the normal tenant path.
    await resolve_org_context(factory, principal, organization_id)
    return InvitationAccepted(organization_id=organization_id)


@router.get(
    "/activity/stats",
    response_model=insights.ActivityStats,
    responses=error_responses(401, 404),
    summary="Agent run statistics for the selected organization",
)
async def activity_stats(
    _org: OrgContextDep,
    session: OrgDbDep,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
) -> insights.ActivityStats:
    return await insights.activity_stats(session, days=days)


@router.get(
    "/usage",
    response_model=insights.UsageSummary,
    responses=error_responses(401, 404),
    summary="Model token usage and estimated cost (list prices) for the selected organization",
)
async def usage(
    _org: OrgContextDep,
    session: OrgDbDep,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> insights.UsageSummary:
    return await insights.usage_summary(session, days=days)
