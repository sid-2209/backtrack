//! Backtrack Vector Engine
//!
//! High-performance vector similarity search engine optimized for VLM embeddings.
//!
//! # Features
//!
//! - Multi-dimensional support (768-dim CLIP, 1152-dim SigLIP 2)
//! - HNSW indexing for fast approximate nearest neighbor search
//! - Hybrid search with metadata filtering
//! - Persistent storage with RocksDB
//! - gRPC and REST APIs
//!
//! # Example
//!
//! ```rust,ignore
//! use backtrack_vector::{VectorEngine, VectorEngineConfig};
//!
//! #[tokio::main]
//! async fn main() -> anyhow::Result<()> {
//!     let config = VectorEngineConfig::default();
//!     let engine = VectorEngine::new(config).await?;
//!
//!     engine.create_collection("memories", 1152).await?;
//!     
//!     let vectors = vec![vec![0.1; 1152]];
//!     engine.insert("memories", &vectors, None).await?;
//!
//!     Ok(())
//! }
//! ```

pub mod config;
pub mod engine;
pub mod error;
pub mod index;
pub mod metrics;
pub mod server;
pub mod storage;
pub mod types;

pub use config::{IndexConfig, VectorEngineConfig};
pub use engine::VectorEngine;
pub use error::{VectorError, VectorResult};
pub use types::{SearchFilter, SearchResult, Vector, VectorId};

/// Library version
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// Default vector dimension for SigLIP 2
pub const DEFAULT_DIMENSION: usize = 1152;

/// CLIP ViT-L dimension
pub const CLIP_DIMENSION: usize = 768;
