//! Vector storage using RocksDB.

use crate::error::{VectorError, VectorResult};
use crate::types::{Vector, VectorId};
use parking_lot::RwLock;
use rocksdb::{Options, DB};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::Path;
use std::sync::Arc;

/// Stored vector with metadata
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StoredVector {
    pub id: VectorId,
    pub vector: Vector,
    pub metadata: Option<HashMap<String, serde_json::Value>>,
    pub created_at: i64,
}

/// Collection metadata
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CollectionMetadata {
    pub name: String,
    pub dimension: usize,
    pub count: u64,
    pub created_at: i64,
    pub updated_at: i64,
}

/// Vector storage backed by RocksDB
pub struct VectorStorage {
    db: Arc<DB>,
    collections: RwLock<HashMap<String, CollectionMetadata>>,
}

impl VectorStorage {
    /// Create new vector storage
    pub fn new<P: AsRef<Path>>(data_dir: P) -> VectorResult<Self> {
        let mut opts = Options::default();
        opts.create_if_missing(true);
        opts.set_max_open_files(10000);
        opts.set_write_buffer_size(256 * 1024 * 1024); // 256MB
        opts.set_max_write_buffer_number(4);
        opts.set_target_file_size_base(256 * 1024 * 1024); // 256MB
        opts.set_compression_type(rocksdb::DBCompressionType::Lz4);
        opts.increase_parallelism(num_cpus::get() as i32);

        let db = DB::open(&opts, data_dir)?;
        let storage = Self {
            db: Arc::new(db),
            collections: RwLock::new(HashMap::new()),
        };

        // Load existing collections
        storage.load_collections()?;

        Ok(storage)
    }

    /// Load collection metadata from storage
    fn load_collections(&self) -> VectorResult<()> {
        let prefix = b"_meta_collection_";
        let iter = self.db.prefix_iterator(prefix);

        let mut collections = self.collections.write();
        for item in iter {
            let (key, value) = item.map_err(|e| VectorError::StorageError(e.to_string()))?;
            if key.starts_with(prefix) {
                let metadata: CollectionMetadata = bincode::deserialize(&value)?;
                collections.insert(metadata.name.clone(), metadata);
            }
        }

        Ok(())
    }

    /// Create a new collection
    pub fn create_collection(&self, name: &str, dimension: usize) -> VectorResult<()> {
        let mut collections = self.collections.write();

        if collections.contains_key(name) {
            return Err(VectorError::CollectionAlreadyExists(name.to_string()));
        }

        let now = chrono::Utc::now().timestamp();
        let metadata = CollectionMetadata {
            name: name.to_string(),
            dimension,
            count: 0,
            created_at: now,
            updated_at: now,
        };

        // Store metadata
        let key = format!("_meta_collection_{}", name);
        let value = bincode::serialize(&metadata)?;
        self.db
            .put(key.as_bytes(), &value)
            .map_err(|e| VectorError::StorageError(e.to_string()))?;

        collections.insert(name.to_string(), metadata);

        Ok(())
    }

    /// Delete a collection
    pub fn delete_collection(&self, name: &str) -> VectorResult<()> {
        let mut collections = self.collections.write();

        if !collections.contains_key(name) {
            return Err(VectorError::CollectionNotFound(name.to_string()));
        }

        // Delete all vectors in collection
        let prefix = format!("{}_", name);
        let iter = self.db.prefix_iterator(prefix.as_bytes());
        for item in iter {
            let (key, _) = item.map_err(|e| VectorError::StorageError(e.to_string()))?;
            if key.starts_with(prefix.as_bytes()) {
                self.db
                    .delete(&key)
                    .map_err(|e| VectorError::StorageError(e.to_string()))?;
            }
        }

        // Delete metadata
        let meta_key = format!("_meta_collection_{}", name);
        self.db
            .delete(meta_key.as_bytes())
            .map_err(|e| VectorError::StorageError(e.to_string()))?;

        collections.remove(name);

        Ok(())
    }

    /// Get collection metadata
    pub fn get_collection(&self, name: &str) -> VectorResult<CollectionMetadata> {
        let collections = self.collections.read();
        collections
            .get(name)
            .cloned()
            .ok_or_else(|| VectorError::CollectionNotFound(name.to_string()))
    }

    /// List all collections
    pub fn list_collections(&self) -> Vec<CollectionMetadata> {
        let collections = self.collections.read();
        collections.values().cloned().collect()
    }

    /// Insert a vector
    pub fn insert_vector(
        &self,
        collection: &str,
        id: VectorId,
        vector: Vector,
        metadata: Option<HashMap<String, serde_json::Value>>,
    ) -> VectorResult<()> {
        // Verify collection exists and dimension matches
        {
            let collections = self.collections.read();
            let col = collections
                .get(collection)
                .ok_or_else(|| VectorError::CollectionNotFound(collection.to_string()))?;

            if vector.len() != col.dimension {
                return Err(VectorError::DimensionMismatch {
                    expected: col.dimension,
                    got: vector.len(),
                });
            }
        }

        let stored = StoredVector {
            id,
            vector,
            metadata,
            created_at: chrono::Utc::now().timestamp(),
        };

        let key = format!("{}_{}", collection, id);
        let value = bincode::serialize(&stored)?;

        self.db
            .put(key.as_bytes(), &value)
            .map_err(|e| VectorError::StorageError(e.to_string()))?;

        // Update count
        {
            let mut collections = self.collections.write();
            if let Some(col) = collections.get_mut(collection) {
                col.count += 1;
                col.updated_at = chrono::Utc::now().timestamp();

                // Persist metadata update
                let meta_key = format!("_meta_collection_{}", collection);
                let meta_value = bincode::serialize(col)?;
                self.db
                    .put(meta_key.as_bytes(), &meta_value)
                    .map_err(|e| VectorError::StorageError(e.to_string()))?;
            }
        }

        Ok(())
    }

    /// Get a vector by ID
    pub fn get_vector(&self, collection: &str, id: VectorId) -> VectorResult<StoredVector> {
        let key = format!("{}_{}", collection, id);
        let value = self
            .db
            .get(key.as_bytes())
            .map_err(|e| VectorError::StorageError(e.to_string()))?
            .ok_or_else(|| VectorError::VectorNotFound(id.to_string()))?;

        let stored: StoredVector = bincode::deserialize(&value)?;
        Ok(stored)
    }

    /// Delete a vector
    pub fn delete_vector(&self, collection: &str, id: VectorId) -> VectorResult<bool> {
        let key = format!("{}_{}", collection, id);

        // Check if exists
        let exists = self
            .db
            .get(key.as_bytes())
            .map_err(|e| VectorError::StorageError(e.to_string()))?
            .is_some();

        if exists {
            self.db
                .delete(key.as_bytes())
                .map_err(|e| VectorError::StorageError(e.to_string()))?;

            // Update count
            let mut collections = self.collections.write();
            if let Some(col) = collections.get_mut(collection) {
                col.count = col.count.saturating_sub(1);
                col.updated_at = chrono::Utc::now().timestamp();
            }
        }

        Ok(exists)
    }

    /// Iterate over all vectors in a collection
    pub fn iter_collection(
        &self,
        collection: &str,
    ) -> VectorResult<impl Iterator<Item = VectorResult<StoredVector>> + '_> {
        // Verify collection exists
        {
            let collections = self.collections.read();
            if !collections.contains_key(collection) {
                return Err(VectorError::CollectionNotFound(collection.to_string()));
            }
        }

        let prefix = format!("{}_", collection);
        let iter = self.db.prefix_iterator(prefix.as_bytes());

        Ok(iter.filter_map(move |item| {
            match item {
                Ok((key, value)) => {
                    if key.starts_with(prefix.as_bytes()) {
                        Some(bincode::deserialize(&value).map_err(|e| e.into()))
                    } else {
                        None
                    }
                }
                Err(e) => Some(Err(VectorError::StorageError(e.to_string()))),
            }
        }))
    }

    /// Flush all pending writes
    pub fn flush(&self) -> VectorResult<()> {
        self.db
            .flush()
            .map_err(|e| VectorError::StorageError(e.to_string()))
    }
}

// Number of CPUs helper
#[allow(dead_code)]
fn num_cpus() -> usize {
    std::thread::available_parallelism()
        .map(|p| p.get())
        .unwrap_or(8)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    #[test]
    fn test_create_collection() {
        let tmp = TempDir::new().unwrap();
        let storage = VectorStorage::new(tmp.path()).unwrap();

        storage.create_collection("test", 128).unwrap();

        let col = storage.get_collection("test").unwrap();
        assert_eq!(col.name, "test");
        assert_eq!(col.dimension, 128);
        assert_eq!(col.count, 0);
    }

    #[test]
    fn test_insert_and_get() {
        let tmp = TempDir::new().unwrap();
        let storage = VectorStorage::new(tmp.path()).unwrap();

        storage.create_collection("test", 3).unwrap();

        let id = uuid::Uuid::new_v4();
        let vector = vec![1.0, 2.0, 3.0];

        storage
            .insert_vector("test", id, vector.clone(), None)
            .unwrap();

        let stored = storage.get_vector("test", id).unwrap();
        assert_eq!(stored.id, id);
        assert_eq!(stored.vector, vector);
    }

    #[test]
    fn test_dimension_mismatch() {
        let tmp = TempDir::new().unwrap();
        let storage = VectorStorage::new(tmp.path()).unwrap();

        storage.create_collection("test", 3).unwrap();

        let id = uuid::Uuid::new_v4();
        let vector = vec![1.0, 2.0]; // Wrong dimension

        let result = storage.insert_vector("test", id, vector, None);
        assert!(matches!(result, Err(VectorError::DimensionMismatch { .. })));
    }
}
