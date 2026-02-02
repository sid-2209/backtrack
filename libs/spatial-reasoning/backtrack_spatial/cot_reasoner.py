"""
Spatial Chain-of-Thought Reasoner

Multi-step reasoning for complex spatial queries.
"""

from typing import Optional, List
from dataclasses import dataclass, field
from enum import Enum
from neo4j import AsyncDriver

import structlog

from backtrack_spatial.query_parser import QueryParser, SpatialQuery
from backtrack_spatial.graph_traverser import GraphTraverser, TraversalResult
from backtrack_spatial.reranker import SpatialReranker, RankedResult

logger = structlog.get_logger()


class ReasoningStepType(str, Enum):
    """Types of reasoning steps."""
    PARSE = "parse"
    DECOMPOSE = "decompose"
    TRAVERSE = "traverse"
    FILTER = "filter"
    RERANK = "rerank"
    AGGREGATE = "aggregate"


@dataclass
class ReasoningStep:
    """A single step in the reasoning chain."""
    
    step_type: ReasoningStepType
    description: str
    input_data: dict = field(default_factory=dict)
    output_data: dict = field(default_factory=dict)
    duration_ms: int = 0
    success: bool = True
    error: Optional[str] = None


@dataclass
class ReasoningResult:
    """Complete reasoning result with chain-of-thought."""
    
    query: SpatialQuery
    results: List[RankedResult]
    steps: List[ReasoningStep] = field(default_factory=list)
    total_duration_ms: int = 0
    success: bool = True
    error: Optional[str] = None
    
    def get_trace(self) -> str:
        """Get human-readable reasoning trace."""
        lines = ["Reasoning Trace:"]
        for i, step in enumerate(self.steps, 1):
            status = "✓" if step.success else "✗"
            lines.append(f"  {i}. [{status}] {step.step_type.value}: {step.description}")
            if step.error:
                lines.append(f"      Error: {step.error}")
        lines.append(f"  Total: {self.total_duration_ms}ms, {len(self.results)} results")
        return "\n".join(lines)


class SpatialCoTReasoner:
    """
    Chain-of-Thought reasoning for spatial queries.
    
    Implements multi-step reasoning:
    1. Parse query into structured form
    2. Decompose complex queries into sub-queries
    3. Traverse scene graph for each sub-query
    4. Filter results by attribute constraints
    5. Rerank by spatial accuracy and relevance
    6. Aggregate and deduplicate results
    """
    
    def __init__(
        self,
        driver: AsyncDriver,
        parser: Optional[QueryParser] = None,
        traverser: Optional[GraphTraverser] = None,
        reranker: Optional[SpatialReranker] = None,
    ):
        self.driver = driver
        self.parser = parser or QueryParser()
        self.traverser = traverser or GraphTraverser(driver)
        self.reranker = reranker or SpatialReranker()
    
    async def reason(
        self,
        query: str,
        user_id: Optional[str] = None,
        top_k: int = 20,
        include_trace: bool = True,
    ) -> ReasoningResult:
        """
        Execute chain-of-thought reasoning on a spatial query.
        
        Args:
            query: Natural language query
            user_id: Optional user filter
            top_k: Number of results to return
            include_trace: Whether to include reasoning steps
            
        Returns:
            ReasoningResult with ranked results and reasoning trace
        """
        import time
        start_time = time.time()
        steps = []
        
        try:
            # Step 1: Parse query
            step_start = time.time()
            parsed_query = self.parser.parse(query)
            steps.append(ReasoningStep(
                step_type=ReasoningStepType.PARSE,
                description=f"Parsed '{query}' into structured query",
                input_data={"query": query},
                output_data={
                    "subject": parsed_query.subject,
                    "relation": parsed_query.relation.value if parsed_query.relation else None,
                    "object": parsed_query.object,
                    "attributes": parsed_query.attributes,
                    "confidence": parsed_query.confidence,
                },
                duration_ms=int((time.time() - step_start) * 1000),
            ))
            
            # Step 2: Check if decomposition needed
            step_start = time.time()
            sub_queries = self._decompose_query(parsed_query)
            steps.append(ReasoningStep(
                step_type=ReasoningStepType.DECOMPOSE,
                description=f"Decomposed into {len(sub_queries)} sub-queries",
                input_data={"parsed_query": str(parsed_query)},
                output_data={"sub_query_count": len(sub_queries)},
                duration_ms=int((time.time() - step_start) * 1000),
            ))
            
            # Step 3: Traverse graph for each sub-query
            step_start = time.time()
            all_traversal_results = []
            for sq in sub_queries:
                results = await self.traverser.traverse(sq, user_id, limit=top_k * 2)
                all_traversal_results.extend(results)
            
            steps.append(ReasoningStep(
                step_type=ReasoningStepType.TRAVERSE,
                description=f"Found {len(all_traversal_results)} candidates from graph",
                input_data={"sub_queries": len(sub_queries)},
                output_data={"candidate_count": len(all_traversal_results)},
                duration_ms=int((time.time() - step_start) * 1000),
            ))
            
            # Step 4: Filter by attributes
            step_start = time.time()
            filtered = self._filter_by_attributes(all_traversal_results, parsed_query)
            steps.append(ReasoningStep(
                step_type=ReasoningStepType.FILTER,
                description=f"Filtered to {len(filtered)} results by attributes",
                input_data={"candidate_count": len(all_traversal_results)},
                output_data={"filtered_count": len(filtered)},
                duration_ms=int((time.time() - step_start) * 1000),
            ))
            
            # Step 5: Rerank by spatial accuracy
            step_start = time.time()
            ranked = self.reranker.rerank(
                filtered,
                parsed_query,
                top_k=top_k,
            )
            steps.append(ReasoningStep(
                step_type=ReasoningStepType.RERANK,
                description=f"Reranked to top {len(ranked)} results",
                input_data={"filtered_count": len(filtered)},
                output_data={"ranked_count": len(ranked)},
                duration_ms=int((time.time() - step_start) * 1000),
            ))
            
            # Step 6: Aggregate
            step_start = time.time()
            final_results = self._aggregate_results(ranked)
            steps.append(ReasoningStep(
                step_type=ReasoningStepType.AGGREGATE,
                description=f"Aggregated to {len(final_results)} unique memories",
                input_data={"ranked_count": len(ranked)},
                output_data={"final_count": len(final_results)},
                duration_ms=int((time.time() - step_start) * 1000),
            ))
            
            total_duration_ms = int((time.time() - start_time) * 1000)
            
            logger.info(
                "Spatial reasoning complete",
                query=query,
                result_count=len(final_results),
                duration_ms=total_duration_ms,
            )
            
            return ReasoningResult(
                query=parsed_query,
                results=final_results,
                steps=steps if include_trace else [],
                total_duration_ms=total_duration_ms,
                success=True,
            )
            
        except Exception as e:
            logger.error("Spatial reasoning failed", error=str(e))
            return ReasoningResult(
                query=parsed_query if 'parsed_query' in locals() else SpatialQuery(subject=query, raw_query=query),
                results=[],
                steps=steps,
                total_duration_ms=int((time.time() - start_time) * 1000),
                success=False,
                error=str(e),
            )
    
    def _decompose_query(self, query: SpatialQuery) -> List[SpatialQuery]:
        """
        Decompose complex query into simpler sub-queries.
        
        For now, returns query as-is. Future: handle conjunctions,
        multiple objects, etc.
        """
        # TODO: Handle complex queries like "charts left of tables or above headers"
        return [query]
    
    def _filter_by_attributes(
        self,
        results: List[TraversalResult],
        query: SpatialQuery,
    ) -> List[TraversalResult]:
        """Filter results by attribute constraints."""
        if not query.attributes:
            return results
        
        filtered = []
        for result in results:
            node = result.subject_node
            matches = True
            for attr, value in query.attributes.items():
                node_value = node.get(attr, "").lower() if isinstance(node.get(attr), str) else node.get(attr)
                if node_value != value.lower():
                    matches = False
                    break
            if matches:
                filtered.append(result)
        
        return filtered
    
    def _aggregate_results(self, ranked: List[RankedResult]) -> List[RankedResult]:
        """Aggregate and deduplicate results by memory_id."""
        seen = set()
        unique = []
        for result in ranked:
            if result.memory_id not in seen:
                seen.add(result.memory_id)
                unique.append(result)
        return unique
