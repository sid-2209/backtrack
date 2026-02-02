-- Backtrack PostgreSQL Initialization
-- Creates schema with pgvector support

-- Enable extensions
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Memories table (base table - created first)
CREATE TABLE IF NOT EXISTS memories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(255) NOT NULL,
    
    -- Content
    content TEXT,
    visual_content_url TEXT,
    
    -- VLM-native fields
    has_scene_graph BOOLEAN DEFAULT FALSE,
    has_attention_map BOOLEAN DEFAULT FALSE,
    resolution_levels JSONB,  -- {"thumbnail": "url", "medium": "url", "full": "url"}
    
    -- Metadata
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    
    -- Audit
    created_by VARCHAR(255),
    access_count INTEGER DEFAULT 0,
    last_accessed_at TIMESTAMPTZ
);

-- Videos table (created before video_frames)
CREATE TABLE IF NOT EXISTS videos (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    memory_id UUID NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(255) NOT NULL,
    
    -- Video metadata
    duration_ms BIGINT NOT NULL,
    fps FLOAT NOT NULL,
    width INTEGER,
    height INTEGER,
    
    -- Storage
    video_url TEXT NOT NULL,
    
    -- Processing status
    processing_status VARCHAR(50) DEFAULT 'pending',
    keyframe_count INTEGER,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_memory FOREIGN KEY (memory_id) REFERENCES memories(id) ON DELETE CASCADE
);

-- Embeddings table (multimodal)
CREATE TABLE IF NOT EXISTS embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    memory_id UUID NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(255) NOT NULL,
    
    -- Embedding types
    scene_embedding vector(1152),      -- SigLIP 2 scene-level
    composition_embedding vector(512),  -- Custom scene composition
    text_embedding vector(1152),        -- Text description
    
    -- Metadata
    embedding_model VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- Indexes for filtering
    CONSTRAINT fk_memory_embed FOREIGN KEY (memory_id) REFERENCES memories(id) ON DELETE CASCADE
);

-- Object embeddings (per-object in scene)
CREATE TABLE IF NOT EXISTS object_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    memory_id UUID NOT NULL,
    
    -- Object info
    label VARCHAR(255) NOT NULL,
    bbox JSONB NOT NULL,  -- {"x": 0, "y": 0, "width": 100, "height": 100}
    confidence FLOAT NOT NULL,
    
    -- Embedding
    embedding vector(1152),
    
    -- Attributes
    attributes JSONB,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_memory_obj FOREIGN KEY (memory_id) REFERENCES memories(id) ON DELETE CASCADE
);

-- Attention maps
CREATE TABLE IF NOT EXISTS attention_maps (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    memory_id UUID NOT NULL,
    
    -- VLM info
    vlm_model VARCHAR(100) NOT NULL,  -- gpt-4-vision, claude-3-opus, etc.
    
    -- Attention data
    heatmap_url TEXT NOT NULL,
    attention_embedding vector(256),
    saliency_regions JSONB,  -- [{"bbox": {...}, "score": 0.9}, ...]
    
    -- Context
    task_context TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_memory_attn FOREIGN KEY (memory_id) REFERENCES memories(id) ON DELETE CASCADE
);

-- Video frames
CREATE TABLE IF NOT EXISTS video_frames (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    video_id UUID NOT NULL,
    
    -- Frame info
    frame_number INTEGER NOT NULL,
    timestamp_ms BIGINT NOT NULL,
    is_keyframe BOOLEAN DEFAULT FALSE,
    
    -- Embeddings
    frame_embedding vector(1152),
    
    -- Scene change info
    scene_change_score FLOAT,
    
    -- URLs
    frame_url TEXT NOT NULL,
    thumbnail_url TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_video FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
);

-- Indexes
CREATE INDEX idx_embeddings_user ON embeddings(user_id);
CREATE INDEX idx_embeddings_tenant ON embeddings(tenant_id);
CREATE INDEX idx_memories_user ON memories(user_id);
CREATE INDEX idx_memories_tenant ON memories(tenant_id);
CREATE INDEX idx_memories_created ON memories(created_at);
CREATE INDEX idx_object_embeddings_memory ON object_embeddings(memory_id);
CREATE INDEX idx_attention_maps_memory ON attention_maps(memory_id);
CREATE INDEX idx_video_frames_video ON video_frames(video_id);

-- Vector indexes (HNSW)
CREATE INDEX idx_scene_embedding_hnsw ON embeddings 
    USING hnsw (scene_embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE INDEX idx_object_embedding_hnsw ON object_embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE INDEX idx_attention_embedding_hnsw ON attention_maps
    USING hnsw (attention_embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE INDEX idx_frame_embedding_hnsw ON video_frames
    USING hnsw (frame_embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
