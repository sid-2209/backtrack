"""
Graph Traverser

Generate and execute Neo4j Cypher queries for scene graph traversal.
"""

from typing import Optional, List, Any
from dataclasses import dataclass, field
from neo4j import AsyncDriver, AsyncSession

import structlog

from backtrack_spatial.query_parser import SpatialQuery, SpatialRelation

logger = structlog.get_logger()


@dataclass
class TraversalResult:
    """Result from graph traversal."""
    
    memory_id: str
    subject_node: dict
    object_node: Optional[dict] = None
    relationship: Optional[dict] = None
    score: float = 1.0
    path_length: int = 1
    metadata: dict = field(default_factory=dict)


class GraphTraverser:
    """
    Traverse scene graphs using Neo4j Cypher queries.
    
    Generates optimized Cypher for spatial relationship queries.
    """
    
    # Map spatial relations to Neo4j relationship types
    RELATION_TO_CYPHER = {
        SpatialRelation.LEFT_OF: "LEFT_OF",
        SpatialRelation.RIGHT_OF: "RIGHT_OF",
        SpatialRelation.ABOVE: "ABOVE",
        SpatialRelation.BELOW: "BELOW",
        SpatialRelation.CONTAINS: "CONTAINS",
        SpatialRelation.CONTAINED_BY: "CONTAINED_BY",
        SpatialRelation.OVERLAPS: "OVERLAPS",
        SpatialRelation.ADJACENT_TO: "ADJACENT_TO",
        SpatialRelation.NEAR: "NEAR",
        SpatialRelation.FAR_FROM: "FAR_FROM",
        SpatialRelation.CONNECTED_TO: "CONNECTED_TO",
        SpatialRelation.PART_OF: "PART_OF",
        SpatialRelation.USES: "USES",
        SpatialRelation.DISPLAYS: "DISPLAYS",
    }
    
    def __init__(self, driver: AsyncDriver):
        self.driver = driver
    
    async def traverse(
        self,
        query: SpatialQuery,
        user_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[TraversalResult]:
        """
        Execute graph traversal for spatial query.
        
        Args:
            query: Parsed spatial query
            user_id: Optional user filter
            limit: Maximum results
            
        Returns:
            List of traversal results
        """
        cypher, params = self._build_cypher(query, user_id, limit)
        
        logger.debug(
            "Executing graph traversal",
            cypher=cypher,
            params=params,
        )
        
        async with self.driver.session() as session:
            result = await session.run(cypher, params)
            records = await result.data()
        
        return [self._record_to_result(r) for r in records]
    
    def _build_cypher(
        self,
        query: SpatialQuery,
        user_id: Optional[str],
        limit: int,
    ) -> tuple[str, dict]:
        """Build Cypher query from spatial query."""
        params = {"limit": limit}
        
        if query.has_spatial_constraint():
            # Spatial relationship query
            rel_type = self.RELATION_TO_CYPHER.get(query.relation, "RELATED_TO")
            
            cypher = f"""
            MATCH (scene:Scene)-[:HAS_OBJECT]->(subject:Object)
            MATCH (subject)-[rel:{rel_type}]->(object:Object)
            WHERE toLower(subject.label) CONTAINS toLower($subject_label)
              AND toLower(object.label) CONTAINS toLower($object_label)
            """
            params["subject_label"] = query.subject
            params["object_label"] = query.object
            
            if user_id:
                cypher += " AND scene.user_id = $user_id"
                params["user_id"] = user_id
            
            # Add attribute filters
            for attr, value in query.attributes.items():
                cypher += f" AND subject.{attr} = ${attr}"
                params[attr] = value
            
            cypher += """
            RETURN scene.memory_id AS memory_id,
                   subject {.*, id: id(subject)} AS subject_node,
                   object {.*, id: id(object)} AS object_node,
                   type(rel) AS relationship_type,
                   rel {.*} AS relationship_props
            ORDER BY scene.created_at DESC
            LIMIT $limit
            """
        else:
            # Simple object query
            cypher = """
            MATCH (scene:Scene)-[:HAS_OBJECT]->(subject:Object)
            WHERE toLower(subject.label) CONTAINS toLower($subject_label)
            """
            params["subject_label"] = query.subject
            
            if user_id:
                cypher += " AND scene.user_id = $user_id"
                params["user_id"] = user_id
            
            # Add attribute filters
            for attr, value in query.attributes.items():
                cypher += f" AND subject.{attr} = ${attr}"
                params[attr] = value
            
            cypher += """
            RETURN scene.memory_id AS memory_id,
                   subject {.*, id: id(subject)} AS subject_node,
                   null AS object_node,
                   null AS relationship_type,
                   null AS relationship_props
            ORDER BY scene.created_at DESC
            LIMIT $limit
            """
        
        return cypher.strip(), params
    
    def _record_to_result(self, record: dict) -> TraversalResult:
        """Convert Neo4j record to TraversalResult."""
        relationship = None
        if record.get("relationship_type"):
            relationship = {
                "type": record["relationship_type"],
                **record.get("relationship_props", {}),
            }
        
        return TraversalResult(
            memory_id=record["memory_id"],
            subject_node=record["subject_node"],
            object_node=record.get("object_node"),
            relationship=relationship,
            score=1.0,
            path_length=1 if relationship else 0,
        )
    
    async def find_by_pattern(
        self,
        pattern: str,
        user_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[TraversalResult]:
        """
        Find memories by a raw Cypher pattern.
        
        Args:
            pattern: Cypher MATCH pattern
            user_id: Optional user filter
            limit: Maximum results
            
        Returns:
            List of traversal results
        """
        cypher = f"""
        MATCH {pattern}
        """
        params = {"limit": limit}
        
        if user_id:
            cypher += " WHERE scene.user_id = $user_id"
            params["user_id"] = user_id
        
        cypher += """
        RETURN scene.memory_id AS memory_id,
               collect(nodes(path)) AS nodes,
               collect(relationships(path)) AS rels
        LIMIT $limit
        """
        
        async with self.driver.session() as session:
            result = await session.run(cypher, params)
            records = await result.data()
        
        results = []
        for record in records:
            results.append(TraversalResult(
                memory_id=record["memory_id"],
                subject_node=record["nodes"][0] if record["nodes"] else {},
                object_node=record["nodes"][-1] if len(record["nodes"]) > 1 else None,
                path_length=len(record.get("rels", [])),
            ))
        
        return results
    
    async def get_scene_context(
        self,
        memory_id: str,
        max_depth: int = 2,
    ) -> dict:
        """
        Get full scene context for a memory.
        
        Returns all objects and relationships within max_depth.
        """
        cypher = """
        MATCH (scene:Scene {memory_id: $memory_id})
        OPTIONAL MATCH path = (scene)-[:HAS_OBJECT]->(obj:Object)-[*0..""" + str(max_depth) + """]->(related)
        RETURN scene {.*} AS scene,
               collect(DISTINCT obj {.*}) AS objects,
               collect(DISTINCT related {.*}) AS related,
               collect(DISTINCT relationships(path)) AS relationships
        """
        
        async with self.driver.session() as session:
            result = await session.run(cypher, {"memory_id": memory_id})
            record = await result.single()
        
        if not record:
            return {}
        
        return {
            "scene": dict(record["scene"]),
            "objects": [dict(o) for o in record["objects"]],
            "related": [dict(r) for r in record["related"] if r],
            "relationships": record["relationships"],
        }
