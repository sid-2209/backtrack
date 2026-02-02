//! Vector engine types.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use uuid::Uuid;

/// Unique identifier for a vector
pub type VectorId = Uuid;

/// Vector data type
pub type Vector = Vec<f32>;

/// Search result from a similarity query
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchResult {
    /// Vector ID
    pub id: VectorId,
    /// Similarity score (higher is more similar)
    pub score: f32,
    /// Optional metadata
    pub metadata: Option<HashMap<String, serde_json::Value>>,
    /// Optional vector data (if requested)
    pub vector: Option<Vector>,
}

impl SearchResult {
    pub fn new(id: VectorId, score: f32) -> Self {
        Self {
            id,
            score,
            metadata: None,
            vector: None,
        }
    }

    pub fn with_metadata(mut self, metadata: HashMap<String, serde_json::Value>) -> Self {
        self.metadata = Some(metadata);
        self
    }

    pub fn with_vector(mut self, vector: Vector) -> Self {
        self.vector = Some(vector);
        self
    }
}

/// Filter for search queries
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct SearchFilter {
    /// Metadata key-value filters (AND condition)
    #[serde(default)]
    pub metadata: HashMap<String, serde_json::Value>,
    /// Vector IDs to include (if non-empty)
    #[serde(default)]
    pub include_ids: Vec<VectorId>,
    /// Vector IDs to exclude
    #[serde(default)]
    pub exclude_ids: Vec<VectorId>,
    /// Minimum score threshold
    pub min_score: Option<f32>,
    /// Maximum score threshold
    pub max_score: Option<f32>,
}

impl SearchFilter {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn with_metadata(mut self, key: &str, value: serde_json::Value) -> Self {
        self.metadata.insert(key.to_string(), value);
        self
    }

    pub fn with_min_score(mut self, min_score: f32) -> Self {
        self.min_score = Some(min_score);
        self
    }

    pub fn exclude(mut self, id: VectorId) -> Self {
        self.exclude_ids.push(id);
        self
    }

    pub fn is_empty(&self) -> bool {
        self.metadata.is_empty()
            && self.include_ids.is_empty()
            && self.exclude_ids.is_empty()
            && self.min_score.is_none()
            && self.max_score.is_none()
    }
}

/// Collection statistics
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CollectionStats {
    /// Collection name
    pub name: String,
    /// Vector dimension
    pub dimension: usize,
    /// Total vector count
    pub count: u64,
    /// Index type
    pub index_type: String,
    /// Storage size in bytes
    pub storage_bytes: u64,
    /// Memory usage in bytes
    pub memory_bytes: u64,
}

/// Insert operation result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InsertResult {
    /// Inserted vector IDs
    pub ids: Vec<VectorId>,
    /// Number of vectors inserted
    pub count: usize,
    /// Duration in milliseconds
    pub duration_ms: u64,
}

/// Delete operation result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DeleteResult {
    /// Number of vectors deleted
    pub count: usize,
    /// Duration in milliseconds
    pub duration_ms: u64,
}

/// Distance metric for similarity computation
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum DistanceMetric {
    /// Cosine similarity (default for normalized embeddings)
    #[default]
    Cosine,
    /// Euclidean (L2) distance
    Euclidean,
    /// Dot product
    DotProduct,
    /// Manhattan (L1) distance
    Manhattan,
}

impl DistanceMetric {
    /// Compute similarity between two vectors
    pub fn similarity(&self, a: &[f32], b: &[f32]) -> f32 {
        debug_assert_eq!(a.len(), b.len());
        match self {
            DistanceMetric::Cosine => cosine_similarity(a, b),
            DistanceMetric::Euclidean => {
                let dist = euclidean_distance(a, b);
                1.0 / (1.0 + dist)
            }
            DistanceMetric::DotProduct => dot_product(a, b),
            DistanceMetric::Manhattan => {
                let dist = manhattan_distance(a, b);
                1.0 / (1.0 + dist)
            }
        }
    }

    /// Compute distance between two vectors
    pub fn distance(&self, a: &[f32], b: &[f32]) -> f32 {
        debug_assert_eq!(a.len(), b.len());
        match self {
            DistanceMetric::Cosine => 1.0 - cosine_similarity(a, b),
            DistanceMetric::Euclidean => euclidean_distance(a, b),
            DistanceMetric::DotProduct => -dot_product(a, b),
            DistanceMetric::Manhattan => manhattan_distance(a, b),
        }
    }
}

/// Compute cosine similarity
fn cosine_similarity(a: &[f32], b: &[f32]) -> f32 {
    let mut dot = 0.0f32;
    let mut norm_a = 0.0f32;
    let mut norm_b = 0.0f32;

    for (ai, bi) in a.iter().zip(b.iter()) {
        dot += ai * bi;
        norm_a += ai * ai;
        norm_b += bi * bi;
    }

    if norm_a == 0.0 || norm_b == 0.0 {
        return 0.0;
    }

    dot / (norm_a.sqrt() * norm_b.sqrt())
}

/// Compute dot product
fn dot_product(a: &[f32], b: &[f32]) -> f32 {
    a.iter().zip(b.iter()).map(|(ai, bi)| ai * bi).sum()
}

/// Compute Euclidean distance
fn euclidean_distance(a: &[f32], b: &[f32]) -> f32 {
    a.iter()
        .zip(b.iter())
        .map(|(ai, bi)| {
            let diff = ai - bi;
            diff * diff
        })
        .sum::<f32>()
        .sqrt()
}

/// Compute Manhattan distance
fn manhattan_distance(a: &[f32], b: &[f32]) -> f32 {
    a.iter()
        .zip(b.iter())
        .map(|(ai, bi)| (ai - bi).abs())
        .sum()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_cosine_similarity() {
        let a = vec![1.0, 0.0, 0.0];
        let b = vec![1.0, 0.0, 0.0];
        assert!((cosine_similarity(&a, &b) - 1.0).abs() < 1e-6);

        let c = vec![0.0, 1.0, 0.0];
        assert!(cosine_similarity(&a, &c).abs() < 1e-6);
    }

    #[test]
    fn test_euclidean_distance() {
        let a = vec![0.0, 0.0, 0.0];
        let b = vec![1.0, 0.0, 0.0];
        assert!((euclidean_distance(&a, &b) - 1.0).abs() < 1e-6);
    }

    #[test]
    fn test_search_filter() {
        let filter = SearchFilter::new()
            .with_metadata("source", serde_json::json!("camera"))
            .with_min_score(0.8)
            .exclude(Uuid::new_v4());

        assert!(!filter.is_empty());
        assert_eq!(filter.metadata.len(), 1);
        assert_eq!(filter.min_score, Some(0.8));
    }
}
