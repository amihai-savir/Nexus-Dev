"""Active Directory SSO authentication service.

Supports Windows Integrated Authentication (Kerberos/NTLM) for automatic login.
"""
import os
from typing import Optional
from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.core.security import create_access_token


class SSOService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.ad_domain = os.getenv("AD_DOMAIN", "")  # e.g., "CORP"
        self.ad_server = os.getenv("AD_SERVER", "")  # e.g., "ldap://dc.corp.local"
        self.auto_create_users = os.getenv("SSO_AUTO_CREATE_USERS", "true").lower() == "true"

    async def authenticate_from_windows(self, request: Request) -> Optional[dict]:
        """Authenticate user from Windows credentials (NTLM/Kerberos).
        
        This method extracts the Windows username from the request headers
        and authenticates against Active Directory.
        
        Returns:
            dict with access_token and user info, or None if auth fails
        """
        # Check for Windows authentication header
        # IIS/Windows Server sets REMOTE_USER or HTTP_X_REMOTE_USER
        username = (
            request.headers.get("X-Remote-User") or
            request.headers.get("Remote-User") or
            request.scope.get("user")
        )

        # TEST MODE: If SSO_TEST_MODE is enabled, use current Windows user
        test_mode = os.getenv("SSO_TEST_MODE", "false").lower() == "true"
        if not username and test_mode:
            import getpass
            try:
                username = getpass.getuser()  # Get current Windows username
                print(f"[SSO TEST MODE] Using current Windows user: {username}")
            except Exception:
                pass

        if not username:
            return None

        # Parse domain\username or username@domain format
        if "\\" in username:
            domain, user_name = username.split("\\", 1)
        elif "@" in username:
            user_name, domain = username.split("@", 1)
        else:
            user_name = username
            domain = self.ad_domain

        # Normalize username
        user_name = user_name.lower().strip()

        if not user_name:
            return None

        # Check if user exists in database
        result = await self.db.execute(
            select(User).where(User.username == user_name)
        )
        user = result.scalar_one_or_none()

        # Auto-create user if enabled
        if not user and self.auto_create_users:
            user = await self._create_ad_user(user_name, domain)

        if not user:
            raise HTTPException(401, f"User {user_name} not found and auto-creation is disabled")

        if not user.is_active:
            raise HTTPException(401, "User account is disabled")

        # Create JWT token
        access_token = create_access_token(data={"sub": str(user.id)})

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role.value if hasattr(user.role, 'value') else str(user.role),
                "is_active": user.is_active,
                "created_at": user.created_at.isoformat() if user.created_at else "",
            },
        }

    async def _create_ad_user(self, username: str, domain: str) -> User:
        """Create a new user from Active Directory information.
        
        In a full implementation, this would query AD for user details
        (email, full name, groups, etc.) using LDAP.
        """
        # TODO: Query Active Directory for user details
        # Example with python-ldap:
        # import ldap
        # conn = ldap.initialize(self.ad_server)
        # conn.simple_bind_s(f"{domain}\\{service_account}", password)
        # result = conn.search_s(
        #     f"DC={domain.replace('.', ',DC=')}",
        #     ldap.SCOPE_SUBTREE,
        #     f"(sAMAccountName={username})",
        #     ["mail", "displayName", "memberOf"]
        # )
        # user_data = result[0][1]

        # For now, create with basic info
        user = User(
            username=username,
            email=f"{username}@{domain.lower()}",
            full_name=username.title(),
            hashed_password="",  # No password for SSO users
            is_active=True,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def validate_ad_credentials(self, username: str, password: str) -> bool:
        """Validate credentials against Active Directory.
        
        This is used for manual login when Windows auth is not available.
        """
        if not self.ad_server:
            return False

        try:
            # TODO: Implement LDAP bind to validate credentials
            # import ldap
            # conn = ldap.initialize(self.ad_server)
            # conn.simple_bind_s(f"{self.ad_domain}\\{username}", password)
            # conn.unbind_s()
            # return True
            pass
        except Exception:
            return False

        return False

    async def sync_ad_groups(self, user: User) -> list[str]:
        """Sync user's Active Directory groups.
        
        Returns list of group names the user belongs to.
        This can be used for role-based access control.
        """
        # TODO: Query AD for user's group membership
        # Example groups: ["Domain Users", "Engineering", "Admins"]
        return []
