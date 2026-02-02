"""
Neo4j Scene Graph Persistence

Store and query scene graphs in Neo4j.
"""

from typing import Optional
import logging

from backtrack_scene_graph.graph import (
    SceneGraph,
    SceneNode,
    SceneEdge,
    BoundingBox,
    RelationType,
)

logger = logging.getLogger(__name__)


class Neo4jSceneGraphStore:
    """
    Neo4j-backed scene graph storage.
    
    Provides:
    - Graph persistence with full structure
    - Cypher-based querying
    - Spatial queries
    - Path traversal
    
    Example:
        store = Neo4jSceneGraphStore("bolt://localhost:7687", "neo4j", "password")
        
        # Store graph
        store.save(scene_graph)
        
        # Query by memory
        graph = store.get_by_memory_id(memory_id)
        
        # Find spatial relationships
        results = store.query_spatial("chart", "left_of", "table")
    """
    
    def __init__(
        self,
        uri: str = "bolt://localhost:7687",
        username: str = "neo4j",
        password: str = "backtrack_dev",
    ):
        self.uri = uri
        self.username = username
        self.password = password
        self._driver = None
    
    @property
    def driver(self):
        """Lazy connect to Neo4j."""
        if self._driver is None:
            from neo4j import GraphDatabase
            self._driver = GraphDatabase.driver(
                self.uri,
                auth=(self.username, self.password)
            )
            logger.info(f"Connected to Neo4j: {self.uri}")
        return self._driver
    
    def close(self):
        """Close the driver connection."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None
    
    def save(self, graph: SceneGraph) -> str:
        """
        Save a scene graph to Neo4j.
        
        Creates:
        - SceneGraph node
        - SceneNode nodes for each object
        - Relationship edges between nodes
        
        Returns:
            Graph ID
        """
        with self.driver.session() as session:
            # Create scene graph node
            session.run(
                """
                MERGE (g:SceneGraph {id: $id})
                SET g.memory_id = $memory_id,
                    g.image_width = $width,
                    g.image_height = $height,
                    g.node_count = $node_count,
                    g.edge_count = $edge_count,
                    g.created_at = datetime()
                """,
                id=graph.id,
                memory_id=graph.memory_id,
                width=graph.image_width,
                height=graph.image_height,
                node_count=len(graph.nodes),
                edge_count=len(graph.edges),
            )
            
            # Create nodes
            for node in graph.nodes:
                session.run(
                    """
                    MERGE (n:SceneNode {id: $id})
                    SET n.label = $label,
                        n.confidence = $confidence,
                        n.node_type = $node_type,
                        n.text_content = $text_content,
                        n.bbox_x = $x,
                        n.bbox_y = $y,
                        n.bbox_width = $width,
                        n.bbox_height = $height,
                        n.center_x = $cx,
                        n.center_y = $cy
                    WITH n
                    MATCH (g:SceneGraph {id: $graph_id})
                    MERGE (g)-[:HAS_NODE]->(n)
                    """,
                    id=node.id,
                    label=node.label,
                    confidence=node.confidence,
                    node_type=node.node_type,
                    text_content=node.text_content,
                    x=node.bbox.x,
                    y=node.bbox.y,
                    width=node.bbox.width,
                    height=node.bbox.height,
                    cx=node.bbox.center[0],
                    cy=node.bbox.center[1],
                    graph_id=graph.id,
                )
            
            # Create edges
            for edge in graph.edges:
                session.run(
                    f"""
                    MATCH (s:SceneNode {{id: $source_id}})
                    MATCH (t:SceneNode {{id: $target_id}})
                    MERGE (s)-[r:{edge.relation.value.upper()}]->(t)
                    SET r.confidence = $confidence,
                        r.distance = $distance
                    """,
                    source_id=edge.source_id,
                    target_id=edge.target_id,
                    confidence=edge.confidence,
                    distance=edge.distance,
                )
            
            logger.info(f"Saved scene graph {graph.id} with {len(graph.nodes)} nodes")
            return graph.id
    
    def get_by_id(self, graph_id: str) -> Optional[SceneGraph]:
        """Load a scene graph by ID."""
        with self.driver.session() as session:
            # Get graph node
            result = session.run(
                """
                MATCH (g:SceneGraph {id: $id})
                RETURN g
                """,
                id=graph_id,
            )
            graph_record = result.single()
            if not graph_record:
                return None
            
            graph_data = dict(graph_record["g"])
            
            # Get nodes
            nodes_result = session.run(
                """
                MATCH (g:SceneGraph {id: $id})-[:HAS_NODE]->(n:SceneNode)
                RETURN n
                """,
                id=graph_id,
            )
            
            nodes = []
            for record in nodes_result:
                n = dict(record["n"])
                nodes.append(SceneNode(
                    id=n["id"],
                    label=n["label"],
                    bbox=BoundingBox(
                        x=n["bbox_x"],
                        y=n["bbox_y"],
                        width=n["bbox_width"],
                        height=n["bbox_height"],
                    ),
                    confidence=n.get("confidence", 1.0),
                    text_content=n.get("text_content"),
                    node_type=n.get("node_type", "object"),
                ))
            
            # Get edges
            edges_result = session.run(
                """
                MATCH (g:SceneGraph {id: $id})-[:HAS_NODE]->(s:SceneNode)
                MATCH (s)-[r]->(t:SceneNode)
                WHERE type(r) <> 'HAS_NODE'
                RETURN s.id as source, t.id as target, type(r) as relation, 
                       r.confidence as confidence, r.distance as distance
                """,
                id=graph_id,
            )
            
            edges = []
            for record in edges_result:
                edges.append(SceneEdge(
                    source_id=record["source"],
                    target_id=record["target"],
                    relation=RelationType(record["relation"].lower()),
                    confidence=record.get("confidence", 1.0),
                    distance=record.get("distance"),
                ))
            
            return SceneGraph(
                id=graph_id,
                memory_id=graph_data.get("memory_id"),
                nodes=nodes,
                edges=edges,
                image_width=graph_data.get("image_width", 0),
                image_height=graph_data.get("image_height", 0),
            )
    
    def get_by_memory_id(self, memory_id: str) -> Optional[SceneGraph]:
        """Load scene graph by associated memory ID."""
        with self.driver.session() as session:
            result = session.run(
                """
                MATCH (g:SceneGraph {memory_id: $memory_id})
                RETURN g.id as id
                LIMIT 1
                """,
                memory_id=memory_id,
            )
            record = result.single()
            if record:
                return self.get_by_id(record["id"])
            return None
    
    def query_spatial(
        self,
        subject: str,
        relation: str,
        target: str,
        memory_id: Optional[str] = None,
    ) -> list[dict]:
        """
        Query for spatial relationships.
        
        Example:
            results = store.query_spatial("chart", "left_of", "table")
        
        Returns list of matching memory_ids with confidence scores.
        """
        with self.driver.session() as session:
            query = f"""
                MATCH (g:SceneGraph)-[:HAS_NODE]->(s:SceneNode)-[r:{relation.upper()}]->(t:SceneNode)
                WHERE toLower(s.label) CONTAINS toLower($subject)
                  AND toLower(t.label) CONTAINS toLower($target)
            """
            
            if memory_id:
                query += " AND g.memory_id = $memory_id"
            
            query += """
                RETURN g.memory_id as memory_id, g.id as graph_id,
                       s.label as subject_label, t.label as target_label,
                       r.confidence as confidence
                ORDER BY r.confidence DESC
                LIMIT 100
            """
            
            result = session.run(
                query,
                subject=subject,
                target=target,
                memory_id=memory_id,
            )
            
            return [dict(record) for record in result]
    
    def find_objects(
        self,
        label: str,
        memory_id: Optional[str] = None,
    ) -> list[dict]:
        """Find all objects matching a label."""
        with self.driver.session() as session:
            query = """
                MATCH (g:SceneGraph)-[:HAS_NODE]->(n:SceneNode)
                WHERE toLower(n.label) CONTAINS toLower($label)
            """
            
            if memory_id:
                query += " AND g.memory_id = $memory_id"
            
            query += """
                RETURN g.memory_id as memory_id, n.id as node_id,
                       n.label as label, n.confidence as confidence,
                       n.bbox_x as x, n.bbox_y as y,
                       n.bbox_width as width, n.bbox_height as height
                ORDER BY n.confidence DESC
                LIMIT 100
            """
            
            result = session.run(query, label=label, memory_id=memory_id)
            return [dict(record) for record in result]
    
    def find_path(
        self,
        source_label: str,
        target_label: str,
        memory_id: Optional[str] = None,
        max_hops: int = 3,
    ) -> list[dict]:
        """Find paths between objects."""
        with self.driver.session() as session:
            query = f"""
                MATCH (g:SceneGraph)-[:HAS_NODE]->(s:SceneNode)
                WHERE toLower(s.label) CONTAINS toLower($source)
                MATCH (g)-[:HAS_NODE]->(t:SceneNode)
                WHERE toLower(t.label) CONTAINS toLower($target) AND s <> t
                MATCH path = shortestPath((s)-[*1..{max_hops}]-(t))
            """
            
            if memory_id:
                query += " AND g.memory_id = $memory_id"
            
            query += """
                RETURN g.memory_id as memory_id,
                       [n in nodes(path) | n.label] as node_labels,
                       [r in relationships(path) | type(r)] as relations,
                       length(path) as hops
                LIMIT 50
            """
            
            result = session.run(
                query,
                source=source_label,
                target=target_label,
                memory_id=memory_id,
            )
            return [dict(record) for record in result]
    
    def delete_by_memory_id(self, memory_id: str) -> int:
        """Delete scene graph and all nodes for a memory."""
        with self.driver.session() as session:
            result = session.run(
                """
                MATCH (g:SceneGraph {memory_id: $memory_id})-[:HAS_NODE]->(n:SceneNode)
                DETACH DELETE n
                WITH g
                DETACH DELETE g
                RETURN count(*) as deleted
                """,
                memory_id=memory_id,
            )
            record = result.single()
            return record["deleted"] if record else 0
