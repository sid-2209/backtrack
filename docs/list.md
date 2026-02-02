# Companies Building Memory for AI Models / Agents

## Overview
A curated list of companies, projects, and infrastructure providers working on **memory layers, long-term context, and persistent memory systems for AI models and agents**.

---

## Company Comparison Table

| Company / Project | Website | What they build (memory role) | Key features / differentiation | Funding / customers / status (public) | Sources |
|------------------|---------|-------------------------------|---------------------------------|--------------------------------------|---------|
| **Mem0** | https://mem0.ai | Memory **layer** / “universal memory” for AI apps and agents | Hybrid datastore (graph + vector + KV), memory management (decay, conflict resolution), easy API integration for LLMs/agents | YC, raised ~$24M (Seed / A) — used by developer ecosystem / enterprise customers | [Mem0][1] |
| **Supermemory** | https://supermemory.ai | Memory **API** / agent memory engine (state-of-the-art memory architecture) | Ingest/analyze/link/infer memories, low-latency memory API, research benchmarks (LongMemEval) | Active startup, case studies (Scira, Montra, others); public research & blog | [Supermemory][2] |
| **Zep** | https://www.getzep.com | Context engineering / agent memory platform (temporal KG) | Temporal knowledge graph, entity types, assembled context pipelines, sub-200ms latency | Open source repo + company product; positions as Mem0 alternative | [Zep][3] |
| **Augment Code (Augment)** | https://www.augmentcode.com | Developer/IDE agents with **memory** for codebases | Real-time codebase index, agent memories for IDE, Memory Review (curation) — engineering-focused | Enterprise traction; significant funding and press | [Augment Code][4] |
| **Rewind** | https://rewind.sh | Personal / device **memory assistant** | On-device recording & search, meeting summaries, Ask Rewind | Consumer app; macOS / Apple Silicon focus | [Rewind][5] |
| **Heyday** | https://heyday.xyz | Consumer “AI second brain” / saved-content memory | Automatic page capture, search, LLM summarization | Consumer product / second-brain positioning | [Medium][6] |
| **Capacities** | https://capacities.io | Note-based knowledge platform with AI memory | Object-based notes, AI assistant across notes, persistent objects | Power-user / consumer product | [Capacities][7] |
| **OpenMemory (extension)** | Chrome extension / Mem0 integrations | Cross-tool memory capture & sync | Shared memory across ChatGPT, Claude, Gemini, Perplexity | User-installed extension | [Chrome Web Store][8] |
| **Limy** | https://limy.ai | Agent interaction analytics (memory-adjacent) | Tracks AI agent visits & prompt attribution | ~$10M raised; agent-centric analytics | [Limy][9] |
| **Augment AI (other products)** | (see Augment Code) | Agents maintaining memory across dev workflows | Context engines, curated memory, IDE agents | Enterprise usage | [Augment Code][4] |
| **Open-source projects** | GitHub (Mem0, Zep, etc.) | Open-source memory layers | Reference implementations & community code | Active OSS communities | [GitHub][10] |
| **Pinecone** | https://www.pinecone.io | Vector DB used as memory backend | Highly scalable managed vector search | Commercial, widely adopted | [DataCamp][11] |
| **Chroma** | https://www.trychroma.com | Open-source / hosted embedding DB | Lightweight embeddings + retrieval | Popular in dev workflows | [DataCamp][11] |
| **Weaviate** | https://www.semi.technology | Vector DB + semantic graph | Hybrid vector + metadata + modules | OSS + managed; enterprise users | [DataCamp][11] |
| **Qdrant** | https://qdrant.tech | Real-time vector DB | High-performance similarity search | OSS + hosted | [DataCamp][11] |
| **Milvus / Zilliz** | https://milvus.io / https://zilliz.com | High-scale vector engine | Designed for billions of vectors | OSS + commercial | [DataCamp][11] |
| **Redis (Vector / RedisAI)** | https://redis.io | In-memory vector search & model serving | Ultra-low-latency vector ops | Enterprise & OSS | [Medium][12] |
| **pgvector** | https://github.com/pgvector/pgvector | Vector storage inside PostgreSQL | Native Postgres transactions + indexing | OSS; popular for smaller stacks | [DataCamp][11] |
| **Notion / Notion AI** | https://www.notion.so | Workspace with memory-like AI features | Saved context, AI summarization | Massive user base | [Product Hunt][13] |
| **Obsidian (plugins / AI)** | https://obsidian.md | Local knowledge graph + AI plugins | Local-first persistent memory | Privacy-focused power users | Industry knowledge |
| **Limn / research projects** | Various (arXiv / startups) | Memory-centric model architectures | Mamba, TRM, compressive memory | Academic & early industrial | [TIME][14] |

---

## References

[1]: https://mem0.ai/?utm_source=chatgpt.com "Mem0 – The Memory Layer for your AI Apps"  
[2]: https://supermemory.ai/?utm_source=chatgpt.com "Supermemory — Universal Memory API for AI apps"  
[3]: https://www.getzep.com/?utm_source=chatgpt.com "Zep – Context Engineering & Agent Memory Platform"  
[4]: https://www.augmentcode.com/?utm_source=chatgpt.com "Augment Code – The Software Agent Company"  
[5]: https://rewind.sh/?utm_source=chatgpt.com "Rewind"  
[6]: https://medium.com/my-learning-journal/heyday-an-ai-powered-second-brain-5e78ecafadbc?utm_source=chatgpt.com  
[7]: https://capacities.io/?utm_source=chatgpt.com  
[8]: https://chromewebstore.google.com/detail/openmemory/onihkkbipkfeijkadecaafbgagkhglop  
[9]: https://www.limy.ai/?utm_source=chatgpt.com  
[10]: https://github.com/mem0ai/mem0?utm_source=chatgpt.com  
[11]: https://www.datacamp.com/blog/the-top-5-vector-databases?utm_source=chatgpt.com  
[12]: https://mehmetozkaya.medium.com/exploring-vector-databases-pinecone-chroma-weaviate-qdrant-milvus-pgvector-and-redis-f0618fe9e92d  
[13]: https://www.producthunt.com/products/supermemory/alternatives  
[14]: https://time.com/7012853/albert-gu/
