from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from fastapi import HTTPException
from typing import List, Optional, Dict, Set, Tuple
from app.models.link import EntityLink, EntityType, LinkType, LinkConfidence
from app.schemas.link import (
    EntityLinkCreate, EntityLinkResponse, ConnectionScoreResponse, TraceResult,
)


# Required links per entity type for full connectivity
REQUIRED_LINKS: Dict[EntityType, List[EntityType]] = {
    EntityType.STORY: [EntityType.FEATURE, EntityType.DESIGN_DOC, EntityType.PR],
    EntityType.BUG: [EntityType.FEATURE, EntityType.COMMIT, EntityType.DESIGN_DOC],
    EntityType.FEATURE: [EntityType.EPIC, EntityType.STORY],
    EntityType.EPIC: [EntityType.INITIATIVE, EntityType.FEATURE],
    EntityType.PR: [EntityType.STORY],
    EntityType.PAGE: [EntityType.FEATURE],  # At least one entity link
}


class LinkService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_link(self, data: EntityLinkCreate, created_by_id: int) -> EntityLink:
        # Check for duplicate
        result = await self.db.execute(
            select(EntityLink).where(
                and_(
                    EntityLink.source_entity_type == data.source_entity_type,
                    EntityLink.source_entity_id == data.source_entity_id,
                    EntityLink.target_entity_type == data.target_entity_type,
                    EntityLink.target_entity_id == data.target_entity_id,
                    EntityLink.link_type == data.link_type,
                )
            )
        )
        if result.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Link already exists")

        link = EntityLink(
            source_entity_type=data.source_entity_type,
            source_entity_id=data.source_entity_id,
            target_entity_type=data.target_entity_type,
            target_entity_id=data.target_entity_id,
            link_type=data.link_type,
            confidence=data.confidence,
            confidence_score=data.confidence_score,
            description=data.description,
            created_by_id=created_by_id,
        )
        self.db.add(link)
        await self.db.flush()
        await self.db.refresh(link)
        return link

    async def get_links_for_entity(
        self,
        entity_type: EntityType,
        entity_id: int,
        direction: str = "both",  # "outgoing", "incoming", "both"
    ) -> List[EntityLink]:
        conditions = []
        if direction in ("outgoing", "both"):
            conditions.append(
                and_(
                    EntityLink.source_entity_type == entity_type,
                    EntityLink.source_entity_id == entity_id,
                )
            )
        if direction in ("incoming", "both"):
            conditions.append(
                and_(
                    EntityLink.target_entity_type == entity_type,
                    EntityLink.target_entity_id == entity_id,
                )
            )

        result = await self.db.execute(
            select(EntityLink).where(or_(*conditions)).order_by(EntityLink.created_at.desc())
        )
        return list(result.scalars().all())

    async def delete_link(self, link_id: int) -> None:
        result = await self.db.execute(select(EntityLink).where(EntityLink.id == link_id))
        link = result.scalar_one_or_none()
        if not link:
            raise HTTPException(status_code=404, detail="Link not found")
        await self.db.delete(link)

    async def compute_connection_score(
        self, entity_type: EntityType, entity_id: int
    ) -> ConnectionScoreResponse:
        """Compute the connection score for an entity based on required links."""
        links = await self.get_links_for_entity(entity_type, entity_id, direction="both")

        required = REQUIRED_LINKS.get(entity_type, [])
        if not required:
            return ConnectionScoreResponse(
                entity_type=entity_type,
                entity_id=entity_id,
                score=1.0 if links else 0.0,
                total_links=len(links),
                required_links=0,
                missing_link_types=[],
                status="fully_connected" if links else "orphaned",
            )

        # Check which required link types are satisfied
        linked_types: Set[EntityType] = set()
        for link in links:
            if link.source_entity_type == entity_type and link.source_entity_id == entity_id:
                linked_types.add(link.target_entity_type)
            else:
                linked_types.add(link.source_entity_type)

        missing = [rt.value for rt in required if rt not in linked_types]
        satisfied = len(required) - len(missing)
        score = satisfied / len(required) if required else 1.0

        if score >= 1.0:
            link_status = "fully_connected"
        elif score > 0:
            link_status = "partially_connected"
        else:
            link_status = "orphaned"

        return ConnectionScoreResponse(
            entity_type=entity_type,
            entity_id=entity_id,
            score=round(score, 2),
            total_links=len(links),
            required_links=len(required),
            missing_link_types=missing,
            status=link_status,
        )

    async def forward_trace(
        self,
        entity_type: EntityType,
        entity_id: int,
        max_depth: int = 5,
        visited: Optional[Set[Tuple[str, int]]] = None,
    ) -> TraceResult:
        """Forward trace: follow outgoing links recursively."""
        if visited is None:
            visited = set()

        key = (entity_type.value, entity_id)
        if key in visited:
            return TraceResult(
                entity_type=entity_type,
                entity_id=entity_id,
                link_type=LinkType.RELATED_TO,
                depth=0,
            )
        visited.add(key)

        result = TraceResult(
            entity_type=entity_type,
            entity_id=entity_id,
            link_type=LinkType.TRACES_TO,
            depth=0,
        )

        if max_depth <= 0:
            return result

        # Get outgoing links
        links = await self.get_links_for_entity(entity_type, entity_id, direction="outgoing")
        for link in links:
            child = await self.forward_trace(
                link.target_entity_type,
                link.target_entity_id,
                max_depth - 1,
                visited,
            )
            child.link_type = link.link_type
            child.depth = max_depth
            result.children.append(child)

        return result

    async def backward_trace(
        self,
        entity_type: EntityType,
        entity_id: int,
        max_depth: int = 5,
        visited: Optional[Set[Tuple[str, int]]] = None,
    ) -> TraceResult:
        """Backward trace: follow incoming links recursively to find origin."""
        if visited is None:
            visited = set()

        key = (entity_type.value, entity_id)
        if key in visited:
            return TraceResult(
                entity_type=entity_type,
                entity_id=entity_id,
                link_type=LinkType.RELATED_TO,
                depth=0,
            )
        visited.add(key)

        result = TraceResult(
            entity_type=entity_type,
            entity_id=entity_id,
            link_type=LinkType.TRACES_TO,
            depth=0,
        )

        if max_depth <= 0:
            return result

        # Get incoming links
        links = await self.get_links_for_entity(entity_type, entity_id, direction="incoming")
        for link in links:
            parent = await self.backward_trace(
                link.source_entity_type,
                link.source_entity_id,
                max_depth - 1,
                visited,
            )
            parent.link_type = link.link_type
            parent.depth = max_depth
            result.children.append(parent)

        return result

    async def get_orphaned_entities(self, entity_type: Optional[EntityType] = None) -> List[dict]:
        """Find entities with no links (orphans)."""
        # This is a simplified version - in production, you'd query each entity table
        # and LEFT JOIN with entity_links to find unlinked ones
        query = select(
            EntityLink.source_entity_type,
            EntityLink.source_entity_id,
        ).distinct()

        if entity_type:
            query = query.where(EntityLink.source_entity_type == entity_type)

        result = await self.db.execute(query)
        linked_entities = set((row[0], row[1]) for row in result.all())

        # Also check target side
        query2 = select(
            EntityLink.target_entity_type,
            EntityLink.target_entity_id,
        ).distinct()
        if entity_type:
            query2 = query2.where(EntityLink.target_entity_type == entity_type)

        result2 = await self.db.execute(query2)
        linked_entities.update((row[0], row[1]) for row in result2.all())

        return [
            {"entity_type": et, "entity_id": eid}
            for et, eid in linked_entities
        ]
