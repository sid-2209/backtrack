//! Prometheus metrics for the vector engine.

use once_cell::sync::Lazy;
use prometheus::{
    register_counter_vec, register_histogram_vec, register_int_gauge_vec, CounterVec, HistogramVec,
    IntGaugeVec,
};

/// Request counter by operation and collection
pub static REQUESTS: Lazy<CounterVec> = Lazy::new(|| {
    register_counter_vec!(
        "backtrack_vector_requests_total",
        "Total number of requests by operation and collection",
        &["operation", "collection"]
    )
    .unwrap()
});

/// Request latency histogram
pub static REQUEST_LATENCY: Lazy<HistogramVec> = Lazy::new(|| {
    register_histogram_vec!(
        "backtrack_vector_request_latency_seconds",
        "Request latency in seconds",
        &["operation", "collection"],
        vec![0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0]
    )
    .unwrap()
});

/// Error counter
pub static ERRORS: Lazy<CounterVec> = Lazy::new(|| {
    register_counter_vec!(
        "backtrack_vector_errors_total",
        "Total number of errors by operation and error type",
        &["operation", "error_type"]
    )
    .unwrap()
});

/// Collection size gauge
pub static COLLECTION_SIZE: Lazy<IntGaugeVec> = Lazy::new(|| {
    register_int_gauge_vec!(
        "backtrack_vector_collection_size",
        "Number of vectors in collection",
        &["collection"]
    )
    .unwrap()
});

/// Index memory usage gauge
pub static INDEX_MEMORY_BYTES: Lazy<IntGaugeVec> = Lazy::new(|| {
    register_int_gauge_vec!(
        "backtrack_vector_index_memory_bytes",
        "Memory usage of index in bytes",
        &["collection", "index_type"]
    )
    .unwrap()
});

/// Search recall@k metric
pub static SEARCH_RECALL: Lazy<HistogramVec> = Lazy::new(|| {
    register_histogram_vec!(
        "backtrack_vector_search_recall",
        "Search recall accuracy",
        &["collection", "k"],
        vec![0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.99, 1.0]
    )
    .unwrap()
});

/// Record a request
pub fn record_request(operation: &str, collection: &str) {
    REQUESTS
        .with_label_values(&[operation, collection])
        .inc();
}

/// Record request latency
pub fn record_latency(operation: &str, collection: &str, duration_secs: f64) {
    REQUEST_LATENCY
        .with_label_values(&[operation, collection])
        .observe(duration_secs);
}

/// Record an error
pub fn record_error(operation: &str, error_type: &str) {
    ERRORS
        .with_label_values(&[operation, error_type])
        .inc();
}

/// Update collection size
pub fn update_collection_size(collection: &str, size: i64) {
    COLLECTION_SIZE
        .with_label_values(&[collection])
        .set(size);
}

/// Update index memory usage
pub fn update_index_memory(collection: &str, index_type: &str, bytes: i64) {
    INDEX_MEMORY_BYTES
        .with_label_values(&[collection, index_type])
        .set(bytes);
}

/// Record search recall
pub fn record_search_recall(collection: &str, k: usize, recall: f64) {
    SEARCH_RECALL
        .with_label_values(&[collection, &k.to_string()])
        .observe(recall);
}
