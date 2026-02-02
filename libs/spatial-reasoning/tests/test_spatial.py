"""
Tests for Spatial Reasoning Library
"""

import pytest
from backtrack_spatial.query_parser import (
    QueryParser,
    SpatialQuery,
    SpatialRelation,
)
from backtrack_spatial.reranker import SpatialReranker, RankedResult
from backtrack_spatial.graph_traverser import TraversalResult


class TestQueryParser:
    """Tests for QueryParser."""
    
    @pytest.fixture
    def parser(self):
        return QueryParser()
    
    def test_parse_simple_object_query(self, parser):
        """Test parsing simple object query."""
        result = parser.parse("Find charts")
        
        assert result.subject == "chart"
        assert result.relation is None
        assert result.object is None
        assert result.confidence >= 0.8
    
    def test_parse_spatial_query_left_of(self, parser):
        """Test parsing 'left of' spatial query."""
        result = parser.parse("Find charts left of tables")
        
        assert result.subject == "chart"
        assert result.relation == SpatialRelation.LEFT_OF
        assert result.object == "table"
        assert result.has_spatial_constraint()
    
    def test_parse_spatial_query_above(self, parser):
        """Test parsing 'above' spatial query."""
        result = parser.parse("Show me buttons above forms")
        
        assert result.subject == "button"
        assert result.relation == SpatialRelation.ABOVE
        assert result.object == "form"
    
    def test_parse_containment_query(self, parser):
        """Test parsing containment query."""
        result = parser.parse("Find pie charts inside dashboards")
        
        assert result.subject == "pie chart"
        assert result.relation == SpatialRelation.CONTAINED_BY
        assert result.object == "dashboard"
    
    def test_parse_with_attributes(self, parser):
        """Test parsing query with attributes."""
        result = parser.parse("Find declining bar charts")
        
        assert result.subject == "bar chart"
        assert "trend" in result.attributes
        assert result.attributes["trend"] == "declining"
    
    def test_parse_alias_relations(self, parser):
        """Test parsing relation aliases."""
        # "next to" should map to ADJACENT_TO
        result = parser.parse("Find buttons next to icons")
        
        assert result.relation == SpatialRelation.ADJACENT_TO
    
    def test_parse_fallback_query(self, parser):
        """Test fallback for unstructured query."""
        result = parser.parse("something random without objects")
        
        assert result.subject == "something random without objects"
        assert result.confidence < 0.6
    
    def test_cypher_pattern_generation(self, parser):
        """Test Cypher pattern generation."""
        query = parser.parse("charts left of tables")
        pattern = query.to_cypher_pattern()
        
        assert "chart" in pattern
        assert "LEFT_OF" in pattern
        assert "table" in pattern


class TestSpatialReranker:
    """Tests for SpatialReranker."""
    
    @pytest.fixture
    def reranker(self):
        return SpatialReranker()
    
    @pytest.fixture
    def sample_results(self):
        return [
            TraversalResult(
                memory_id="mem1",
                subject_node={"label": "bar chart", "confidence": 0.9},
                object_node={"label": "data table", "confidence": 0.85},
                relationship={"type": "LEFT_OF", "distance": 50},
            ),
            TraversalResult(
                memory_id="mem2",
                subject_node={"label": "pie chart", "confidence": 0.7},
                object_node={"label": "table", "confidence": 0.6},
                relationship={"type": "ABOVE"},
            ),
            TraversalResult(
                memory_id="mem3",
                subject_node={"label": "chart", "confidence": 0.95},
                object_node=None,
                relationship=None,
            ),
        ]
    
    def test_rerank_with_spatial_constraint(self, reranker, sample_results):
        """Test reranking with spatial constraint."""
        query = SpatialQuery(
            subject="chart",
            relation=SpatialRelation.LEFT_OF,
            object="table",
        )
        
        ranked = reranker.rerank(sample_results, query, top_k=3)
        
        assert len(ranked) == 3
        # First result should have highest score (matches LEFT_OF)
        assert ranked[0].memory_id == "mem1"
        assert ranked[0].spatial_score > ranked[1].spatial_score
    
    def test_rerank_without_constraint(self, reranker, sample_results):
        """Test reranking without spatial constraint."""
        query = SpatialQuery(subject="chart")
        
        ranked = reranker.rerank(sample_results, query, top_k=3)
        
        assert len(ranked) == 3
        # All should have neutral spatial scores
        for r in ranked:
            assert r.spatial_score == 0.5
    
    def test_explanation_generated(self, reranker, sample_results):
        """Test that explanations are generated."""
        query = SpatialQuery(
            subject="chart",
            relation=SpatialRelation.LEFT_OF,
            object="table",
        )
        
        ranked = reranker.rerank(sample_results, query, top_k=1)
        
        assert ranked[0].explanation
        assert "bar chart" in ranked[0].explanation
    
    def test_empty_results(self, reranker):
        """Test handling empty results."""
        query = SpatialQuery(subject="chart")
        ranked = reranker.rerank([], query, top_k=10)
        
        assert ranked == []


class TestSpatialQuery:
    """Tests for SpatialQuery dataclass."""
    
    def test_has_spatial_constraint_true(self):
        """Test has_spatial_constraint returns True."""
        query = SpatialQuery(
            subject="chart",
            relation=SpatialRelation.LEFT_OF,
            object="table",
        )
        assert query.has_spatial_constraint() is True
    
    def test_has_spatial_constraint_false_no_relation(self):
        """Test has_spatial_constraint returns False without relation."""
        query = SpatialQuery(subject="chart")
        assert query.has_spatial_constraint() is False
    
    def test_has_spatial_constraint_false_no_object(self):
        """Test has_spatial_constraint returns False without object."""
        query = SpatialQuery(
            subject="chart",
            relation=SpatialRelation.LEFT_OF,
        )
        assert query.has_spatial_constraint() is False


class TestSpatialRelation:
    """Tests for SpatialRelation enum."""
    
    def test_all_relations_exist(self):
        """Test all expected relations exist."""
        expected = [
            "LEFT_OF", "RIGHT_OF", "ABOVE", "BELOW",
            "CONTAINS", "CONTAINED_BY", "OVERLAPS",
            "ADJACENT_TO", "NEAR", "FAR_FROM",
            "CONNECTED_TO", "PART_OF", "USES", "DISPLAYS",
        ]
        
        for rel in expected:
            assert hasattr(SpatialRelation, rel)
    
    def test_relation_values(self):
        """Test relation string values."""
        assert SpatialRelation.LEFT_OF.value == "left_of"
        assert SpatialRelation.ABOVE.value == "above"
        assert SpatialRelation.CONTAINS.value == "contains"
