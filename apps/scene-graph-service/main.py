"""
Backtrack Scene Graph Service

Scene graph generation and spatial query service.
"""

import asyncio
import time
import base64
from contextlib import asynccontextmanager
from typing import Optional
from io import BytesIO

import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from PIL import Image

logger = structlog.get_logger()


# Metrics
GRAPHS_GENERATED = Counter(
    "scene_graphs_generated_total",
    "Total scene graphs generated",
    ["status"]
)
GENERATION_LATENCY = Histogram(
    "scene_graph_generation_seconds",
    "Scene graph generation latency",
    buckets=[0.5, 1.0, 2.5, 5.0, 10.0, 30.0]
)
SPATIAL_QUERIES = Counter(
    "spatial_queries_total",
    "Total spatial queries executed",
)


class Settings(BaseSettings):
    """Scene graph service settings."""
    
    # Neo4j
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "backtrack_dev"
    
    # Object detection
    yolo_model: str = "yolov8x-worldv2.pt"
    min_confidence: float = 0.3
    extract_text: bool = True
    
    # Performance
    use_gpu: bool = True
    
    class Config:
        env_prefix = "SCENE_GRAPH_"


settings = Settings()


# Request/Response models
class GenerateRequest(BaseModel):
    """Request to generate scene graph."""
    image_base64: str
    memory_id: Optional[str] = None
    include_text: bool = True
    store_in_neo4j: bool = True


class NodeResponse(BaseModel):
    """Scene node response."""
    id: str
    label: str
    bbox: dict
    confidence: float
    node_type: str
    text_content: Optional[str] = None


class EdgeResponse(BaseModel):
    """Scene edge response."""
    source_id: str
    target_id: str
    relation: str
    confidence: float


class SceneGraphResponse(BaseModel):
    """Scene graph response."""
    id: str
    memory_id: Optional[str] = None
    nodes: list[NodeResponse]
    edges: list[EdgeResponse]
    image_width: int
    image_height: int
    processing_time_ms: int


class SpatialQueryRequest(BaseModel):
    """Spatial query request."""
    subject: str
    relation: str
    target: str
    memory_id: Optional[str] = None


class SpatialQueryResult(BaseModel):
    """Single spatial query result."""
    memory_id: str
    graph_id: str
    subject_label: str
    target_label: str
    confidence: float


# Global instances
_generator = None
_store = None


def get_generator():
    """Get or initialize the scene graph generator."""
    global _generator
    if _generator is None:
        from backtrack_scene_graph import SceneGraphGenerator
        
        device = "cuda" if settings.use_gpu else "cpu"
        _generator = SceneGraphGenerator(
            object_detector_model=settings.yolo_model,
            min_confidence=settings.min_confidence,
            extract_text=settings.extract_text,
            device=device,
        )
        logger.info("Initialized SceneGraphGenerator", device=device)
    return _generator


def get_store():
    """Get or initialize the Neo4j store."""
    global _store
    if _store is None:
        from backtrack_scene_graph.neo4j_store import Neo4jSceneGraphStore
        
        _store = Neo4jSceneGraphStore(
            uri=settings.neo4j_uri,
            username=settings.neo4j_user,
            password=settings.neo4j_password,
        )
        logger.info("Connected to Neo4j", uri=settings.neo4j_uri)
    return _store


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan."""
    logger.info("Starting Scene Graph Service", version="0.1.0")
    yield
    
    # Cleanup
    global _store
    if _store is not None:
        _store.close()
    logger.info("Shutting down Scene Graph Service")


app = FastAPI(
    title="Backtrack Scene Graph Service",
    description="Scene graph generation with ISGR pipeline and spatial queries",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy", "service": "scene-graph-service"}


@app.get("/readiness")
async def readiness():
    """Readiness check."""
    try:
        get_generator()
        get_store()
        return {"status": "ready"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/metrics")
async def metrics():
    """Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/generate", response_model=SceneGraphResponse)
async def generate_scene_graph(request: GenerateRequest):
    """
    Generate a scene graph from an image.
    
    Uses the ISGR (Interaction-augmented Scene Graph Reasoning) pipeline:
    1. Object detection (YOLO-World)
    2. Text region extraction (EasyOCR)
    3. Spatial relationship extraction
    4. Interaction/functional relationship inference
    
    Optionally stores the result in Neo4j for querying.
    """
    start_time = time.time()
    
    try:
        # Decode image
        image_bytes = base64.b64decode(request.image_base64)
        image = Image.open(BytesIO(image_bytes))
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        generator = get_generator()
        
        # Generate scene graph
        graph = await asyncio.to_thread(
            generator.generate,
            image,
            memory_id=request.memory_id,
            include_text=request.include_text,
        )
        
        # Store in Neo4j if requested
        if request.store_in_neo4j:
            store = get_store()
            await asyncio.to_thread(store.save, graph)
        
        processing_time = int((time.time() - start_time) * 1000)
        GENERATION_LATENCY.observe(time.time() - start_time)
        GRAPHS_GENERATED.labels(status="success").inc()
        
        return SceneGraphResponse(
            id=graph.id,
            memory_id=graph.memory_id,
            nodes=[
                NodeResponse(
                    id=n.id,
                    label=n.label,
                    bbox=n.bbox.to_dict(),
                    confidence=n.confidence,
                    node_type=n.node_type,
                    text_content=n.text_content,
                )
                for n in graph.nodes
            ],
            edges=[
                EdgeResponse(
                    source_id=e.source_id,
                    target_id=e.target_id,
                    relation=e.relation.value,
                    confidence=e.confidence,
                )
                for e in graph.edges
            ],
            image_width=graph.image_width,
            image_height=graph.image_height,
            processing_time_ms=processing_time,
        )
    
    except Exception as e:
        GRAPHS_GENERATED.labels(status="error").inc()
        logger.error("Scene graph generation failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate/file")
async def generate_from_file(
    file: UploadFile = File(...),
    memory_id: Optional[str] = Form(None),
    include_text: bool = Form(True),
    store_in_neo4j: bool = Form(True),
):
    """Generate scene graph from uploaded file."""
    contents = await file.read()
    
    request = GenerateRequest(
        image_base64=base64.b64encode(contents).decode(),
        memory_id=memory_id,
        include_text=include_text,
        store_in_neo4j=store_in_neo4j,
    )
    
    return await generate_scene_graph(request)


@app.post("/query/spatial", response_model=list[SpatialQueryResult])
async def query_spatial(request: SpatialQueryRequest):
    """
    Query scene graphs using spatial relationships.
    
    Example: Find all images where a "chart" is "left_of" a "table"
    
    Returns list of matching memories with confidence scores.
    """
    SPATIAL_QUERIES.inc()
    
    try:
        store = get_store()
        results = await asyncio.to_thread(
            store.query_spatial,
            subject=request.subject,
            relation=request.relation,
            target=request.target,
            memory_id=request.memory_id,
        )
        
        return [
            SpatialQueryResult(
                memory_id=r["memory_id"],
                graph_id=r["graph_id"],
                subject_label=r["subject_label"],
                target_label=r["target_label"],
                confidence=r.get("confidence", 1.0),
            )
            for r in results
        ]
    
    except Exception as e:
        logger.error("Spatial query failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/query/objects")
async def find_objects(
    label: str,
    memory_id: Optional[str] = None,
):
    """Find all objects matching a label."""
    try:
        store = get_store()
        results = await asyncio.to_thread(
            store.find_objects,
            label=label,
            memory_id=memory_id,
        )
        return {"results": results, "count": len(results)}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/query/path")
async def find_path(
    source: str,
    target: str,
    memory_id: Optional[str] = None,
    max_hops: int = 3,
):
    """Find paths between objects in scene graphs."""
    try:
        store = get_store()
        results = await asyncio.to_thread(
            store.find_path,
            source_label=source,
            target_label=target,
            memory_id=memory_id,
            max_hops=max_hops,
        )
        return {"paths": results, "count": len(results)}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/graph/{graph_id}")
async def get_graph(graph_id: str):
    """Get a stored scene graph by ID."""
    try:
        store = get_store()
        graph = await asyncio.to_thread(store.get_by_id, graph_id)
        
        if graph is None:
            raise HTTPException(status_code=404, detail="Graph not found")
        
        return graph.to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/graph/memory/{memory_id}")
async def get_graph_by_memory(memory_id: str):
    """Get scene graph by associated memory ID."""
    try:
        store = get_store()
        graph = await asyncio.to_thread(store.get_by_memory_id, memory_id)
        
        if graph is None:
            raise HTTPException(status_code=404, detail="Graph not found for memory")
        
        return graph.to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/graph/memory/{memory_id}")
async def delete_graph_by_memory(memory_id: str):
    """Delete scene graph by memory ID."""
    try:
        store = get_store()
        deleted = await asyncio.to_thread(store.delete_by_memory_id, memory_id)
        return {"deleted": deleted}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
