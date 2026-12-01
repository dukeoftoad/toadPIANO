# ADR-002: FastAPI + SQLite Modular Monolith with Relational Edge Tables

- **Status:** Accepted (Phase 0 Baseline)
- **Date:** 2026-12-01
- **Context:** Phases 1–3 need structured operational storage (learners, sessions, MIDI events, analyses, evidence) plus a skill/concept prerequisite graph and versioned content library, while remaining maintainable by a solo developer on a local machine or home server.
- **Options Considered:**
  1. **FastAPI + SQLite (WAL mode) Modular Monolith:** Single-file database, zero external broker/cluster ops, strict Pydantic schemas, Python ecosystem ready for Phases 4–9 ML/AI modules.
  2. **Microservices + PostgreSQL + Neo4j:** High operational overhead before product loops or query complexity justify distributed infrastructure.
- **Decision:** Start with a **FastAPI + SQLite modular monolith** with clean module boundaries (`db/`, `models/`, `modules/`, `routers/`). Represent the Phase 3 skill/concept graph using a normalized `knowledge_relations` edge table.
- **Tradeoffs & Revisiting Triggers:** Revisit migrating to PostgreSQL or a dedicated graph store only if concurrent multi-user load or deep recursive graph queries become a measured bottleneck.
