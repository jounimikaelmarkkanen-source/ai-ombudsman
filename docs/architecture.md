# Architecture

## System Overview

AI-Ombudsman follows a straightforward two-tier web architecture: a React single-page application communicates with a Python/FastAPI backend over a REST API. The backend handles all business logic, persistence, and LLM integration.

```
┌──────────────────────────────────────────────────────────────────┐
│  CLIENT (Browser)                                                 │
│                                                                   │
│  React 19 + TypeScript + TailwindCSS                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│  │ Registry │ │  FRIA    │ │Complaint │ │  Chat    │            │
│  │ Browser  │ │ Viewer   │ │  Form    │ │ (Art.86) │            │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘            │
└─────────────────────────┬────────────────────────────────────────┘
                          │ HTTPS / REST JSON
                          │
┌─────────────────────────▼────────────────────────────────────────┐
│  BACKEND (FastAPI, port 8000)                                     │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  API Layer (routers/)                                        │ │
│  │  /api/systems   /api/fria   /api/complaints   /api/chat     │ │
│  │  /api/admin/*   /health     /docs (OpenAPI)                 │ │
│  └──────────────────────────┬──────────────────────────────────┘ │
│                             │                                     │
│  ┌──────────────────────────▼──────────────────────────────────┐ │
│  │  Service Layer (services/)                                   │ │
│  │  SystemService  FriaService  ComplaintService  LLMService   │ │
│  └──────┬──────────────────────────────────────┬───────────────┘ │
│         │                                      │                 │
│  ┌──────▼──────────────────┐  ┌───────────────▼───────────────┐ │
│  │  Database Layer          │  │  LLM Provider (pluggable)     │ │
│  │  SQLAlchemy async ORM    │  │  LLMProvider (abstract)       │ │
│  │  SQLite / PostgreSQL     │  │  TemplateLLM / OllamaLLM /    │ │
│  └─────────────────────────┘  │  OpenAILLM                    │ │
│                                └───────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

---

## Components

### Frontend

| Component | Description |
|-----------|-------------|
| `src/pages/Registry.tsx` | Public list of all AI systems with search and filter |
| `src/pages/SystemDetail.tsx` | Single system view with plain-language explanation |
| `src/pages/FriaViewer.tsx` | FRIA report display for high-risk systems |
| `src/pages/ComplaintForm.tsx` | Structured complaint filing (Art. 86) |
| `src/pages/Chat.tsx` | Conversational AI explanation interface |
| `src/pages/Admin.tsx` | Municipality admin: manage systems, FRIA, routing |
| `src/i18n/` | Translation files (fi, en, sv) |

### Backend

| Module | Description |
|--------|-------------|
| `app/main.py` | FastAPI application setup, CORS, lifespan |
| `app/routers/` | API route handlers |
| `app/models/` | SQLAlchemy ORM models |
| `app/schemas/` | Pydantic v2 request/response schemas |
| `app/services/` | Business logic, LLM integration |
| `app/i18n/` | Server-side translation strings |
| `app/db.py` | Database session management |
| `app/config.py` | Configuration from environment variables |

---

## Data Flow

### Citizen Views AI Registry

```
Browser → GET /api/systems
        ← 200 [{id, name, description, risk_level, status, ...}]
Browser → GET /api/systems/{id}
        ← 200 {full details, fria_summary, oversight_measures, ...}
```

### Citizen Files a Complaint

```
Browser → POST /api/complaints
          {municipality_id, system_id, description, contact_email}
        ← 201 {id, ticket_number, routed_to, expected_response_days}

Backend → ComplaintService.route()
        → Looks up routing rules for municipality + complaint category
        → Assigns responsible department
        → (Optional) Sends email notification to department
```

### Citizen Requests Explanation (Art. 86)

```
Browser → POST /api/chat
          {system_id, message, session_id}
        ← 200 {reply, sources}

Backend → LLMService.explain()
        → Loads system record from database
        → Constructs prompt with system facts + citizen question
        → Calls LLM provider (template / ollama / openai)
        ← Returns grounded explanation
```

### Admin Creates FRIA

```
Admin UI → POST /api/admin/fria
           Authorization: Bearer {admin_api_key}
           {system_id, assessor, answers: [...]}
         ← 201 {id, score, risk_level, findings, recommendations}
```

---

## Security Considerations

### Authentication

The admin API is protected with a static API key (`ADMIN_API_KEY`). For production deployments with multiple administrators, replace this with a proper identity provider (OAuth2/OIDC) — the service layer is designed to be frontend-agnostic for this reason.

Citizens do not authenticate; the public registry and complaint form are intentionally open.

### Data Minimization

Complaints store only what is needed for routing and resolution. Contact details are stored encrypted at rest (PostgreSQL `pgcrypto` or SQLite encrypted column). Citizens may file anonymous complaints when the municipality configuration permits it.

### LLM Data Handling

The LLM service only receives:
- The contents of the AI system record (already public)
- The citizen's question

It never receives complaint text, contact details, or any personal data. If data privacy is paramount, use `LLM_PROVIDER=template` or `LLM_PROVIDER=ollama` with a locally hosted model.

### Input Sanitization

All citizen inputs are validated through Pydantic schemas with explicit field constraints (max lengths, allowed characters). SQL injection is prevented by the ORM. The LLM prompt is constructed server-side — citizen input is inserted only into a clearly delimited field.

### CORS

Configure `CORS_ORIGINS` to the exact origins of your frontend deployment. Avoid wildcards in production.

---

## Deployment Options

### Option 1: Single Server (Recommended for small municipalities)

```
Internet → Nginx (443) → Frontend static files
                       → /api/* proxy to FastAPI (127.0.0.1:8000)
```

- Nginx serves the built React app as static files
- FastAPI runs as a systemd service
- SQLite is sufficient for up to ~10,000 complaints/year
- Let's Encrypt for TLS

See [deployment.md](deployment.md) for step-by-step instructions.

### Option 2: Docker Compose (Recommended for easy setup)

```
Internet → Nginx (frontend container, port 3000)
                → /api/* → backend container (port 8000)
                → SQLite volume or external PostgreSQL
```

`docker compose up` starts everything. See [deployment.md](deployment.md).

### Option 3: Kubernetes (For regional/national deployments)

A Helm chart is planned for multi-municipality shared deployments (e.g., a regional AI transparency platform). Contributions welcome.

Key considerations for Kubernetes:
- Use PostgreSQL (not SQLite) with a connection pool
- Store admin API keys in a Kubernetes Secret or a secrets manager
- Set `CORS_ORIGINS` to the exact ingress hostname
- Run multiple backend replicas behind a load balancer (the app is stateless)

---

## LLM Provider Trade-offs

| Provider | Privacy | Latency | Cost | Quality |
|----------|---------|---------|------|---------|
| `template` | Complete | Instant | Free | Deterministic, no hallucinations |
| `ollama` (qwen3:8b) | Full (local) | 2-10s | Free (hardware) | Good for Finnish |
| `ollama` (qwen3:32b) | Full (local) | 5-30s | Free (hardware) | Excellent |
| `openai` (gpt-4o-mini) | Cloud | 1-3s | ~€0.001/reply | Excellent |

For municipalities processing citizen data under GDPR, **local Ollama** is the recommended production choice. The `template` provider is suitable for deployments where municipalities want to guarantee no LLM hallucinations — explanations are then generated from structured templates filled with database fields.

---

## Internationalization Architecture

Translations live in two places:

- `backend/app/i18n/{lang}.json` — system categories, risk levels, status labels, email templates
- `frontend/src/i18n/{lang}.json` — UI strings, headings, form labels, error messages

The frontend detects language from the browser `Accept-Language` header and allows the user to override. The backend accepts a `?lang=` query parameter to return localized field values.

All database content (system names, descriptions, FRIA findings) is stored in the default language. For multi-language content, the data model includes optional `_fi`, `_en`, `_sv` suffix columns for each localizable field.
