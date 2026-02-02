//! Configuration for the vector engine.

use serde::{Deserialize, Serialize};
use std::path::PathBuf;

/// Main configuration for the vector engine
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VectorEngineConfig {
    /// Data directory for persistent storage
    pub data_dir: PathBuf,

    /// Default vector dimension
    #[serde(default = "default_dimension")]
    pub default_dimension: usize,

    /// Index configuration
    #[serde(default)]
    pub index_config: IndexConfig,

    /// Storage configuration
    #[serde(default)]
    pub storage_config: StorageConfig,

    /// Cache configuration
    #[serde(default)]
    pub cache_config: CacheConfig,

    /// Server configuration
    #[serde(default)]
    pub server_config: ServerConfig,
}

fn default_dimension() -> usize {
    1152 // SigLIP 2 dimension
}

impl Default for VectorEngineConfig {
    fn default() -> Self {
        Self {
            data_dir: PathBuf::from("/var/lib/backtrack/vectors"),
            default_dimension: default_dimension(),
            index_config: IndexConfig::default(),
            storage_config: StorageConfig::default(),
            cache_config: CacheConfig::default(),
            server_config: ServerConfig::default(),
        }
    }
}

impl VectorEngineConfig {
    /// Create config from environment variables
    pub fn from_env() -> Self {
        let mut config = Self::default();

        if let Ok(data_dir) = std::env::var("BACKTRACK_DATA_DIR") {
            config.data_dir = PathBuf::from(data_dir);
        }

        if let Ok(dim) = std::env::var("BACKTRACK_DEFAULT_DIMENSION") {
            if let Ok(d) = dim.parse() {
                config.default_dimension = d;
            }
        }

        config
    }

    /// Load configuration from TOML file
    pub fn from_file(path: &str) -> anyhow::Result<Self> {
        let content = std::fs::read_to_string(path)?;
        let config: Self = toml::from_str(&content)?;
        Ok(config)
    }
}

/// Index configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IndexConfig {
    /// Index type
    #[serde(default)]
    pub index_type: IndexType,

    /// HNSW M parameter (connections per layer)
    #[serde(default = "default_hnsw_m")]
    pub hnsw_m: usize,

    /// HNSW ef_construction (construction search width)
    #[serde(default = "default_ef_construction")]
    pub ef_construction: usize,

    /// HNSW ef_search (query search width)
    #[serde(default = "default_ef_search")]
    pub ef_search: usize,

    /// IVF number of clusters
    #[serde(default = "default_ivf_nlist")]
    pub ivf_nlist: usize,

    /// IVF number of probes during search
    #[serde(default = "default_ivf_nprobe")]
    pub ivf_nprobe: usize,
}

fn default_hnsw_m() -> usize {
    32
}
fn default_ef_construction() -> usize {
    200
}
fn default_ef_search() -> usize {
    100
}
fn default_ivf_nlist() -> usize {
    1024
}
fn default_ivf_nprobe() -> usize {
    32
}

impl Default for IndexConfig {
    fn default() -> Self {
        Self {
            index_type: IndexType::default(),
            hnsw_m: default_hnsw_m(),
            ef_construction: default_ef_construction(),
            ef_search: default_ef_search(),
            ivf_nlist: default_ivf_nlist(),
            ivf_nprobe: default_ivf_nprobe(),
        }
    }
}

impl IndexConfig {
    /// Create HNSW index configuration
    pub fn hnsw(m: usize, ef_construction: usize) -> Self {
        Self {
            index_type: IndexType::Hnsw,
            hnsw_m: m,
            ef_construction,
            ..Default::default()
        }
    }

    /// Create IVF index configuration
    pub fn ivf(nlist: usize, nprobe: usize) -> Self {
        Self {
            index_type: IndexType::Ivf,
            ivf_nlist: nlist,
            ivf_nprobe: nprobe,
            ..Default::default()
        }
    }

    /// Create flat (brute-force) index configuration
    pub fn flat() -> Self {
        Self {
            index_type: IndexType::Flat,
            ..Default::default()
        }
    }
}

/// Index type
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum IndexType {
    /// HNSW (Hierarchical Navigable Small World)
    #[default]
    Hnsw,
    /// IVF (Inverted File Index)
    Ivf,
    /// Flat (brute-force, exact)
    Flat,
}

/// Storage configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StorageConfig {
    /// Enable write-ahead log
    #[serde(default = "default_true")]
    pub wal_enabled: bool,

    /// Compression algorithm
    #[serde(default)]
    pub compression: Compression,

    /// Maximum file size before rotation (in bytes)
    #[serde(default = "default_max_file_size")]
    pub max_file_size: u64,

    /// Number of background compaction threads
    #[serde(default = "default_compaction_threads")]
    pub compaction_threads: usize,
}

fn default_true() -> bool {
    true
}
fn default_max_file_size() -> u64 {
    1024 * 1024 * 1024 // 1GB
}
fn default_compaction_threads() -> usize {
    4
}

impl Default for StorageConfig {
    fn default() -> Self {
        Self {
            wal_enabled: default_true(),
            compression: Compression::default(),
            max_file_size: default_max_file_size(),
            compaction_threads: default_compaction_threads(),
        }
    }
}

/// Compression algorithm
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum Compression {
    None,
    #[default]
    Lz4,
    Zstd,
    Snappy,
}

/// Cache configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CacheConfig {
    /// Enable caching
    #[serde(default = "default_true")]
    pub enabled: bool,

    /// Cache size in megabytes
    #[serde(default = "default_cache_size")]
    pub size_mb: usize,

    /// Cache TTL in seconds
    #[serde(default = "default_cache_ttl")]
    pub ttl_seconds: u64,
}

fn default_cache_size() -> usize {
    4096 // 4GB
}
fn default_cache_ttl() -> u64 {
    3600 // 1 hour
}

impl Default for CacheConfig {
    fn default() -> Self {
        Self {
            enabled: default_true(),
            size_mb: default_cache_size(),
            ttl_seconds: default_cache_ttl(),
        }
    }
}

/// Server configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ServerConfig {
    /// gRPC port
    #[serde(default = "default_grpc_port")]
    pub grpc_port: u16,

    /// HTTP/REST port
    #[serde(default = "default_http_port")]
    pub http_port: u16,

    /// Prometheus metrics port
    #[serde(default = "default_metrics_port")]
    pub metrics_port: u16,

    /// Number of worker threads
    #[serde(default = "default_worker_threads")]
    pub worker_threads: usize,

    /// Maximum concurrent requests
    #[serde(default = "default_max_concurrent")]
    pub max_concurrent_requests: usize,
}

fn default_grpc_port() -> u16 {
    50052
}
fn default_http_port() -> u16 {
    8082
}
fn default_metrics_port() -> u16 {
    9092
}
fn default_worker_threads() -> usize {
    num_cpus::get()
}
fn default_max_concurrent() -> usize {
    10000
}

impl Default for ServerConfig {
    fn default() -> Self {
        Self {
            grpc_port: default_grpc_port(),
            http_port: default_http_port(),
            metrics_port: default_metrics_port(),
            worker_threads: default_worker_threads(),
            max_concurrent_requests: default_max_concurrent(),
        }
    }
}

// Helper function to get CPU count (used in defaults)
#[allow(dead_code)]
fn num_cpus() -> usize {
    std::thread::available_parallelism()
        .map(|p| p.get())
        .unwrap_or(8)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_default_config() {
        let config = VectorEngineConfig::default();
        assert_eq!(config.default_dimension, 1152);
        assert_eq!(config.index_config.hnsw_m, 32);
    }

    #[test]
    fn test_hnsw_config() {
        let config = IndexConfig::hnsw(16, 100);
        assert_eq!(config.index_type, IndexType::Hnsw);
        assert_eq!(config.hnsw_m, 16);
        assert_eq!(config.ef_construction, 100);
    }
}
