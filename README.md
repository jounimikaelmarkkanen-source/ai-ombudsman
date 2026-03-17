# AI-Ombudsman

**Citizen AI Transparency Tool for Municipalities**

AI-Ombudsman helps citizens understand when and how artificial intelligence is used in municipal decision-making. It implements key provisions of the [EU AI Act](https://eur-lex.europa.eu/eli/reg/2024/1689/oj) to ensure transparency, accountability, and citizen rights.

> Suomenkielinen kuvaus: [README.fi.md](README.fi.md)

---

## What it does

- **AI System Registry** — Browse all AI systems used by your municipality (Art. 49)
- **Plain Language Explanations** — Understand what AI systems do and how they affect you (Art. 13, 50)
- **Fundamental Rights Impact Assessments** — View FRIA reports for high-risk systems (Art. 27)
- **Complaint Filing** — Report concerns about AI-assisted decisions (Art. 86)
- **Intelligent Routing** — Complaints are automatically directed to the right authority

---

## Why it matters

The EU AI Act (Regulation 2024/1689) entered into force on **1 August 2024**. Full obligations for public sector AI systems take effect on **2 August 2026**. Public sector organizations deploying high-risk AI systems must:

- Register systems in a public database (Art. 49)
- Conduct Fundamental Rights Impact Assessments (Art. 27)
- Ensure transparency toward affected persons (Art. 13)
- Maintain human oversight (Art. 14)
- Enable citizens to receive explanations of AI-influenced decisions (Art. 86)

AI-Ombudsman provides a unified platform for municipalities to meet these obligations while genuinely empowering citizens.

---

## Quick Start

### Development

Requirements: Python 3.11+, Node 18+

```bash
# Clone and enter the project
git clone https://github.com/your-org/ai-ombudsman.git
cd ai-ombudsman

# Copy configuration
cp .env.example .env

# Backend
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
# API available at http://localhost:8000
# Docs at http://localhost:8000/docs

# Frontend (in a new terminal)
cd frontend
npm install
npm run dev
# UI available at http://localhost:5173
```

### Docker

```bash
cp .env.example .env
# Edit .env — set ADMIN_API_KEY at minimum

docker compose up
```

Frontend at http://localhost:3000, backend API at http://localhost:8000.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Browser / Mobile                                            │
│  React 19 + TypeScript + TailwindCSS                         │
│  - AI System Registry    - Complaint Form                    │
│  - FRIA Viewer           - Chat (Art. 86)                    │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP / REST
┌────────────────────────▼────────────────────────────────────┐
│  FastAPI Backend (port 8000)                                  │
│  Python 3.12 + SQLAlchemy (async) + Pydantic v2              │
│  - /api/systems          - /api/complaints                   │
│  - /api/fria             - /api/chat                         │
│  - /api/admin/*          - /health                           │
└──────────┬─────────────────────────┬───────────────────────┘
           │                         │
┌──────────▼──────────┐  ┌──────────▼──────────────────────┐
│  Database            │  │  LLM Provider (pluggable)        │
│  SQLite (dev)        │  │  - template  (no LLM, default)   │
│  PostgreSQL (prod)   │  │  - ollama    (local, private)     │
└──────────────────────┘  │  - openai    (API-compatible)     │
                          └──────────────────────────────────┘
```

- **Frontend**: React 19 + TypeScript + TailwindCSS + Vite
- **Backend**: Python/FastAPI with fully async SQLAlchemy
- **Database**: SQLite (development) / PostgreSQL (production)
- **LLM**: Pluggable — Ollama (local/private), OpenAI-compatible API, or template-based (no LLM required)
- **i18n**: Finnish, English, Swedish (extensible to all EU languages)

---

## Multi-Municipality Support

AI-Ombudsman is designed for multi-tenant deployment from day one. Each municipality:

- Has its own AI system registry with independent access control
- Configures complaint routing rules (which department handles which category)
- Can customize branding, contact information, and support links
- Maintains independent FRIA assessments per system
- Keeps data isolated from other municipalities in shared deployments

See [docs/deployment.md](docs/deployment.md) for multi-tenant configuration.

---

## EU AI Act Compliance Coverage

| Article | Obligation | Implementation |
|---------|-----------|----------------|
| Art. 13 | Transparency | Plain language system descriptions, capability cards |
| Art. 14 | Human oversight | Documented oversight measures per system |
| Art. 27 | FRIA | Structured fundamental rights assessment workflow |
| Art. 49 | Registration | Public AI system registry with status tracking |
| Art. 50 | Notification | Citizens informed when AI is used in decisions |
| Art. 86 | Right to explanation | Chat interface + structured complaint filing |

---

## LLM Configuration

The LLM is used only for the chat/explanation feature (Art. 86). All other functionality works without it.

| Provider | Privacy | Cost | Setup |
|----------|---------|------|-------|
| `template` | Complete (no LLM) | Free | Default, no config needed |
| `ollama` | Full (local) | Free | Run Ollama, set `LLM_BASE_URL` |
| `openai` | Cloud | Pay-per-use | Set `LLM_API_KEY` |

For municipalities handling sensitive data, `ollama` with a local model (e.g., `qwen3:8b`) is recommended.

---

## Adding a Language

1. Create `backend/app/i18n/{lang}.json` with translated strings
2. Create `frontend/src/i18n/{lang}.json` with translated UI strings
3. Add the language code to `SUPPORTED_LANGUAGES` in your `.env`
4. Restart the backend

All EU official languages are supported by this architecture. Contributions of translations are very welcome.

---

## Contributing

Contributions are welcome. Please read [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) before submitting a pull request.

Areas where contributions are especially needed:

- Translations (all EU languages)
- Accessibility improvements
- Additional municipality integrations
- Documentation and example configurations

---

## License

Licensed under the [European Union Public License 1.2](LICENSE) (EUPL-1.2).

EUPL-1.2 is the recommended license for European public sector software. It is compatible with GPL v2/v3, AGPL v3, MPL v2, and other major open-source licenses.

---

## Acknowledgments

Developed as part of the [City of Tampere AI Programme](https://tampere.fi/kaupunki-ja-paatoksenteko/kaupungin-strategia-ja-kehittaminen/tekoaly).

Inspired by and building on the work of:
- [Amsterdam Algorithm Register](https://algoritmeregister.amsterdam.nl/)
- [Helsinki AI Register](https://ai.hel.fi/)
- [EU AI Act implementation guidance from ENISA](https://www.enisa.europa.eu/)

---

## Status

- [x] AI system registry (read + admin)
- [x] Plain language descriptions
- [x] FRIA viewer
- [x] Complaint filing and routing
- [x] Multilingual (fi/en/sv)
- [x] Template-based explanations (no LLM required)
- [x] Docker deployment
- [ ] Ollama chat integration
- [ ] Email notifications
- [ ] OpenAPI client SDK
- [ ] Kubernetes Helm chart
