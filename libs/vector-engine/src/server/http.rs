//! HTTP/REST server for the vector engine.

use crate::engine::VectorEngine;
use crate::types::SearchFilter;
use axum::{
    extract::{Path, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{delete, get, post},
    Json, Router,
};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::Arc;
use tower_http::cors::CorsLayer;
use tower_http::trace::TraceLayer;
use uuid::Uuid;

/// HTTP server for vector engine
pub struct HttpServer {
    engine: Arc<VectorEngine>,
    port: u16,
}

impl HttpServer {
    pub fn new(engine: Arc<VectorEngine>, port: u16) -> Self {
        Self { engine, port }
    }

    /// Create the router
    pub fn router(&self) -> Router {
        let engine = self.engine.clone();

        Router::new()
            // Health
            .route("/health", get(health))
            .route("/ready", get(ready))
            // Collections
            .route("/collections", get(list_collections))
            .route("/collections", post(create_collection))
            .route("/collections/:name", get(get_collection))
            .route("/collections/:name", delete(delete_collection))
            // Vectors
            .route("/collections/:name/vectors", post(insert_vectors))
            .route("/collections/:name/vectors/:id", get(get_vector))
            .route("/collections/:name/vectors/:id", delete(delete_vector))
            // Search
            .route("/collections/:name/search", post(search))
            .route("/collections/:name/search/batch", post(search_batch))
            // Middleware
            .layer(CorsLayer::permissive())
            .layer(TraceLayer::new_for_http())
            .with_state(engine)
    }

    /// Start the server
    pub async fn serve(self) -> anyhow::Result<()> {
        let addr = format!("0.0.0.0:{}", self.port);
        let listener = tokio::net::TcpListener::bind(&addr).await?;
        tracing::info!("HTTP server listening on {}", addr);
        axum::serve(listener, self.router()).await?;
        Ok(())
    }
}

// Health endpoints
async fn health() -> impl IntoResponse {
    Json(serde_json::json!({ "status": "healthy" }))
}

async fn ready(State(engine): State<Arc<VectorEngine>>) -> impl IntoResponse {
    // Check if engine is ready
    let collections = engine.list_collections().await;
    Json(serde_json::json!({
        "status": "ready",
        "collections": collections.len()
    }))
}

// Collection endpoints

#[derive(Serialize)]
struct CollectionsResponse {
    collections: Vec<CollectionInfo>,
}

#[derive(Serialize)]
struct CollectionInfo {
    name: String,
    dimension: usize,
    count: u64,
    index_type: String,
}

async fn list_collections(
    State(engine): State<Arc<VectorEngine>>,
) -> impl IntoResponse {
    let collections = engine.list_collections().await;
    let response = CollectionsResponse {
        collections: collections
            .into_iter()
            .map(|c| CollectionInfo {
                name: c.name,
                dimension: c.dimension,
                count: c.count,
                index_type: c.index_type,
            })
            .collect(),
    };
    Json(response)
}

#[derive(Deserialize)]
struct CreateCollectionRequest {
    name: String,
    dimension: usize,
}

async fn create_collection(
    State(engine): State<Arc<VectorEngine>>,
    Json(req): Json<CreateCollectionRequest>,
) -> impl IntoResponse {
    match engine.create_collection(&req.name, req.dimension).await {
        Ok(()) => (
            StatusCode::CREATED,
            Json(serde_json::json!({ "created": true })),
        ),
        Err(e) => (
            StatusCode::BAD_REQUEST,
            Json(serde_json::json!({ "error": e.to_string() })),
        ),
    }
}

async fn get_collection(
    State(engine): State<Arc<VectorEngine>>,
    Path(name): Path<String>,
) -> impl IntoResponse {
    match engine.get_collection_stats(&name).await {
        Ok(stats) => (
            StatusCode::OK,
            Json(serde_json::json!({
                "name": stats.name,
                "dimension": stats.dimension,
                "count": stats.count,
                "index_type": stats.index_type
            })),
        ),
        Err(e) => (
            StatusCode::NOT_FOUND,
            Json(serde_json::json!({ "error": e.to_string() })),
        ),
    }
}

async fn delete_collection(
    State(engine): State<Arc<VectorEngine>>,
    Path(name): Path<String>,
) -> impl IntoResponse {
    match engine.delete_collection(&name).await {
        Ok(()) => (
            StatusCode::OK,
            Json(serde_json::json!({ "deleted": true })),
        ),
        Err(e) => (
            StatusCode::NOT_FOUND,
            Json(serde_json::json!({ "error": e.to_string() })),
        ),
    }
}

// Vector endpoints

#[derive(Deserialize)]
struct InsertVectorsRequest {
    vectors: Vec<Vec<f32>>,
    metadata: Option<Vec<HashMap<String, serde_json::Value>>>,
}

#[derive(Serialize)]
struct InsertVectorsResponse {
    ids: Vec<String>,
    count: usize,
    duration_ms: u64,
}

async fn insert_vectors(
    State(engine): State<Arc<VectorEngine>>,
    Path(collection): Path<String>,
    Json(req): Json<InsertVectorsRequest>,
) -> impl IntoResponse {
    match engine.insert(&collection, &req.vectors, req.metadata).await {
        Ok(result) => (
            StatusCode::CREATED,
            Json(InsertVectorsResponse {
                ids: result.ids.iter().map(|id| id.to_string()).collect(),
                count: result.count,
                duration_ms: result.duration_ms,
            }),
        ),
        Err(_e) => (
            StatusCode::BAD_REQUEST,
            Json(InsertVectorsResponse {
                ids: vec![],
                count: 0,
                duration_ms: 0,
            }),
        ),
    }
}

async fn get_vector(
    State(engine): State<Arc<VectorEngine>>,
    Path((collection, id)): Path<(String, String)>,
) -> impl IntoResponse {
    let uuid = match Uuid::parse_str(&id) {
        Ok(u) => u,
        Err(_) => {
            return (
                StatusCode::BAD_REQUEST,
                Json(serde_json::json!({ "error": "Invalid UUID" })),
            )
        }
    };

    match engine.get(&collection, uuid).await {
        Ok(result) => (
            StatusCode::OK,
            Json(serde_json::json!({
                "id": result.id.to_string(),
                "vector": result.vector,
                "metadata": result.metadata
            })),
        ),
        Err(e) => (
            StatusCode::NOT_FOUND,
            Json(serde_json::json!({ "error": e.to_string() })),
        ),
    }
}

async fn delete_vector(
    State(engine): State<Arc<VectorEngine>>,
    Path((collection, id)): Path<(String, String)>,
) -> impl IntoResponse {
    let uuid = match Uuid::parse_str(&id) {
        Ok(u) => u,
        Err(_) => {
            return (
                StatusCode::BAD_REQUEST,
                Json(serde_json::json!({ "error": "Invalid UUID" })),
            )
        }
    };

    match engine.delete(&collection, &[uuid]).await {
        Ok(result) => (
            StatusCode::OK,
            Json(serde_json::json!({ "deleted": result.count })),
        ),
        Err(e) => (
            StatusCode::NOT_FOUND,
            Json(serde_json::json!({ "error": e.to_string() })),
        ),
    }
}

// Search endpoints

#[derive(Deserialize)]
struct SearchRequest {
    vector: Vec<f32>,
    k: Option<usize>,
    filter: Option<SearchFilterRequest>,
    include_vectors: Option<bool>,
    include_metadata: Option<bool>,
}

#[derive(Deserialize)]
struct SearchFilterRequest {
    metadata: Option<HashMap<String, serde_json::Value>>,
    exclude_ids: Option<Vec<String>>,
    min_score: Option<f32>,
}

#[derive(Serialize)]
struct SearchResponse {
    results: Vec<SearchResultItem>,
    duration_ms: u64,
}

#[derive(Serialize)]
struct SearchResultItem {
    id: String,
    score: f32,
    #[serde(skip_serializing_if = "Option::is_none")]
    vector: Option<Vec<f32>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    metadata: Option<HashMap<String, serde_json::Value>>,
}

async fn search(
    State(engine): State<Arc<VectorEngine>>,
    Path(collection): Path<String>,
    Json(req): Json<SearchRequest>,
) -> impl IntoResponse {
    let start = std::time::Instant::now();
    let k = req.k.unwrap_or(10);

    let filter = req.filter.map(|f| {
        let mut filter = SearchFilter::new();
        if let Some(meta) = f.metadata {
            filter.metadata = meta;
        }
        if let Some(exclude) = f.exclude_ids {
            filter.exclude_ids = exclude
                .iter()
                .filter_map(|s| Uuid::parse_str(s).ok())
                .collect();
        }
        filter.min_score = f.min_score;
        filter
    });

    match engine.search(&collection, &req.vector, k, filter).await {
        Ok(results) => {
            let response = SearchResponse {
                results: results
                    .into_iter()
                    .map(|r| SearchResultItem {
                        id: r.id.to_string(),
                        score: r.score,
                        vector: if req.include_vectors.unwrap_or(false) {
                            r.vector
                        } else {
                            None
                        },
                        metadata: if req.include_metadata.unwrap_or(true) {
                            r.metadata
                        } else {
                            None
                        },
                    })
                    .collect(),
                duration_ms: start.elapsed().as_millis() as u64,
            };
            (StatusCode::OK, Json(response))
        }
        Err(_e) => (
            StatusCode::BAD_REQUEST,
            Json(SearchResponse {
                results: vec![],
                duration_ms: 0,
            }),
        ),
    }
}

#[derive(Deserialize)]
struct BatchSearchRequest {
    vectors: Vec<Vec<f32>>,
    k: Option<usize>,
    filter: Option<SearchFilterRequest>,
}

#[derive(Serialize)]
struct BatchSearchResponse {
    results: Vec<Vec<SearchResultItem>>,
    duration_ms: u64,
}

async fn search_batch(
    State(engine): State<Arc<VectorEngine>>,
    Path(collection): Path<String>,
    Json(req): Json<BatchSearchRequest>,
) -> impl IntoResponse {
    let start = std::time::Instant::now();
    let k = req.k.unwrap_or(10);

    let filter = req.filter.map(|f| {
        let mut filter = SearchFilter::new();
        if let Some(meta) = f.metadata {
            filter.metadata = meta;
        }
        filter.min_score = f.min_score;
        filter
    });

    match engine
        .search_batch(&collection, &req.vectors, k, filter)
        .await
    {
        Ok(all_results) => {
            let response = BatchSearchResponse {
                results: all_results
                    .into_iter()
                    .map(|results| {
                        results
                            .into_iter()
                            .map(|r| SearchResultItem {
                                id: r.id.to_string(),
                                score: r.score,
                                vector: None,
                                metadata: r.metadata,
                            })
                            .collect()
                    })
                    .collect(),
                duration_ms: start.elapsed().as_millis() as u64,
            };
            (StatusCode::OK, Json(response))
        }
        Err(_e) => (
            StatusCode::BAD_REQUEST,
            Json(BatchSearchResponse {
                results: vec![],
                duration_ms: 0,
            }),
        ),
    }
}
