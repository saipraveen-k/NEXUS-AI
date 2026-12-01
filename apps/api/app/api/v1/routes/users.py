from fastapi import APIRouter, Response

from app.api.deps import PrincipalDep, UserDbDep
from app.schemas.errors import error_responses
from app.schemas.users import UserMe
from app.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/me",
    response_model=UserMe,
    responses=error_responses(401),
    summary="The signed-in user and their organization memberships",
)
async def read_me(principal: PrincipalDep, session: UserDbDep, response: Response) -> UserMe:
    response.headers["Cache-Control"] = "no-store"
    return await user_service.get_me(session, principal.user_id)
