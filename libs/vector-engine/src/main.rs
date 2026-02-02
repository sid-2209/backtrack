//! Backtrack Vector Engine Server
//!
//! High-performance vector similarity search server.

use backtrack_vector::{VectorEngine, VectorEngineConfig};
use backtrack_vector::server::{GrpcServer, HttpServer};
use clap::Parser;
use std::sync::Arc;
use tracing_subscriber::{layer::SubscriberExt, util::SubscriberInitExt};

#[derive(Parser, Debug)]
#[command(name = "backtrack-vector-server")]
#[command(about = "Backtrack Vector Engine Server")]
#[command(version)]
struct Args {
    /// Configuration file path
    #[arg(short, long)]
    config: Option<String>,

    /// Data directory
    #[arg(long, env = "BACKTRACK_DATA_DIR")]
    data_dir: Option<String>,

    /// gRPC port
    #[arg(long, default_value = "50052", env = "BACKTRACK_GRPC_PORT")]
    grpc_port: u16,

    /// HTTP port
    #[arg(long, default_value = "8082", env = "BACKTRACK_HTTP_PORT")]
    http_port: u16,

    /// Prometheus metrics port
    #[arg(long, default_value = "9092", env = "BACKTRACK_METRICS_PORT")]
    metrics_port: u16,

    /// Log level
    #[arg(long, default_value = "info", env = "RUST_LOG")]
    log_level: String,
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    // Parse arguments
    let args = Args::parse();

    // Initialize logging
    tracing_subscriber::registry()
        .with(tracing_subscriber::EnvFilter::new(&args.log_level))
        .with(tracing_subscriber::fmt::layer())
        .init();

    tracing::info!("Starting Backtrack Vector Engine v{}", backtrack_vector::VERSION);

    // Load configuration
    let mut config = if let Some(config_path) = &args.config {
        VectorEngineConfig::from_file(config_path)?
    } else {
        VectorEngineConfig::from_env()
    };

    // Override with CLI args
    if let Some(data_dir) = &args.data_dir {
        config.data_dir = data_dir.into();
    }
    config.server_config.grpc_port = args.grpc_port;
    config.server_config.http_port = args.http_port;
    config.server_config.metrics_port = args.metrics_port;

    tracing::info!("Data directory: {:?}", config.data_dir);
    tracing::info!("gRPC port: {}", config.server_config.grpc_port);
    tracing::info!("HTTP port: {}", config.server_config.http_port);

    // Create engine
    let engine = Arc::new(VectorEngine::new(config.clone()).await?);

    // Start metrics server
    let _metrics_handle = tokio::spawn(async move {
        start_metrics_server(args.metrics_port).await
    });

    // Start HTTP server
    let http_engine = engine.clone();
    let http_port = config.server_config.http_port;
    let http_handle = tokio::spawn(async move {
        let server = HttpServer::new(http_engine, http_port);
        server.serve().await
    });

    // Start gRPC server
    let grpc_engine = engine.clone();
    let grpc_port = config.server_config.grpc_port;
    let grpc_handle = tokio::spawn(async move {
        let server = GrpcServer::new(grpc_engine, grpc_port);
        server.serve().await
    });

    tracing::info!("Vector engine started successfully");

    // Wait for shutdown signal
    tokio::select! {
        _ = tokio::signal::ctrl_c() => {
            tracing::info!("Received shutdown signal");
        }
        result = http_handle => {
            if let Err(e) = result {
                tracing::error!("HTTP server error: {}", e);
            }
        }
        result = grpc_handle => {
            if let Err(e) = result {
                tracing::error!("gRPC server error: {}", e);
            }
        }
    }

    // Flush data before shutdown
    tracing::info!("Flushing data...");
    engine.flush().await?;

    tracing::info!("Shutdown complete");
    Ok(())
}

async fn start_metrics_server(port: u16) -> anyhow::Result<()> {
    use axum::{routing::get, Router};
    use prometheus::{Encoder, TextEncoder};

    let app = Router::new().route("/metrics", get(|| async {
        let encoder = TextEncoder::new();
        let metric_families = prometheus::gather();
        let mut buffer = Vec::new();
        encoder.encode(&metric_families, &mut buffer).unwrap();
        String::from_utf8(buffer).unwrap()
    }));

    let addr = format!("0.0.0.0:{}", port);
    let listener = tokio::net::TcpListener::bind(&addr).await?;
    tracing::info!("Metrics server listening on {}", addr);
    axum::serve(listener, app).await?;

    Ok(())
}
