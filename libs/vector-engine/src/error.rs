//! Error types for the vector engine.

use thiserror::Error;

/// Vector engine error type
#[derive(Error, Debug)]
pub enum VectorError {
    #[error("Collection not found: {0}")]
    CollectionNotFound(String),

    #[error("Collection already exists: {0}")]
    CollectionAlreadyExists(String),

    #[error("Vector dimension mismatch: expected {expected}, got {got}")]
    DimensionMismatch { expected: usize, got: usize },

    #[error("Vector not found: {0}")]
    VectorNotFound(String),

    #[error("Invalid vector: {0}")]
    InvalidVector(String),

    #[error("Index error: {0}")]
    IndexError(String),

    #[error("Storage error: {0}")]
    StorageError(String),

    #[error("Serialization error: {0}")]
    SerializationError(String),

    #[error("Configuration error: {0}")]
    ConfigError(String),

    #[error("Internal error: {0}")]
    Internal(String),
}

impl From<rocksdb::Error> for VectorError {
    fn from(err: rocksdb::Error) -> Self {
        VectorError::StorageError(err.to_string())
    }
}

impl From<bincode::Error> for VectorError {
    fn from(err: bincode::Error) -> Self {
        VectorError::SerializationError(err.to_string())
    }
}

impl From<serde_json::Error> for VectorError {
    fn from(err: serde_json::Error) -> Self {
        VectorError::SerializationError(err.to_string())
    }
}

/// Result type for vector operations
pub type VectorResult<T> = Result<T, VectorError>;
