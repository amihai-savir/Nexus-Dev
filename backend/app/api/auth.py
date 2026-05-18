from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.user import UserCreate, UserResponse, Token
from app.services.auth_service import AuthService
from app.services.sso_service import SSOService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.register(user_data)


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return await service.login(form_data.username, form_data.password)


@router.get("/sso", response_model=Token)
async def sso_login(request: Request, db: AsyncSession = Depends(get_db)):
    """Automatic login using Windows/Active Directory credentials.
    
    This endpoint checks for Windows authentication headers (NTLM/Kerberos)
    and automatically logs in the user if valid.
    
    Configure your web server (IIS, Apache, nginx) to pass Windows credentials:
    - IIS: Enable Windows Authentication
    - Apache: mod_auth_sspi or mod_authnz_external
    - nginx: auth_request with external auth service
    
    Environment variables:
    - AD_DOMAIN: Active Directory domain (e.g., "CORP")
    - AD_SERVER: LDAP server URL (e.g., "ldap://dc.corp.local")
    - SSO_AUTO_CREATE_USERS: Auto-create users from AD (default: true)
    """
    sso_service = SSOService(db)
    result = await sso_service.authenticate_from_windows(request)
    
    if not result:
        from fastapi import HTTPException
        raise HTTPException(
            401,
            "Windows authentication not available. Please use regular login or configure your web server for SSO."
        )
    
    return result
