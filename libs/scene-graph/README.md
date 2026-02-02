# Backtrack Scene Graph

Scene graph generation and storage for spatial reasoning.

## Features

- Object relationship detection
- Spatial reasoning (left_of, above, contains, etc.)
- Neo4j graph storage
- Path traversal queries

## Usage

```python
from backtrack_scene_graph import SceneGraphGenerator, Neo4jSceneGraphStore

generator = SceneGraphGenerator()
graph = generator.generate(image_bytes)

store = Neo4jSceneGraphStore(uri, user, password)
store.save(graph)
```
