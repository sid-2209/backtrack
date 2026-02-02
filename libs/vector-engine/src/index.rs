//! Vector index implementations.

use crate::config::{IndexConfig, IndexType};
use crate::error::{VectorError, VectorResult};
use crate::types::{DistanceMetric, SearchFilter, SearchResult, Vector, VectorId};
use ordered_float::OrderedFloat;
use parking_lot::RwLock;
use rayon::prelude::*;
use std::collections::{BinaryHeap, HashMap};

/// Trait for vector index implementations
pub trait VectorIndex: Send + Sync {
    /// Add a vector to the index
    fn add(&self, id: VectorId, vector: &Vector) -> VectorResult<()>;

    /// Remove a vector from the index
    fn remove(&self, id: &VectorId) -> VectorResult<bool>;

    /// Search for nearest neighbors
    fn search(&self, query: &Vector, k: usize, filter: Option<&SearchFilter>)
        -> VectorResult<Vec<SearchResult>>;

    /// Get the number of vectors in the index
    fn len(&self) -> usize;

    /// Check if index is empty
    fn is_empty(&self) -> bool {
        self.len() == 0
    }

    /// Get index type name
    fn index_type(&self) -> &'static str;
}

/// Create index based on configuration
pub fn create_index(
    config: &IndexConfig,
    dimension: usize,
    metric: DistanceMetric,
) -> Box<dyn VectorIndex> {
    match config.index_type {
        IndexType::Hnsw => Box::new(HnswIndex::new(
            dimension,
            metric,
            config.hnsw_m,
            config.ef_construction,
            config.ef_search,
        )),
        IndexType::Flat => Box::new(FlatIndex::new(dimension, metric)),
        IndexType::Ivf => Box::new(FlatIndex::new(dimension, metric)), // TODO: Implement IVF
    }
}

/// Flat (brute-force) index for exact search
pub struct FlatIndex {
    dimension: usize,
    metric: DistanceMetric,
    vectors: RwLock<HashMap<VectorId, Vector>>,
}

impl FlatIndex {
    pub fn new(dimension: usize, metric: DistanceMetric) -> Self {
        Self {
            dimension,
            metric,
            vectors: RwLock::new(HashMap::new()),
        }
    }
}

impl VectorIndex for FlatIndex {
    fn add(&self, id: VectorId, vector: &Vector) -> VectorResult<()> {
        if vector.len() != self.dimension {
            return Err(VectorError::DimensionMismatch {
                expected: self.dimension,
                got: vector.len(),
            });
        }

        let mut vectors = self.vectors.write();
        vectors.insert(id, vector.clone());
        Ok(())
    }

    fn remove(&self, id: &VectorId) -> VectorResult<bool> {
        let mut vectors = self.vectors.write();
        Ok(vectors.remove(id).is_some())
    }

    fn search(
        &self,
        query: &Vector,
        k: usize,
        filter: Option<&SearchFilter>,
    ) -> VectorResult<Vec<SearchResult>> {
        if query.len() != self.dimension {
            return Err(VectorError::DimensionMismatch {
                expected: self.dimension,
                got: query.len(),
            });
        }

        let vectors = self.vectors.read();

        // Parallel similarity computation
        let mut results: Vec<SearchResult> = vectors
            .par_iter()
            .filter_map(|(id, vector)| {
                // Apply filter
                if let Some(f) = filter {
                    if !f.exclude_ids.is_empty() && f.exclude_ids.contains(id) {
                        return None;
                    }
                    if !f.include_ids.is_empty() && !f.include_ids.contains(id) {
                        return None;
                    }
                }

                let score = self.metric.similarity(query, vector);

                // Apply score filter
                if let Some(f) = filter {
                    if let Some(min) = f.min_score {
                        if score < min {
                            return None;
                        }
                    }
                    if let Some(max) = f.max_score {
                        if score > max {
                            return None;
                        }
                    }
                }

                Some(SearchResult::new(*id, score))
            })
            .collect();

        // Sort by score descending
        results.sort_by(|a, b| {
            OrderedFloat(b.score)
                .partial_cmp(&OrderedFloat(a.score))
                .unwrap()
        });

        // Take top k
        results.truncate(k);

        Ok(results)
    }

    fn len(&self) -> usize {
        self.vectors.read().len()
    }

    fn index_type(&self) -> &'static str {
        "flat"
    }
}

/// HNSW (Hierarchical Navigable Small World) index
pub struct HnswIndex {
    dimension: usize,
    metric: DistanceMetric,
    m: usize,
    ef_construction: usize,
    ef_search: usize,
    // Internal data structures
    vectors: RwLock<HashMap<VectorId, Vector>>,
    id_to_internal: RwLock<HashMap<VectorId, usize>>,
    internal_to_id: RwLock<HashMap<usize, VectorId>>,
    layers: RwLock<Vec<Layer>>,
    entry_point: RwLock<Option<usize>>,
    max_level: RwLock<usize>,
    next_internal_id: RwLock<usize>,
}

/// HNSW layer with neighbor lists
#[derive(Default)]
struct Layer {
    neighbors: HashMap<usize, Vec<usize>>,
}

impl HnswIndex {
    pub fn new(
        dimension: usize,
        metric: DistanceMetric,
        m: usize,
        ef_construction: usize,
        ef_search: usize,
    ) -> Self {
        Self {
            dimension,
            metric,
            m,
            ef_construction,
            ef_search,
            vectors: RwLock::new(HashMap::new()),
            id_to_internal: RwLock::new(HashMap::new()),
            internal_to_id: RwLock::new(HashMap::new()),
            layers: RwLock::new(vec![Layer::default()]),
            entry_point: RwLock::new(None),
            max_level: RwLock::new(0),
            next_internal_id: RwLock::new(0),
        }
    }

    /// Generate random level for new node
    fn random_level(&self) -> usize {
        let ml = 1.0 / (self.m as f64).ln();
        let r: f64 = rand::random();
        ((-r.ln() * ml).floor() as usize).min(16)
    }

    /// Get distance between two internal nodes
    #[allow(dead_code)]
    fn distance(&self, a: usize, b: usize) -> f32 {
        let vectors = self.vectors.read();
        let internal_to_id = self.internal_to_id.read();

        let id_a = internal_to_id.get(&a).unwrap();
        let id_b = internal_to_id.get(&b).unwrap();

        let vec_a = vectors.get(id_a).unwrap();
        let vec_b = vectors.get(id_b).unwrap();

        self.metric.distance(vec_a, vec_b)
    }

    /// Search layer for nearest neighbors
    fn search_layer(
        &self,
        query: &Vector,
        entry_points: &[usize],
        ef: usize,
        layer: usize,
    ) -> Vec<(usize, f32)> {
        let vectors = self.vectors.read();
        let internal_to_id = self.internal_to_id.read();
        let layers = self.layers.read();

        let mut visited = std::collections::HashSet::new();
        let mut candidates = BinaryHeap::new();
        let mut results = BinaryHeap::new();

        for &ep in entry_points {
            let id = internal_to_id.get(&ep).unwrap();
            let vec = vectors.get(id).unwrap();
            let dist = self.metric.distance(query, vec);

            visited.insert(ep);
            candidates.push(std::cmp::Reverse((OrderedFloat(dist), ep)));
            results.push((OrderedFloat(dist), ep));
        }

        while let Some(std::cmp::Reverse((OrderedFloat(c_dist), c))) = candidates.pop() {
            let (OrderedFloat(f_dist), _) = *results.peek().unwrap();

            if c_dist > f_dist {
                break;
            }

            if let Some(layer_data) = layers.get(layer) {
                if let Some(neighbors) = layer_data.neighbors.get(&c) {
                    for &neighbor in neighbors {
                        if visited.insert(neighbor) {
                            let id = internal_to_id.get(&neighbor).unwrap();
                            let vec = vectors.get(id).unwrap();
                            let dist = self.metric.distance(query, vec);

                            let (OrderedFloat(f_dist), _) = *results.peek().unwrap();

                            if dist < f_dist || results.len() < ef {
                                candidates
                                    .push(std::cmp::Reverse((OrderedFloat(dist), neighbor)));
                                results.push((OrderedFloat(dist), neighbor));

                                if results.len() > ef {
                                    results.pop();
                                }
                            }
                        }
                    }
                }
            }
        }

        results
            .into_sorted_vec()
            .into_iter()
            .map(|(OrderedFloat(d), id)| (id, d))
            .collect()
    }
}

impl VectorIndex for HnswIndex {
    fn add(&self, id: VectorId, vector: &Vector) -> VectorResult<()> {
        if vector.len() != self.dimension {
            return Err(VectorError::DimensionMismatch {
                expected: self.dimension,
                got: vector.len(),
            });
        }

        // Get internal ID
        let internal_id = {
            let mut next = self.next_internal_id.write();
            let id = *next;
            *next += 1;
            id
        };

        // Store vector
        {
            let mut vectors = self.vectors.write();
            let mut id_to_internal = self.id_to_internal.write();
            let mut internal_to_id = self.internal_to_id.write();

            vectors.insert(id, vector.clone());
            id_to_internal.insert(id, internal_id);
            internal_to_id.insert(internal_id, id);
        }

        // Generate level for this node
        let level = self.random_level();

        // Get current entry point and max level
        let entry_point = *self.entry_point.read();
        let current_max_level = *self.max_level.read();

        // Ensure we have enough layers
        {
            let mut layers = self.layers.write();
            while layers.len() <= level {
                layers.push(Layer::default());
            }
        }

        // If first node, set as entry point
        if entry_point.is_none() {
            *self.entry_point.write() = Some(internal_id);
            *self.max_level.write() = level;
            return Ok(());
        }

        let entry_point = entry_point.unwrap();

        // Search from top to insertion level
        let mut ep = vec![entry_point];
        for lc in (level + 1..=current_max_level).rev() {
            let nearest = self.search_layer(vector, &ep, 1, lc);
            if !nearest.is_empty() {
                ep = vec![nearest[0].0];
            }
        }

        // Insert at each level
        for lc in (0..=level.min(current_max_level)).rev() {
            let neighbors = self.search_layer(vector, &ep, self.ef_construction, lc);

            // Select M neighbors
            let m_neighbors: Vec<usize> = neighbors
                .iter()
                .take(self.m)
                .map(|(id, _)| *id)
                .collect();

            // Add connections
            {
                let mut layers = self.layers.write();
                if let Some(layer) = layers.get_mut(lc) {
                    layer.neighbors.insert(internal_id, m_neighbors.clone());

                    // Add reverse connections
                    for &neighbor in &m_neighbors {
                        let entry = layer.neighbors.entry(neighbor).or_default();
                        entry.push(internal_id);

                        // Prune if too many neighbors
                        if entry.len() > self.m * 2 {
                            entry.truncate(self.m);
                        }
                    }
                }
            }

            ep = neighbors.iter().map(|(id, _)| *id).collect();
        }

        // Update entry point if new level is higher
        if level > current_max_level {
            *self.entry_point.write() = Some(internal_id);
            *self.max_level.write() = level;
        }

        Ok(())
    }

    fn remove(&self, id: &VectorId) -> VectorResult<bool> {
        let internal_id = {
            let id_to_internal = self.id_to_internal.read();
            match id_to_internal.get(id) {
                Some(&id) => id,
                None => return Ok(false),
            }
        };

        // Remove from vectors
        {
            let mut vectors = self.vectors.write();
            let mut id_to_internal = self.id_to_internal.write();
            let mut internal_to_id = self.internal_to_id.write();

            vectors.remove(id);
            id_to_internal.remove(id);
            internal_to_id.remove(&internal_id);
        }

        // Remove from layers
        {
            let mut layers = self.layers.write();
            for layer in layers.iter_mut() {
                layer.neighbors.remove(&internal_id);
                for neighbors in layer.neighbors.values_mut() {
                    neighbors.retain(|&n| n != internal_id);
                }
            }
        }

        Ok(true)
    }

    fn search(
        &self,
        query: &Vector,
        k: usize,
        filter: Option<&SearchFilter>,
    ) -> VectorResult<Vec<SearchResult>> {
        if query.len() != self.dimension {
            return Err(VectorError::DimensionMismatch {
                expected: self.dimension,
                got: query.len(),
            });
        }

        let entry_point = *self.entry_point.read();
        if entry_point.is_none() {
            return Ok(vec![]);
        }

        let entry_point = entry_point.unwrap();
        let max_level = *self.max_level.read();

        // Search from top layer down to layer 1
        let mut ep = vec![entry_point];
        for lc in (1..=max_level).rev() {
            let nearest = self.search_layer(query, &ep, 1, lc);
            if !nearest.is_empty() {
                ep = vec![nearest[0].0];
            }
        }

        // Search layer 0 with ef_search
        let candidates = self.search_layer(query, &ep, self.ef_search.max(k), 0);

        // Convert to external IDs and apply filter
        let internal_to_id = self.internal_to_id.read();
        let _vectors = self.vectors.read();

        let mut results: Vec<SearchResult> = candidates
            .into_iter()
            .filter_map(|(internal_id, distance)| {
                let id = *internal_to_id.get(&internal_id)?;

                // Apply filter
                if let Some(f) = filter {
                    if !f.exclude_ids.is_empty() && f.exclude_ids.contains(&id) {
                        return None;
                    }
                    if !f.include_ids.is_empty() && !f.include_ids.contains(&id) {
                        return None;
                    }
                }

                // Convert distance to similarity score
                let score = 1.0 / (1.0 + distance);

                // Apply score filter
                if let Some(f) = filter {
                    if let Some(min) = f.min_score {
                        if score < min {
                            return None;
                        }
                    }
                }

                Some(SearchResult::new(id, score))
            })
            .take(k)
            .collect();

        // Sort by score descending
        results.sort_by(|a, b| {
            OrderedFloat(b.score)
                .partial_cmp(&OrderedFloat(a.score))
                .unwrap()
        });

        Ok(results)
    }

    fn len(&self) -> usize {
        self.vectors.read().len()
    }

    fn index_type(&self) -> &'static str {
        "hnsw"
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_flat_index() {
        let index = FlatIndex::new(3, DistanceMetric::Cosine);

        let id1 = uuid::Uuid::new_v4();
        let id2 = uuid::Uuid::new_v4();

        index.add(id1, &vec![1.0, 0.0, 0.0]).unwrap();
        index.add(id2, &vec![0.9, 0.1, 0.0]).unwrap();

        let results = index.search(&vec![1.0, 0.0, 0.0], 2, None).unwrap();

        assert_eq!(results.len(), 2);
        assert_eq!(results[0].id, id1);
    }

    #[test]
    fn test_hnsw_index() {
        let index = HnswIndex::new(3, DistanceMetric::Cosine, 16, 100, 50);

        let id1 = uuid::Uuid::new_v4();
        let id2 = uuid::Uuid::new_v4();

        index.add(id1, &vec![1.0, 0.0, 0.0]).unwrap();
        index.add(id2, &vec![0.9, 0.1, 0.0]).unwrap();

        let results = index.search(&vec![1.0, 0.0, 0.0], 2, None).unwrap();

        assert_eq!(results.len(), 2);
    }

    #[test]
    fn test_search_with_filter() {
        let index = FlatIndex::new(3, DistanceMetric::Cosine);

        let id1 = uuid::Uuid::new_v4();
        let id2 = uuid::Uuid::new_v4();
        let id3 = uuid::Uuid::new_v4();

        index.add(id1, &vec![1.0, 0.0, 0.0]).unwrap();
        index.add(id2, &vec![0.9, 0.1, 0.0]).unwrap();
        index.add(id3, &vec![0.0, 1.0, 0.0]).unwrap();

        let filter = SearchFilter::new().exclude(id1);
        let results = index.search(&vec![1.0, 0.0, 0.0], 2, Some(&filter)).unwrap();

        assert_eq!(results.len(), 2);
        assert!(!results.iter().any(|r| r.id == id1));
    }
}
