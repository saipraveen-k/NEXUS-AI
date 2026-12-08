import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import (
    FactoryDep,
    OrgContext,
    PrincipalDep,
    RequestContextDep,
    UserDbDep,
    resolve_org_context,
)
from app.core.errors import ConflictError, ForbiddenError
from app.db.session import tenant_session
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.organizations import (
    MemberOut,
    OrganizationCreate,
    OrganizationOut,
    OrganizationPolicy,
    OrganizationPolicyUpdate,
    OrganizationUpdate,
    OrganizationWithRole,
)
from app.schemas.plans import PlanUsageOut
from app.services import audit, plans
from app.services import organizations as org_service

router = APIRouter(prefix="/organizations", tags=["organizations"])

_NOT_FOUND = error_responses(401, 404)


async def path_org_context(
    organization_id: uuid.UUID, principal: PrincipalDep, factory: FactoryDep
) -> OrgContext:
    return await resolve_org_context(factory, principal, organization_id)


PathOrgDep = Annotated[OrgContext, Depends(path_org_context)]


@router.post(
    "",
    response_model=OrganizationWithRole,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 409),
    summary="Create an organization; the caller becomes its owner",
)
async def create_organization(
    body: OrganizationCreate, principal: PrincipalDep, session: UserDbDep, ctx: RequestContextDep
) -> OrganizationWithRole:
    return await org_service.create_organization(
        session, user_id=principal.user_id, data=body, ctx=ctx
    )


@router.get(
    "",
    response_model=list[OrganizationWithRole],
    summary="Organizations the caller belongs to",
)
async def list_organizations(
    principal: PrincipalDep, session: UserDbDep
) -> list[OrganizationWithRole]:
    return await org_service.list_organizations(session, principal.user_id)


@router.get("/{organization_id}", response_model=OrganizationWithRole, responses=_NOT_FOUND)
async def read_organization(org: PathOrgDep, factory: FactoryDep) -> OrganizationWithRole:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        entity = await org_service.get_organization(session, org.organization_id)
    return OrganizationWithRole(
        **OrganizationOut.model_validate(entity).model_dump(), role=org.role
    )


@router.patch(
    "/{organization_id}",
    response_model=OrganizationWithRole,
    responses=error_responses(401, 403, 404),
    summary="Rename an organization (admin or owner)",
)
async def update_organization(
    body: OrganizationUpdate, org: PathOrgDep, factory: FactoryDep, ctx: RequestContextDep
) -> OrganizationWithRole:
    if not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only admins and owners can change organization settings.")
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        entity = await org_service.rename_organization(
            session,
            organization_id=org.organization_id,
            name=body.name,
            user_id=org.principal.user_id,
            ctx=ctx,
        )
    return OrganizationWithRole(
        **OrganizationOut.model_validate(entity).model_dump(), role=org.role
    )


@router.get(
    "/{organization_id}/members",
    response_model=list[MemberOut],
    responses=_NOT_FOUND,
    summary="Members of an organization",
)
async def list_members(org: PathOrgDep, factory: FactoryDep) -> list[MemberOut]:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        return await org_service.list_members(session, org.organization_id)


@router.patch(
    "/{organization_id}/settings",
    response_model=OrganizationWithRole,
    responses=error_responses(401, 403, 404, 409),
    summary="Change the organization's policy: agent actions, approvals, two-factor (admin+)",
)
async def update_settings(
    body: OrganizationPolicyUpdate, org: PathOrgDep, factory: FactoryDep, ctx: RequestContextDep
) -> OrganizationWithRole:
    if not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only admins and owners can change organization policy.")
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        entity = await org_service.get_organization(session, org.organization_id)
        current = OrganizationPolicy.model_validate(entity.settings or {})
        updated = current.model_copy(update=body.model_dump(exclude_none=True))
        turning_on = updated.require_two_factor and not current.require_two_factor
        if turning_on and not org.principal.mfa_enabled:
            raise ConflictError(
                "Turn on two-factor sign-in for your own account first, so you aren't locked out."
            )
        if updated != current:
            entity.settings = updated.model_dump()
            audit.record(
                session,
                action="organization.policy_updated",
                ctx=ctx,
                actor_user_id=org.principal.user_id,
                organization_id=org.organization_id,
                resource_type="organization",
                resource_id=org.organization_id,
                details={"from": current.model_dump(), "to": updated.model_dump()},
            )
            await session.commit()
    return OrganizationWithRole(
        **OrganizationOut.model_validate(entity).model_dump(), role=org.role
    )


@router.get(
    "/{organization_id}/usage",
    response_model=PlanUsageOut,
    responses=_NOT_FOUND,
    summary="The organization's plan, its limits and current usage (counted from records)",
)
async def read_usage(org: PathOrgDep, factory: FactoryDep) -> PlanUsageOut:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        return await plans.usage(session, org.organization_id)
