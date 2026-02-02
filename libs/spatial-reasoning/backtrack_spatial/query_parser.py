"""
Spatial Query Parser

Parses natural language spatial queries into structured form.
"""

import re
from enum import Enum
from typing import Optional, List
from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger()


class SpatialRelation(str, Enum):
    """Supported spatial relationships."""
    LEFT_OF = "left_of"
    RIGHT_OF = "right_of"
    ABOVE = "above"
    BELOW = "below"
    CONTAINS = "contains"
    CONTAINED_BY = "contained_by"
    OVERLAPS = "overlaps"
    ADJACENT_TO = "adjacent_to"
    NEAR = "near"
    FAR_FROM = "far_from"
    
    # Functional relationships
    CONNECTED_TO = "connected_to"
    PART_OF = "part_of"
    USES = "uses"
    DISPLAYS = "displays"


# Aliases for natural language variations
RELATION_ALIASES = {
    # Left/Right
    "left of": SpatialRelation.LEFT_OF,
    "to the left of": SpatialRelation.LEFT_OF,
    "on the left of": SpatialRelation.LEFT_OF,
    "right of": SpatialRelation.RIGHT_OF,
    "to the right of": SpatialRelation.RIGHT_OF,
    "on the right of": SpatialRelation.RIGHT_OF,
    
    # Above/Below
    "above": SpatialRelation.ABOVE,
    "over": SpatialRelation.ABOVE,
    "on top of": SpatialRelation.ABOVE,
    "below": SpatialRelation.BELOW,
    "under": SpatialRelation.BELOW,
    "beneath": SpatialRelation.BELOW,
    
    # Containment
    "contains": SpatialRelation.CONTAINS,
    "has": SpatialRelation.CONTAINS,
    "includes": SpatialRelation.CONTAINS,
    "inside": SpatialRelation.CONTAINED_BY,
    "within": SpatialRelation.CONTAINED_BY,
    "in": SpatialRelation.CONTAINED_BY,
    "contained by": SpatialRelation.CONTAINED_BY,
    
    # Proximity
    "overlaps": SpatialRelation.OVERLAPS,
    "overlapping": SpatialRelation.OVERLAPS,
    "adjacent to": SpatialRelation.ADJACENT_TO,
    "next to": SpatialRelation.ADJACENT_TO,
    "beside": SpatialRelation.ADJACENT_TO,
    "near": SpatialRelation.NEAR,
    "close to": SpatialRelation.NEAR,
    "far from": SpatialRelation.FAR_FROM,
    
    # Functional
    "connected to": SpatialRelation.CONNECTED_TO,
    "linked to": SpatialRelation.CONNECTED_TO,
    "part of": SpatialRelation.PART_OF,
    "belongs to": SpatialRelation.PART_OF,
    "uses": SpatialRelation.USES,
    "using": SpatialRelation.USES,
    "displays": SpatialRelation.DISPLAYS,
    "showing": SpatialRelation.DISPLAYS,
}


@dataclass
class SpatialQuery:
    """Parsed spatial query structure."""
    
    subject: str  # What we're looking for (e.g., "chart")
    relation: Optional[SpatialRelation] = None  # Spatial relationship
    object: Optional[str] = None  # Reference object (e.g., "table")
    attributes: dict = field(default_factory=dict)  # Additional filters
    raw_query: str = ""  # Original query text
    confidence: float = 1.0  # Parsing confidence
    
    def has_spatial_constraint(self) -> bool:
        """Check if query has spatial constraints."""
        return self.relation is not None and self.object is not None
    
    def to_cypher_pattern(self) -> str:
        """Generate Cypher pattern for this query."""
        if not self.has_spatial_constraint():
            return f"(n:Object {{label: '{self.subject}'}})"
        
        rel_type = self.relation.value.upper()
        return (
            f"(s:Object {{label: '{self.subject}'}})"
            f"-[:{rel_type}]->"
            f"(o:Object {{label: '{self.object}'}})"
        )


class QueryParser:
    """
    Parse natural language spatial queries.
    
    Examples:
        - "Find charts left of tables" → SpatialQuery(subject="chart", relation=LEFT_OF, object="table")
        - "Show me bar charts" → SpatialQuery(subject="bar chart")
        - "Images with declining trends" → SpatialQuery(subject="image", attributes={"trend": "declining"})
    """
    
    # Common object types in visual memories
    OBJECT_TYPES = [
        "chart", "bar chart", "line chart", "pie chart", "scatter plot",
        "table", "data table", "spreadsheet",
        "dashboard", "report", "document",
        "button", "icon", "menu", "dropdown",
        "image", "photo", "screenshot",
        "text", "label", "title", "heading",
        "form", "input", "field",
        "graph", "diagram", "flowchart",
        "map", "legend", "axis",
    ]
    
    # Attribute patterns
    ATTRIBUTE_PATTERNS = {
        "trend": r"(declining|increasing|rising|falling|growing|shrinking)",
        "color": r"(red|blue|green|yellow|orange|purple|black|white|gray|grey)",
        "size": r"(large|small|big|tiny|medium)",
        "position": r"(top|bottom|left|right|center|corner)",
    }
    
    def __init__(self):
        self._build_patterns()
    
    def _build_patterns(self):
        """Build regex patterns for parsing."""
        # Build object pattern
        escaped_objects = [re.escape(obj) for obj in sorted(self.OBJECT_TYPES, key=len, reverse=True)]
        self._object_pattern = re.compile(
            r"\b(" + "|".join(escaped_objects) + r")s?\b",
            re.IGNORECASE
        )
        
        # Build relation pattern
        escaped_relations = [re.escape(rel) for rel in sorted(RELATION_ALIASES.keys(), key=len, reverse=True)]
        self._relation_pattern = re.compile(
            r"\b(" + "|".join(escaped_relations) + r")\b",
            re.IGNORECASE
        )
    
    def parse(self, query: str) -> SpatialQuery:
        """
        Parse a natural language query into structured form.
        
        Args:
            query: Natural language query string
            
        Returns:
            SpatialQuery with extracted components
        """
        query = query.strip()
        logger.debug("Parsing spatial query", query=query)
        
        # Extract objects
        objects = self._extract_objects(query)
        
        # Extract relation
        relation = self._extract_relation(query)
        
        # Extract attributes
        attributes = self._extract_attributes(query)
        
        # Build query structure
        if len(objects) >= 2 and relation:
            # Full spatial query: "charts left_of tables"
            spatial_query = SpatialQuery(
                subject=objects[0],
                relation=relation,
                object=objects[1],
                attributes=attributes,
                raw_query=query,
                confidence=0.9,
            )
        elif len(objects) >= 1:
            # Simple object query: "find charts"
            spatial_query = SpatialQuery(
                subject=objects[0],
                relation=relation if len(objects) > 1 else None,
                object=objects[1] if len(objects) > 1 else None,
                attributes=attributes,
                raw_query=query,
                confidence=0.8 if relation else 0.95,
            )
        else:
            # Fallback: treat as general text search
            spatial_query = SpatialQuery(
                subject=query,
                attributes=attributes,
                raw_query=query,
                confidence=0.5,
            )
        
        logger.debug(
            "Parsed spatial query",
            subject=spatial_query.subject,
            relation=spatial_query.relation,
            object=spatial_query.object,
            attributes=spatial_query.attributes,
        )
        
        return spatial_query
    
    def _extract_objects(self, query: str) -> List[str]:
        """Extract object references from query."""
        matches = self._object_pattern.findall(query)
        # Normalize to singular form
        return [m.rstrip("s").lower() for m in matches]
    
    def _extract_relation(self, query: str) -> Optional[SpatialRelation]:
        """Extract spatial relation from query."""
        match = self._relation_pattern.search(query)
        if match:
            relation_text = match.group(1).lower()
            return RELATION_ALIASES.get(relation_text)
        return None
    
    def _extract_attributes(self, query: str) -> dict:
        """Extract attribute filters from query."""
        attributes = {}
        for attr_name, pattern in self.ATTRIBUTE_PATTERNS.items():
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                attributes[attr_name] = match.group(1).lower()
        return attributes
    
    def parse_batch(self, queries: List[str]) -> List[SpatialQuery]:
        """Parse multiple queries."""
        return [self.parse(q) for q in queries]
