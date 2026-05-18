"""Permission management service for pages."""
from typing import Optional
from fastapi import HTTPException
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import PagePermission, Page, PermissionLevel
from app.models.user import User
from app.schemas.document import PagePermissionCreate


class PermissionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def grant_permission(
        self, data: PagePermissionCreate, granted_by_id: int
    ) -> PagePermission:
        """Grant a permission to a user for a page."""
        # Verify page exists
        result = await self.db.execute(select(Page).where(Page.id == data.page_id))
        page = result.scalar_one_or_none()
        if not page:
            raise HTTPException(404, "Page not found")

        # Verify user exists if user_id provided
        if data.user_id:
            result = await self.db.execute(select(User).where(User.id == data.user_id))
            user = result.scalar_one_or_none()
            if not user:
                raise HTTPException(404, "User not found")

        # Check if permission already exists
        result = await self.db.execute(
            select(PagePermission).where(
                and_(
                    PagePermission.page_id == data.page_id,
                    PagePermission.user_id == data.user_id,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            # Update existing permission
            existing.permission_level = data.permission_level
            await self.db.flush()
            await self.db.refresh(existing)
            return existing

        # Create new permission
        permission = PagePermission(
            page_id=data.page_id,
            user_id=data.user_id,
            permission_level=data.permission_level,
            granted_by_id=granted_by_id,
        )
        self.db.add(permission)
        await self.db.flush()
        await self.db.refresh(permission)
        return permission

    async def revoke_permission(self, permission_id: int, user_id: int):
        """Revoke a permission."""
        result = await self.db.execute(
            select(PagePermission).where(PagePermission.id == permission_id)
        )
        permission = result.scalar_one_or_none()
        if not permission:
            raise HTTPException(404, "Permission not found")

        await self.db.delete(permission)
        await self.db.flush()

    async def get_page_permissions(self, page_id: int) -> list[PagePermission]:
        """Get all permissions for a page."""
        result = await self.db.execute(
            select(PagePermission)
            .where(PagePermission.page_id == page_id)
            .order_by(PagePermission.created_at.desc())
        )
        return list(result.scalars().all())

    async def check_permission(
        self, page_id: int, user_id: int, required_level: PermissionLevel
    ) -> bool:
        """Check if a user has the required permission level for a page."""
        # Get page
        result = await self.db.execute(select(Page).where(Page.id == page_id))
        page = result.scalar_one_or_none()
        if not page:
            return False

        # Page author always has admin permission
        if page.author_id == user_id:
            return True

        # Check explicit permissions
        result = await self.db.execute(
            select(PagePermission).where(
                and_(
                    PagePermission.page_id == page_id,
                    or_(
                        PagePermission.user_id == user_id,
                        PagePermission.user_id.is_(None),  # Global permission
                    ),
                )
            )
        )
        permissions = list(result.scalars().all())

        if not permissions:
            # No explicit permissions - default to view for internal, deny for others
            from app.models.document import SensitivityLevel
            if page.sensitivity == SensitivityLevel.PUBLIC:
                return required_level == PermissionLevel.VIEW
            return False

        # Check if any permission grants the required level
        permission_hierarchy = {
            PermissionLevel.VIEW: 1,
            PermissionLevel.COMMENT: 2,
            PermissionLevel.EDIT: 3,
            PermissionLevel.ADMIN: 4,
        }

        required_rank = permission_hierarchy[required_level]
        for perm in permissions:
            granted_rank = permission_hierarchy[perm.permission_level]
            if granted_rank >= required_rank:
                return True

        return False

    async def can_view(self, page_id: int, user_id: int) -> bool:
        """Check if user can view page."""
        return await self.check_permission(page_id, user_id, PermissionLevel.VIEW)

    async def can_edit(self, page_id: int, user_id: int) -> bool:
        """Check if user can edit page."""
        return await self.check_permission(page_id, user_id, PermissionLevel.EDIT)

    async def can_admin(self, page_id: int, user_id: int) -> bool:
        """Check if user can manage permissions."""
        return await self.check_permission(page_id, user_id, PermissionLevel.ADMIN)
