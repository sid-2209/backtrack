# Backtrack Spatial Reasoning

Chain-of-Thought spatial reasoning for VLM memory queries.

## Features

- **Query Parser**: Parse natural language into structured spatial queries
- **Graph Traverser**: Generate Neo4j Cypher for scene graph traversal
- **CoT Reasoner**: Multi-step reasoning for complex spatial queries
- **Reranker**: Spatial constraint validation and reranking

## Usage

```python
from backtrack_spatial import SpatialCoTReasoner, QueryParser

parser = QueryParser()
query = parser.parse("Find charts left_of tables")
# → SpatialQuery(subject="chart", relation="left_of", object="table")

reasoner = SpatialCoTReasoner(neo4j_driver)
results = await reasoner.reason(query, user_id="user_123")
```
