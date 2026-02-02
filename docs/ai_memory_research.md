# Comprehensive Research: AI Memory Infrastructure Companies

> **Research Date:** February 2026  
> A deep dive into companies, platforms, and technologies building memory layers, long-term context, and persistent memory systems for AI models and agents.

---

## Table of Contents

1. [Memory Layer Platforms](#memory-layer-platforms)
   - [Mem0](#mem0)
   - [Supermemory](#supermemory)
   - [Zep](#zep)
2. [Developer Tools with Memory](#developer-tools-with-memory)
   - [Augment Code](#augment-code)
3. [Consumer Memory Assistants](#consumer-memory-assistants)
   - [Rewind](#rewind)
   - [Heyday](#heyday)
   - [Capacities](#capacities)
4. [Cross-Tool Memory Solutions](#cross-tool-memory-solutions)
   - [OpenMemory](#openmemory)
5. [Agent Analytics](#agent-analytics)
   - [Limy](#limy)
6. [Vector Databases](#vector-databases)
   - [Pinecone](#pinecone)
   - [Chroma](#chroma)
   - [Weaviate](#weaviate)
   - [Qdrant](#qdrant)
   - [Milvus / Zilliz](#milvus--zilliz)
   - [Redis Vector Search](#redis-vector-search)
   - [pgvector](#pgvector)
7. [Productivity Platforms with AI Memory](#productivity-platforms-with-ai-memory)
   - [Notion AI](#notion-ai)
   - [Obsidian](#obsidian)
8. [Research & Academic Projects](#research--academic-projects)
   - [Mamba State Space Models](#mamba-state-space-models)
9. [Market Trends & Analysis](#market-trends--analysis)

---

## Memory Layer Platforms

### Mem0

**Website:** [https://mem0.ai](https://mem0.ai)  
**Founded:** January 2024  
**Headquarters:** San Francisco, CA

#### Overview
Mem0 is building the **"universal memory layer"** for AI applications and agents. The platform addresses the fundamental limitation of LLMs being stateless by providing persistent, personalized memory that goes beyond simple conversation logs.

#### Funding
| Round | Amount | Date | Lead Investor |
|-------|--------|------|---------------|
| Seed | ~$500K | 2024 | Kindred Ventures |
| Series A | $24M | July 9, 2025 | Basis Set Ventures |
| **Total** | **~$24.5M** | | |

**Key Investors:** Peak XV Partners, GitHub Fund, Y Combinator (YC S24)

#### Technical Architecture
- **Hybrid Datastore:** Combines graph, vector, and key-value stores
- **Memory Management:** Built-in decay and conflict resolution mechanisms
- **Data Types Stored:**
  - User preferences and traits
  - Action histories
  - Long-term meaningful memories
  - Session and agent states

#### Key Features
- Easy API integration for LLMs and agents
- Developer-friendly SDK
- Self-improving memory that learns over time
- Production-ready infrastructure

#### CEO
Taranjeet Singh (Co-founder)

---

### Supermemory

**Website:** [https://supermemory.ai](https://supermemory.ai)  
**Founder:** Dhravya Shah  
**Valuation:** $40 million

#### Overview
Supermemory provides an **agent memory engine and API** designed to give AI agents "perfect recall." The platform solves the "forgetting problem" in LLMs by providing scalable long-term and short-term memory infrastructure.

#### Technical Architecture
- **Capacity:** Handles billions of tokens
- **Architecture:** Plug-and-play memory infrastructure compatible with various AI frameworks
- **Universal Memory Layer:** Connects different AI systems (ChatGPT, Claude, Gemini) to share contextual information

#### Key Features
- **Memory Router:** Flexible integration option
- **Automated Context Management:**
  - Automatic memory extraction from conversations
  - User profile building (static facts + dynamic context)
  - Relevant context retrieval for personalization
- **Multi-source Ingestion:** URLs, PDFs, plain text
- **Supermemory MCP:** Integration with other AI tools

#### LongMemEval Benchmark
Supermemory developed **LongMemEval**, a comprehensive benchmark for evaluating long-term memory in chat assistants:

| Capability Tested | Description |
|-------------------|-------------|
| Information Extraction | Pulling relevant data from conversations |
| Multi-session Reasoning | Connecting information across sessions |
| Temporal Reasoning | Understanding time-based relationships |
| Knowledge Updates | Handling changing information |
| Abstention | Knowing when information is insufficient |

**Key Finding:** Commercial chat assistants show 30-60% accuracy drop on sustained interactions. Supermemory claims SOTA results on this benchmark.

---

### Zep

**Website:** [https://www.getzep.com](https://www.getzep.com)  
**Founded:** 2023

#### Overview
Zep is a **context engineering and agent memory platform** built around a temporal knowledge graph architecture. The company coined **"context engineering"** as the systematic assembly of all information needed for LLMs to perform tasks reliably.

#### Technical Architecture
##### Temporal Knowledge Graph
- **Graphiti:** Open-source framework for building temporally-aware knowledge graphs
- **Dual-Timestamp Model:** Records both event time and ingestion time
- **Subgraph Types:**
  - Episodic subgraphs
  - Semantic subgraphs
  - Community subgraphs

##### Performance
- Sub-200ms latency
- Superior performance on DMR (Deep Memory Retrieval) and LongMemEval benchmarks

#### Key Features
- Combines conversations with structured business data
- Tracks how information changes over time
- Supports state-based reasoning and task automation
- Continuous learning from user interactions

#### Use Cases
- ArtPrize (2024): Enhanced personalized AI experiences for art discovery

#### Open Source
Graphiti is available as open-source, enabling broader adoption of temporal knowledge graphs for AI agents.

---

## Developer Tools with Memory

### Augment Code

**Website:** [https://www.augmentcode.com](https://www.augmentcode.com)  
**Stealth Exit:** April 2024

#### Overview
Augment Code builds **AI autonomous coding agents** integrated into IDEs, designed to enhance software development by leveraging collective knowledge from codebases, documentation, and dependencies.

#### Funding
| Round | Amount | Date | Lead Investor |
|-------|--------|------|---------------|
| Series A | $25M | Jan 2024 | - |
| Series B | $227M | Apr 2024 | Sutter Hill Ventures |
| Series B (ext) | Undisclosed | Nov 4, 2024 | Evolution Equity Partners |
| **Total** | **$252M** | | |

**Valuation:** ~$977 million

**Key Investors:** Index Ventures, Innovation Endeavors, Lightspeed Venture Partners, Meritech Capital

#### Key Features
- **Real-time Codebase Index:** Understands entire codebases
- **Agent Memories for IDE:** Persistent context across sessions
- **Memory Review:** Curated memory curation
- **Capabilities:** Chat, code completions, suggested edits

#### Technical Integration
Works with various IDEs and integrates with the Model Context Protocol (MCP), introduced in November 2024, which has become a standard for AI models to interact with external tools and data.

---

## Consumer Memory Assistants

### Rewind

**Website:** [https://rewind.sh](https://rewind.sh)  
**Platform:** macOS (Apple Silicon optimized)

#### Overview
Rewind is a **personal memory assistant** that continuously records your screen, microphone, and system audio, making your digital activity searchable and recallable.

#### Technical Architecture
- **Optimized for:** M1, M2, M3 chips (Apple Silicon accelerators)
- **Storage:** All data stored locally on device
- **Compression:** Advanced techniques (~20-30 GB/month for continuous recording)
- **Privacy:** Data never leaves device unless using LLM partner features

#### Performance
| Metric | Value |
|--------|-------|
| CPU Impact (M2) | ~15% additional usage |
| Storage Efficiency | 20-30 GB/month |
| Recording | Continuous screen + audio |

#### Pricing
| Plan | Price | Features |
|------|-------|----------|
| Free | $0 | Perpetual data access |
| Pro | $19/mo (annual) or $29/mo | Meeting summaries, task automation, Ask Rewind |

#### Key Features
- Bot-free meeting recording
- Searchable digital history
- Meeting summaries
- "Ask Rewind" AI assistant

---

### Heyday

**Website:** [https://heyday.xyz](https://heyday.xyz)  
**Type:** Browser Extension (Chrome)

#### Overview
Heyday is an **AI-powered "second brain"** that automatically saves and resurfaces web content you've encountered, acting like an enhanced browser history with AI capabilities.

#### Key Features
- **Automatic Page Capture:** Archives pages automatically based on reading time
- **Content Resurfacing:**
  - Enhances Google/DuckDuckGo with previously encountered content
  - Highlights keywords with relevant excerpts from past research
- **Knowledge Base Creation:** AI-curated topics from most-read pages
- **Quick Search:** Cmd/Ctrl + period for instant search

#### Integrations
- Notion
- Google Docs
- Dropbox
- Evernote
- Slack
- Gmail
- Zoom

#### Privacy
- All content encrypted
- No data selling or sharing

#### Pricing
- 14-day free trial
- Paid subscription (details on website)

**Last Chrome Update:** June 14, 2024

---

### Capacities

**Website:** [https://capacities.io](https://capacities.io)  
**Approach:** Object-based notes

#### Overview
Capacities is a **note-taking application** that treats every piece of information as a distinct object (books, people, ideas) rather than files in folders. Objects can have custom properties and be interconnected.

#### AI Features (2024)
| Feature | Description | Status |
|---------|-------------|--------|
| AI Chat | Conversations based on notes/blocks | Beta (Believers) |
| AI Property Auto-Fill | Intelligent property population | Available |
| AI Auto-tagging | Suggests and assigns existing tags | Aug 2024 |
| Smarter Context | Chat with multiple notes/calendar | Planned |
| Agentic Chat | Analyze, search, suggest object creation | Planned |
| Media Understanding | Text in images, audio/video transcripts | Planned |

#### Platform Expansion (2024)
- **Mobile App (iOS/Android):** July 2024
- **Tablet App:** September 2024

#### Key Differentiators
- Object-based architecture (vs. file-based)
- Interconnected knowledge objects
- AI assistance across entire note corpus

---

## Cross-Tool Memory Solutions

### OpenMemory

**Website:** [Chrome Web Store](https://chromewebstore.google.com/detail/openmemory/onihkkbipkfeijkadecaafbgagkhglop)  
**Developer:** Mem0 Team

#### Overview
OpenMemory is a **Chrome extension** that provides a local memory layer for browser-based AI assistants, enabling **cross-tool memory** across different LLMs.

#### Supported Platforms
| Platform | Integration Type |
|----------|------------------|
| ChatGPT | Auto-detect + apply |
| Claude | Manual (Ctrl + M or button) |
| Gemini | Auto-detect + apply |
| Perplexity | Auto-detect + apply |
| Grok | Auto-detect + apply |

#### Key Features
- **Universal Memory Layer:** Captures context for reuse across AI tools
- **Local Storage:** All data stored in browser, no external servers
- **Dashboard:** Review, edit, or remove memories
- **Open Source:** Available for free, no usage limits or ads

#### Privacy
All memory data stored locally on user's device; full user control over data.

---

## Agent Analytics

### Limy

**Website:** [https://limy.ai](https://limy.ai)  
**Founded:** 2024 (New York)

#### Overview
Limy provides **agent interaction analytics and prompt attribution**, helping brands understand and optimize their visibility in the "Agentic Web" where AI agents increasingly interact with online content.

#### Funding
| Round | Amount | Date | Lead Investor |
|-------|--------|------|---------------|
| Seed | $10M | Jan 2026 | Flybridge |

**Other Investors:** a16z speedrun, Axiom, Clarim, JRV, AnD, Communitas

#### Core Technology
- **AI Agent Detection:** Identifies and decodes AI agent/bot interactions on websites
- **Prompt Attribution:** Tracks which user prompts triggered agent visits
- **Revenue Attribution:** Links specific prompts to actual revenue

#### Key Metrics
- Several Fortune 100 companies using the platform
- Some customers report up to 10% of revenue attributable to platform insights

---

## Vector Databases

### Pinecone

**Website:** [https://www.pinecone.io](https://www.pinecone.io)  
**Mission:** "Long-term memory for AI"

#### Overview
Pinecone is a **managed vector database** purpose-built for AI applications, enabling AI systems to remember, retrieve, and reason over time.

#### Funding & Valuation
| Round | Amount | Valuation | Date |
|-------|--------|-----------|------|
| Series B | $100M | $750M | Apr 2023 |
| Series C | $100M | $750M | Oct 2025 |

**2025 Development:** Acquisition talks reported with Oracle, IBM, MongoDB, Databricks, Snowflake at **$2B+ valuation**

#### Revenue
| Year | Revenue | YoY Growth |
|------|---------|------------|
| 2023 | $16M | - |
| 2024 | $26.6M | 66.6% |

#### Key Features
| Feature | Description |
|---------|-------------|
| Serverless | Auto-scaling, cloud-native infrastructure |
| Hybrid Search | Sparse + dense embeddings |
| Real-time Indexing | Vectors immediately queryable |
| Log-Structured Indexing | Prioritizes write speed |
| Security | AES-256, HIPAA, GDPR compliant |

#### Integrations
LangChain, LlamaIndex, Cohere, Anyscale, Mistral, Cloudera

#### Leadership Change (Sept 2025)
- **CEO:** Ash Ashutosh (new)
- **Chief Scientist:** Edo Liberty (founder, transitioned)

---

### Chroma

**Website:** [https://www.trychroma.com](https://www.trychroma.com)  
**License:** Apache 2.0 (Open Source)

#### Overview
Chroma is an **AI-native open-source vector database** designed to give AI applications "long-term memory" through efficient embedding storage and retrieval.

#### Funding
- Seed funding raised April 2023

#### Key Features
| Feature | Description |
|---------|-------------|
| Python API | Simple, developer-friendly interface |
| RAG Support | Augments LLM prompts to reduce hallucinations |
| Semantic Search | Query-aware data tiering |
| Multiple Embeddings | Hugging Face, OpenAI supported |
| Framework Integration | LangChain, LlamaIndex |

#### Use Cases
- Retrieval-Augmented Generation (RAG)
- Semantic similarity search
- Content recommendation

#### Deployment
- Local machine (prototyping)
- Cloud environments (production)

**Latest Stable Release:** v1.0.15 (July 2, 2025)

---

### Weaviate

**Website:** [https://www.weaviate.io](https://www.weaviate.io)  
**Type:** Open-source, AI-native vector database

#### Funding
| Round | Amount | Date |
|-------|--------|------|
| Series B | $50M | Apr 2023 |

#### Key Features
| Feature | Description |
|---------|-------------|
| Graph-based Model | Objects interconnected by relationships |
| Hybrid Search | Vector + keyword/filtering |
| Auto Vectorization | OpenAI, Cohere, HuggingFace, Google integrations |
| Multi-modal | Text, images, audio, video |
| Real-time Indexing | Up-to-date information |
| GraphQL API | Near Vector, Near Text, Hybrid, Filtered Search |

#### 2024 Developments
- **July 2024:** AI Workbench + flexible storage tiers announced
- **June 2024:** Graph embeddings webinar highlighting vector + graph synergy

#### Planned Features
| Version | Features | Date |
|---------|----------|------|
| 1.29 | Faster search, improved AI embeddings, enterprise security | Mar 2025 |
| 1.34 | RQ quantization, server-side batching, Contextual AI integration | Nov 2025 |

---

### Qdrant

**Website:** [https://qdrant.tech](https://qdrant.tech)  
**License:** Apache (Open Source)  
**Built with:** Rust

#### Funding
| Round | Amount | Date | Lead Investor |
|-------|--------|------|---------------|
| Series A | $28M | Jan 23, 2024 | Spark Capital |

**Other Investors:** Unusual Ventures, 42CAP

#### Technical Architecture
- **Indexing:** HNSW (Hierarchical Navigable Small World) graphs
- **Performance:** Sub-10ms latency, handles billions of vectors
- **Real-time Updates:** Continuous indexing

#### Key Features
| Feature | Description |
|---------|-------------|
| High-dimensional Data | Efficient similarity search |
| Deep Semantic Understanding | Advanced indexing |
| Self-host or Cloud | Flexible deployment |
| Cloud Partnerships | AWS, Google Cloud, Azure |

---

### Milvus / Zilliz

**Websites:** [https://milvus.io](https://milvus.io) | [https://zilliz.com](https://zilliz.com)  
**License:** Apache 2.0 (Milvus)

#### Overview
**Milvus** is an open-source vector database; **Zilliz Cloud** is the fully managed service built on Milvus. Both support **billion-vector scale** deployments.

#### Funding
| Total Raised | Key Investors |
|--------------|---------------|
| $113M+ | Prosperity 7 (Aramco), Temasek's Pavilion Capital, Hillhouse, 5Y Capital, Yunqi, Trustbridge |

**Largest Deployment:** 100 billion vectors

#### Key Features
| Feature | Description |
|---------|-------------|
| Distributed Architecture | Separates storage and compute |
| Index Types | HNSW, DiskANN, Quantization, Binary |
| GPU Acceleration | Milvus 2.4 with NVIDIA (Mar 2024) |
| AutoIndex | AI-driven indexing optimization |
| Multi-vector Search | Improved recall accuracy |

#### Milvus 2.6 Improvements
- 72% memory reduction
- 50% cost savings (tiered storage)
- 4x faster full-text search
- 100x faster JSON filtering

#### Deployment Options
| Option | Description |
|--------|-------------|
| Milvus Lite | Local development |
| Milvus Standalone | Single server |
| Milvus Distributed | Horizontal scaling |
| Zilliz Cloud SaaS | Fully managed |
| Zilliz Cloud BYOC | Bring Your Own Cloud |

---

### Redis Vector Search

**Website:** [https://redis.io](https://redis.io)

#### Overview
Redis enhanced its vector search capabilities significantly in 2024, positioning **"Redis for AI"** as a unified platform for AI memory, caching, and coordination.

#### 2024 Enhancements
| Feature | Improvement |
|---------|-------------|
| Query Throughput | 16x increase |
| Latency | Single-digit milliseconds (tens of millions of vectors) |
| Redis 8 | Vector search in open-source (Fall 2024) |
| RedisVL Downloads | 10x growth (Dec 2023 → Dec 2024) |

#### Key Features
| Feature | Description |
|---------|-------------|
| Vector Database | High-dimensional embedding storage |
| Semantic Cache | Reduces redundant LLM calls |
| Agent Memory Server | Key memory recall for agents |
| Feature Store | Real-time ML feature serving |
| Hybrid Search | Vector + text/numerical/geo/tags |

#### Algorithms
- FLAT
- HNSW (Hierarchical Navigable Small World)

#### Recognition
**#1 choice for agent memory storage** (2025 Stack Overflow Developer Survey)

#### Redis Copilot
AI assistant for improved chatbot context and accuracy (debuted 2024)

---

### pgvector

**Website:** [https://github.com/pgvector/pgvector](https://github.com/pgvector/pgvector)  
**Type:** PostgreSQL Extension  
**License:** Open Source

#### Overview
pgvector transforms PostgreSQL into a **vector database**, enabling storage, indexing, and querying of high-dimensional vectors alongside relational data.

#### Key Versions (2024)
| Version | Date | Key Features |
|---------|------|--------------|
| v0.7.0 | Apr 2024 | halfvec, sparsevec, bit vectors, SIMD support |
| v0.8.0 | Nov 2024 | Improved filtering, iterative index scans |

#### Vector Types
| Type | Dimensions | Use Case |
|------|------------|----------|
| Standard (4-byte) | - | Default storage |
| halfvec (2-byte) | Up to 4,000 | Memory-efficient |
| sparsevec | Up to 1,000 non-zero | Sparse data |
| bit | Up to 64,000 | Binary vectors |

#### Distance Metrics
L2 (Euclidean), Inner Product, Cosine, L1, Hamming, Jaccard

#### Indexing Algorithms
- IVFFlat (partitioned search)
- HNSW (graph-based ANN)

#### PostgreSQL Benefits
- ACID compliance
- Transactional safety
- Point-in-time recovery
- JOINs with relational data
- Mature ecosystem

---

## Productivity Platforms with AI Memory

### Notion AI

**Website:** [https://www.notion.so](https://www.notion.so)

#### Overview
Notion AI provides **workspace-wide memory and context** that acts like "an attentive colleague who remembers every meeting note."

#### 2024 AI Features
| Feature | Description |
|---------|-------------|
| Content Generation | Drafts, outlines, articles |
| Summarization | Long documents, meeting notes |
| Task Management | Prioritization, to-do lists |
| PDF/Image Analysis | Extract text, answer questions |
| Notion Agent | Multi-step task automation |
| One-click Actions | Summarize, find action items |

#### Memory Architecture
- **Multi-context Architecture:** Retains and utilizes information across entire workspace
- **@-mentions:** Pass specific page context
- **Selective Knowledge Integration:** Specify which pages AI references

#### Integrations
Slack, Google Drive, GitHub for comprehensive context

#### 2024 Platform Updates
30+ enhancements including Notion Calendar, Layout Builder, improved automations

---

### Obsidian

**Website:** [https://obsidian.md](https://obsidian.md)  
**Approach:** Local-first, privacy-focused

#### Overview
Obsidian is a **local knowledge management tool** with an expanding ecosystem of AI plugins for knowledge graph enhancement.

#### Key AI Plugins (2024)
| Plugin | Description |
|--------|-------------|
| InfraNodus AI Graph View | Dynamic knowledge graphs, topic modeling, gap identification |
| CORE | Temporal knowledge graph combining notes + AI conversations |
| Kin | Local-first AI assistant for personal knowledge graphs |

#### AI Capabilities
- Summarization
- Intelligent tagging
- Chatbot interactions
- LLM integration (including local models)
- Entity extraction and linking

#### Key Advantages
- All notes stored locally
- Full data ownership
- Privacy-first architecture
- No cloud dependency

---

## Research & Academic Projects

### Mamba State Space Models

**Developers:** Albert Gu (Carnegie Mellon), Tri Dao (Princeton)  
**Foundation:** Structured State Space Models (S4)

#### Overview
Mamba represents a **significant advancement** in AI architectures, aiming to overcome Transformer limitations for long sequence processing and computational efficiency.

#### Key Innovation: Selectivity
Unlike time-invariant state space models, Mamba dynamically filters and propagates only relevant information along a sequence.

#### Performance
| Metric | Comparison |
|--------|------------|
| Inference Throughput | 5x higher than Transformers |
| Sequence Length Scaling | Linear (vs. quadratic for Transformers) |
| Memory Footprint | Comparable to optimized Transformers |

#### Memory Architecture
- **FlashAttention-like optimization:** Avoids materializing expanded states
- **Recomputation:** Intermediate states recomputed during backprop (not stored)
- **Hardware-aware:** Optimized for modern GPU memory hierarchies

#### Key Publications (2024)
| Paper | Venue |
|-------|-------|
| "Mamba: Linear-Time Sequence Modeling with Selective State Spaces" | arXiv |
| "Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality" | ICML 2024 |

#### Mamba 2
Advanced version discussed in 2024 with further improvements to the selective state space architecture.

---

## Market Trends & Analysis

### AI Venture Funding (2024-2025)

| Year | Global AI VC Investment | % of Total VC |
|------|------------------------|---------------|
| 2024 | $100B+ | 33% |
| 2025 | $202.3B | ~50% |

**YoY Growth (2024→2025):** 75%

### AI Coding Tools Market

| Metric | Value | Date |
|--------|-------|------|
| Combined ARR | $4B+ | Early 2026 |
| $100M+ Rounds in US | 49 companies | 2025 |

### Key Trends

1. **Memory Infrastructure is Critical**
   - Portable memory infrastructure becoming essential for AI agents
   - Managing institutional knowledge is a key differentiator

2. **Model Context Protocol (MCP)**
   - Introduced: November 2024
   - Status by December 2025: Standard for AI-tool interaction
   - Enables intelligent tool chaining

3. **Vector Database Consolidation**
   - Acquisition talks (Pinecone at $2B+)
   - Major tech companies showing interest

4. **Open Source Momentum**
   - Mem0, Zep (Graphiti), Chroma, Milvus all open-source
   - Community-driven development accelerating

5. **Temporal Reasoning**
   - Knowledge graphs with time awareness (Zep, Supermemory)
   - Essential for accurate memory retrieval

---

## Summary Comparison Table

| Company | Type | Funding | Key Differentiator |
|---------|------|---------|-------------------|
| **Mem0** | Memory Layer | $24.5M | Hybrid datastore (graph + vector + KV) |
| **Supermemory** | Memory API | $40M val | LongMemEval benchmark, billion-token scale |
| **Zep** | Context Engine | - | Temporal knowledge graph (Graphiti) |
| **Augment Code** | Dev Tools | $252M | IDE memory for codebases |
| **Rewind** | Personal Memory | - | On-device recording (Apple Silicon) |
| **Pinecone** | Vector DB | $200M+ | Managed, serverless, $2B+ valuation |
| **Chroma** | Vector DB | Seed | Open-source, developer-friendly |
| **Weaviate** | Vector DB | $50M | Semantic graph + vector hybrid |
| **Qdrant** | Vector DB | $28M | Rust-based, high performance |
| **Milvus/Zilliz** | Vector DB | $113M | 100B vector scale |
| **Redis** | Vector DB | - | 16x throughput improvement, agent memory #1 |
| **pgvector** | Vector DB | OSS | PostgreSQL native, ACID compliant |

---

## References

All information sourced through comprehensive web research including:
- Company websites and official documentation
- Press releases and funding announcements
- Technical blogs and research papers
- Industry publications (TechCrunch, SiliconAngle, InfoQ)
- GitHub repositories
- arXiv papers and ICML proceedings

*Last updated: February 2026*
