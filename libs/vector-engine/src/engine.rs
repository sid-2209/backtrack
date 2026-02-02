//! Main vector engine implementation.

use crate::config::{IndexConfig, VectorEngineConfig};
use crate::error::{VectorError, VectorResult};
use crate::index::{create_index, VectorIndex};
use crate::storage::VectorStorage;
use crate::types::{
    CollectionStats, DeleteResult, DistanceMetric, InsertResult, SearchFilter, SearchResult,
    Vector, VectorId,
};
use parking_lot::RwLock;
use std::collections::HashMap;
use std::sync::Arc;
use std::time::Instant;
use tracing::{debug, info, instrument};
use uuid::Uuid;

/// Collection with index and storage
struct Collection {
    name: String,
    dimension: usize,
    #[allow(dead_code)]
    metric: DistanceMetric,
    index: Box<dyn VectorIndex>,
}

/// Main vector engine
pub struct VectorEngine {
    config: VectorEngineConfig,
    storage: Arc<VectorStorage>,
    collections: RwLock<HashMap<String, Collection>>,
}

impl VectorEngine {
    /// Create a new vector engine
    #[instrument(skip(config))]
    pub async fn new(config: VectorEngineConfig) -> VectorResult<Self> {
        info!("Initializing vector engine at {:?}", config.data_dir);

        // Create data directory if needed
        std::fs::create_dir_all(&config.data_dir)
            .map_err(|e| VectorError::StorageError(e.to_string()))?;

        // Initialize storage
        let storage = Arc::new(VectorStorage::new(&config.data_dir)?);

        let engine = Self {
            config,
            storage,
            collections: RwLock::new(HashMap::new()),
        };

        // Load existing collections
        engine.load_collections().await?;

        info!("Vector engine initialized successfully");
        Ok(engine)
    }

    /// Load existing collections from storage
    async fn load_collections(&self) -> VectorResult<()> {
        let stored_collections = self.storage.list_collections();

        for meta in stored_collections {
            info!("Loading collection: {} ({} vectors)", meta.name, meta.count);

            let index = create_index(
                &self.config.index_config,
                meta.dimension,
                DistanceMetric::Cosine,
            );

            // Load vectors into index
            for stored in self.storage.iter_collection(&meta.name)? {
                let stored = stored?;
                index.add(stored.id, &stored.vector)?;
            }

            let collection = Collection {
                name: meta.name.clone(),
                dimension: meta.dimension,
                metric: DistanceMetric::Cosine,
                index,
            };

            self.collections.write().insert(meta.name, collection);
        }

        Ok(())
    }

    /// Create a new collection
    #[instrument(skip(self))]
    pub async fn create_collection(&self, name: &str, dimension: usize) -> VectorResult<()> {
        info!("Creating collection: {} (dim={})", name, dimension);

        // Create in storage
        self.storage.create_collection(name, dimension)?;

        // Create in-memory index
        let index = create_index(
            &self.config.index_config,
            dimension,
            DistanceMetric::Cosine,
        );

        let collection = Collection {
            name: name.to_string(),
            dimension,
            metric: DistanceMetric::Cosine,
            index,
        };

        self.collections
            .write()
            .insert(name.to_string(), collection);

        Ok(())
    }

    /// Create collection with custom configuration
    pub async fn create_collection_with_config(
        &self,
        name: &str,
        dimension: usize,
        index_config: IndexConfig,
        metric: DistanceMetric,
    ) -> VectorResult<()> {
        info!(
            "Creating collection: {} (dim={}, metric={:?})",
            name, dimension, metric
        );

        self.storage.create_collection(name, dimension)?;

        let index = create_index(&index_config, dimension, metric);

        let collection = Collection {
            name: name.to_string(),
            dimension,
            metric,
            index,
        };

        self.collections
            .write()
            .insert(name.to_string(), collection);

        Ok(())
    }

    /// Delete a collection
    #[instrument(skip(self))]
    pub async fn delete_collection(&self, name: &str) -> VectorResult<()> {
        info!("Deleting collection: {}", name);

        self.storage.delete_collection(name)?;
        self.collections.write().remove(name);

        Ok(())
    }

    /// List all collections
    pub async fn list_collections(&self) -> Vec<CollectionStats> {
        let collections = self.collections.read();
        collections
            .values()
            .map(|c| CollectionStats {
                name: c.name.clone(),
                dimension: c.dimension,
                count: c.index.len() as u64,
                index_type: c.index.index_type().to_string(),
                storage_bytes: 0, // TODO: Calculate
                memory_bytes: 0,  // TODO: Calculate
            })
            .collect()
    }

    /// Get collection statistics
    pub async fn get_collection_stats(&self, name: &str) -> VectorResult<CollectionStats> {
        let collections = self.collections.read();
        let collection = collections
            .get(name)
            .ok_or_else(|| VectorError::CollectionNotFound(name.to_string()))?;

        Ok(CollectionStats {
            name: collection.name.clone(),
            dimension: collection.dimension,
            count: collection.index.len() as u64,
            index_type: collection.index.index_type().to_string(),
            storage_bytes: 0,
            memory_bytes: 0,
        })
    }

    /// Insert vectors into a collection
    #[instrument(skip(self, vectors, metadata))]
    pub async fn insert(
        &self,
        collection: &str,
        vectors: &[Vector],
        metadata: Option<Vec<HashMap<String, serde_json::Value>>>,
    ) -> VectorResult<InsertResult> {
        let start = Instant::now();
        debug!(
            "Inserting {} vectors into {}",
            vectors.len(),
            collection
        );

        let mut ids = Vec::with_capacity(vectors.len());

        // Get collection
        let collections = self.collections.read();
        let col = collections
            .get(collection)
            .ok_or_else(|| VectorError::CollectionNotFound(collection.to_string()))?;

        for (i, vector) in vectors.iter().enumerate() {
            // Validate dimension
            if vector.len() != col.dimension {
                return Err(VectorError::DimensionMismatch {
                    expected: col.dimension,
                    got: vector.len(),
                });
            }

            let id = Uuid::new_v4();
            let meta = metadata.as_ref().and_then(|m| m.get(i).cloned());

            // Insert into storage
            self.storage
                .insert_vector(collection, id, vector.clone(), meta)?;

            // Insert into index
            col.index.add(id, vector)?;

            ids.push(id);
        }

        let duration_ms = start.elapsed().as_millis() as u64;
        debug!(
            "Inserted {} vectors in {}ms",
            ids.len(),
            duration_ms
        );

        Ok(InsertResult {
            ids,
            count: vectors.len(),
            duration_ms,
        })
    }

    /// Insert a single vector
    pub async fn insert_one(
        &self,
        collection: &str,
        vector: Vector,
        metadata: Option<HashMap<String, serde_json::Value>>,
    ) -> VectorResult<VectorId> {
        let result = self
            .insert(
                collection,
                &[vector],
                metadata.map(|m| vec![m]),
            )
            .await?;

        Ok(result.ids[0])
    }

    /// Search for similar vectors
    #[instrument(skip(self, query, filter))]
    pub async fn search(
        &self,
        collection: &str,
        query: &Vector,
        k: usize,
        filter: Option<SearchFilter>,
    ) -> VectorResult<Vec<SearchResult>> {
        let start = Instant::now();
        debug!("Searching {} for {} results", collection, k);

        let collections = self.collections.read();
        let col = collections
            .get(collection)
            .ok_or_else(|| VectorError::CollectionNotFound(collection.to_string()))?;

        if query.len() != col.dimension {
            return Err(VectorError::DimensionMismatch {
                expected: col.dimension,
                got: query.len(),
            });
        }

        let results = col.index.search(query, k, filter.as_ref())?;

        debug!(
            "Search completed in {}μs, found {} results",
            start.elapsed().as_micros(),
            results.len()
        );

        Ok(results)
    }

    /// Search with multiple queries (batch)
    pub async fn search_batch(
        &self,
        collection: &str,
        queries: &[Vector],
        k: usize,
        filter: Option<SearchFilter>,
    ) -> VectorResult<Vec<Vec<SearchResult>>> {
        let mut all_results = Vec::with_capacity(queries.len());

        for query in queries {
            let results = self.search(collection, query, k, filter.clone()).await?;
            all_results.push(results);
        }

        Ok(all_results)
    }

    /// Delete vectors by ID
    #[instrument(skip(self, ids))]
    pub async fn delete(&self, collection: &str, ids: &[VectorId]) -> VectorResult<DeleteResult> {
        let start = Instant::now();
        debug!("Deleting {} vectors from {}", ids.len(), collection);

        let collections = self.collections.read();
        let col = collections
            .get(collection)
            .ok_or_else(|| VectorError::CollectionNotFound(collection.to_string()))?;

        let mut deleted = 0;
        for id in ids {
            // Delete from storage
            if self.storage.delete_vector(collection, *id)? {
                // Delete from index
                col.index.remove(id)?;
                deleted += 1;
            }
        }

        let duration_ms = start.elapsed().as_millis() as u64;

        Ok(DeleteResult {
            count: deleted,
            duration_ms,
        })
    }

    /// Get a vector by ID
    pub async fn get(&self, collection: &str, id: VectorId) -> VectorResult<SearchResult> {
        let stored = self.storage.get_vector(collection, id)?;

        Ok(SearchResult {
            id: stored.id,
            score: 1.0,
            metadata: stored.metadata,
            vector: Some(stored.vector),
        })
    }

    /// Flush all pending writes to storage
    pub async fn flush(&self) -> VectorResult<()> {
        self.storage.flush()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    async fn create_test_engine() -> (VectorEngine, TempDir) {
        let tmp = TempDir::new().unwrap();
        let config = VectorEngineConfig {
            data_dir: tmp.path().to_path_buf(),
            default_dimension: 128,
            ..Default::default()
        };
        let engine = VectorEngine::new(config).await.unwrap();
        (engine, tmp)
    }

    #[tokio::test]
    async fn test_create_collection() {
        let (engine, _tmp) = create_test_engine().await;

        engine.create_collection("test", 128).await.unwrap();

        let stats = engine.get_collection_stats("test").await.unwrap();
        assert_eq!(stats.name, "test");
        assert_eq!(stats.dimension, 128);
        assert_eq!(stats.count, 0);
    }

    #[tokio::test]
    async fn test_insert_and_search() {
        let (engine, _tmp) = create_test_engine().await;

        engine.create_collection("test", 3).await.unwrap();

        let vectors = vec![vec![1.0, 0.0, 0.0], vec![0.9, 0.1, 0.0], vec![0.0, 1.0, 0.0]];

        engine.insert("test", &vectors, None).await.unwrap();

        let results = engine
            .search("test", &vec![1.0, 0.0, 0.0], 2, None)
            .await
            .unwrap();

        assert_eq!(results.len(), 2);
        // First result should be the exact match
        assert!(results[0].score > results[1].score);
    }

    #[tokio::test]
    async fn test_delete() {
        let (engine, _tmp) = create_test_engine().await;

        engine.create_collection("test", 3).await.unwrap();

        let id = engine
            .insert_one("test", vec![1.0, 0.0, 0.0], None)
            .await
            .unwrap();

        let result = engine.delete("test", &[id]).await.unwrap();
        assert_eq!(result.count, 1);

        let stats = engine.get_collection_stats("test").await.unwrap();
        assert_eq!(stats.count, 0);
    }
}
