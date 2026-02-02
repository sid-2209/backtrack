//! Benchmarks for the Backtrack Vector Engine
//!
//! Run with: cargo bench

use criterion::{black_box, criterion_group, criterion_main, Criterion, BenchmarkId, Throughput};
use backtrack_vector::{
    index::{VectorIndex, HnswConfig},
    types::{Vector, VectorId},
};
use rand::Rng;

const DIMENSIONS: usize = 768;

fn generate_random_vector(dim: usize) -> Vec<f32> {
    let mut rng = rand::thread_rng();
    (0..dim).map(|_| rng.gen::<f32>() * 2.0 - 1.0).collect()
}

fn generate_random_vectors(count: usize, dim: usize) -> Vec<Vec<f32>> {
    (0..count).map(|_| generate_random_vector(dim)).collect()
}

fn bench_vector_insert(c: &mut Criterion) {
    let mut group = c.benchmark_group("vector_insert");
    
    for size in [100, 1000, 10000].iter() {
        group.throughput(Throughput::Elements(*size as u64));
        group.bench_with_input(BenchmarkId::from_parameter(size), size, |b, &size| {
            let vectors = generate_random_vectors(size, DIMENSIONS);
            b.iter(|| {
                let config = HnswConfig::default();
                let mut index = VectorIndex::new(DIMENSIONS, config);
                for (i, vec) in vectors.iter().enumerate() {
                    let id = VectorId::new(i as u64);
                    index.insert(id, vec.clone()).unwrap();
                }
                black_box(index)
            });
        });
    }
    
    group.finish();
}

fn bench_vector_search(c: &mut Criterion) {
    let mut group = c.benchmark_group("vector_search");
    
    // Pre-build index with 10k vectors
    let config = HnswConfig::default();
    let mut index = VectorIndex::new(DIMENSIONS, config);
    let vectors = generate_random_vectors(10000, DIMENSIONS);
    
    for (i, vec) in vectors.iter().enumerate() {
        let id = VectorId::new(i as u64);
        index.insert(id, vec.clone()).unwrap();
    }
    
    let query = generate_random_vector(DIMENSIONS);
    
    for k in [1, 10, 50, 100].iter() {
        group.bench_with_input(BenchmarkId::new("top_k", k), k, |b, &k| {
            b.iter(|| {
                black_box(index.search(&query, k, None))
            });
        });
    }
    
    group.finish();
}

fn bench_cosine_similarity(c: &mut Criterion) {
    let mut group = c.benchmark_group("cosine_similarity");
    
    for dim in [384, 768, 1024, 1536].iter() {
        let v1 = generate_random_vector(*dim);
        let v2 = generate_random_vector(*dim);
        
        group.bench_with_input(BenchmarkId::new("dim", dim), dim, |b, _| {
            b.iter(|| {
                backtrack_vector::similarity::cosine_similarity(
                    black_box(&v1),
                    black_box(&v2)
                )
            });
        });
    }
    
    group.finish();
}

fn bench_batch_search(c: &mut Criterion) {
    let mut group = c.benchmark_group("batch_search");
    
    // Pre-build index with 50k vectors
    let config = HnswConfig::default();
    let mut index = VectorIndex::new(DIMENSIONS, config);
    let vectors = generate_random_vectors(50000, DIMENSIONS);
    
    for (i, vec) in vectors.iter().enumerate() {
        let id = VectorId::new(i as u64);
        index.insert(id, vec.clone()).unwrap();
    }
    
    for batch_size in [10, 50, 100].iter() {
        let queries: Vec<Vec<f32>> = generate_random_vectors(*batch_size, DIMENSIONS);
        
        group.throughput(Throughput::Elements(*batch_size as u64));
        group.bench_with_input(
            BenchmarkId::new("batch_size", batch_size),
            &queries,
            |b, queries| {
                b.iter(|| {
                    for query in queries {
                        black_box(index.search(query, 10, None));
                    }
                });
            }
        );
    }
    
    group.finish();
}

criterion_group!(
    benches,
    bench_vector_insert,
    bench_vector_search,
    bench_cosine_similarity,
    bench_batch_search,
);

criterion_main!(benches);
