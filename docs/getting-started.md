# Getting Started with ODIN

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | ≥ 3.12 | Agent runtime |
| Docker + Compose | Latest | Infrastructure services |
| uv | Latest | Python package manager |
| A Gemini API key | — | LLM backbone for all agents |

---

## 1. Clone and install

```bash
# From /Users/naga/Desktop/sdlc (your project root)
pip install uv
uv pip install -r surfaces/intent-ui/requirements.txt
```

## 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set at minimum:
```
GOOGLE_API_KEY=your_gemini_api_key_here
```

All other defaults (Neo4j, NATS, etcd ports) match the docker-compose setup.

## 3. Start infrastructure

```bash
docker compose up -d
```

This starts:
| Service | URL | Credentials |
|---|---|---|
| Neo4j (SGG) | http://localhost:7474 | neo4j / odin_secret |
| NATS (bus) | nats://localhost:4222 | — |
| NATS Monitor | http://localhost:8222 | — |
| etcd (registry) | http://localhost:2379 | — |
| Gitea (code) | http://localhost:3000 | — |
| Grafana | http://localhost:3001 | admin / odin_secret |

## 4. Launch the Intent Surface

```bash
uvicorn surfaces.intent-ui.main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser.

## 5. Submit your first intent

Type anything in the chat — e.g.:

> *"I want to build a food delivery app where users can browse restaurants, place orders, and track delivery in real time. Checkout should take less than 3 taps."*

Watch the agent pipeline execute:
1. **Harvest Agent** extracts your goals
2. **Ambiguity Resolver** validates them and asks questions if needed
3. **Persona Modeler** synthesizes user personas
4. **Constraint Extractor** extracts NFRs and commits the SGG

The **Semantic Goal Graph** panel on the right updates live.

---

## Verifying the pipeline

```bash
# Check Neo4j for goals written by the Harvest Agent
# Open http://localhost:7474 and run:
MATCH (g:Goal) RETURN g LIMIT 25

# Check NATS for message activity
open http://localhost:8222

# Check agent logs
uvicorn surfaces.intent-ui.main:app --reload --port 8000 --log-level debug
```
