# Contributing to AI-Ombudsman

Thank you for your interest in contributing. AI-Ombudsman is a civic tool for EU AI Act compliance, and contributions from municipalities, developers, translators, and policy experts are all valuable.

---

## Reporting Issues

Use [GitHub Issues](https://github.com/your-org/ai-ombudsman/issues) to report bugs or request features.

When reporting a bug, please include:
- Your environment (OS, Python version, browser)
- Steps to reproduce
- Expected vs. actual behavior
- Relevant log output

For security vulnerabilities, do **not** open a public issue. See [Security](#security) below.

---

## Development Setup

### Requirements

- Python 3.11 or newer
- Node.js 18 or newer
- Git

### Steps

```bash
# Fork the repository on GitHub, then:
git clone https://github.com/YOUR_USERNAME/ai-ombudsman.git
cd ai-ombudsman

# Create a feature branch
git checkout -b feature/my-improvement

# Backend
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# Frontend
cd ../frontend
npm install
```

### Running in development

```bash
# Terminal 1 — backend with hot reload
cd backend
source .venv/bin/activate
cp ../.env.example ../.env
uvicorn app.main:app --reload

# Terminal 2 — frontend with hot reload
cd frontend
npm run dev
```

### Running tests

```bash
# Backend
cd backend
pytest

# Frontend
cd frontend
npm test
```

---

## Code Style

### Python

The backend uses [Ruff](https://docs.astral.sh/ruff/) for linting and formatting and [isort](https://pycfg.readthedocs.io/en/stable/isort/) for import ordering. These run automatically as pre-commit hooks.

```bash
pip install pre-commit
pre-commit install
```

Manual check:

```bash
ruff check .
ruff format .
```

Style conventions (from `python-style.md`):

- Type hints on all functions: `def func(name: str) -> bool:`
- Google-style docstrings in English
- `pathlib.Path` over `os.path`
- f-strings for string formatting
- Specific exceptions, not bare `except Exception`
- `snake_case` for functions and variables, `PascalCase` for classes

### TypeScript / React

The frontend uses [ESLint](https://eslint.org/) and [Prettier](https://prettier.io/).

```bash
npm run lint
npm run format
```

Style conventions:

- Functional components with hooks, no class components
- Explicit TypeScript types — avoid `any`
- One component per file
- Props interfaces named `<ComponentName>Props`
- Test files colocated: `Component.test.tsx`

---

## Pull Request Process

1. **Open an issue first** for significant changes. This avoids wasted effort if the direction isn't right.

2. **Small, focused PRs** are much easier to review than large ones. Aim for a single logical change per PR.

3. **Write tests** for new functionality. Backend: pytest. Frontend: Vitest + React Testing Library.

4. **Update documentation** if your change affects behavior visible to users or deployers.

5. Fill in the PR template — describe *why* the change is needed, not just *what* it does.

6. All CI checks must pass before merge.

7. At least one maintainer review is required.

---

## Translation Guidelines

AI-Ombudsman supports Finnish, English, and Swedish out of the box. All EU official languages are welcome additions.

### Adding a translation

1. Copy `frontend/src/i18n/en.json` to `frontend/src/i18n/{lang}.json`
2. Translate all values (not the keys)
3. Copy `backend/app/i18n/en.json` to `backend/app/i18n/{lang}.json`
4. Translate all values
5. Add the language code to the `SUPPORTED_LANGUAGES` entry in `.env.example`
6. Open a PR with the title `i18n: Add {Language} translation`

### Translation quality

- Use plain, accessible language — these texts will be read by citizens who may be unfamiliar with AI terminology
- Prefer established official terminology (e.g., Finnish: "perusoikeusvaikutusten arviointi" not "FRIA")
- If translating EU AI Act article references, keep the article numbers identical (`Art. 27`, `Art. 49`, etc.)
- For Swedish, use both Finland-Swedish and Sweden-Swedish variants where they differ significantly

---

## Adding a New Municipality

AI-Ombudsman is multi-tenant by design. To add a municipality to an existing deployment:

1. Create the municipality record via the admin API:

```bash
curl -X POST http://localhost:8000/api/admin/municipalities \
  -H "Authorization: Bearer $ADMIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "slug": "jyvaskyla",
    "name": "Jyvaskylan kaupunki",
    "name_en": "City of Jyvaskyla",
    "country": "FI",
    "contact_email": "ai@jyvaskyla.fi",
    "website": "https://www.jyvaskyla.fi"
  }'
```

2. Set the municipality-specific admin API key:

```bash
curl -X POST http://localhost:8000/api/admin/municipalities/jyvaskyla/apikey \
  -H "Authorization: Bearer $ADMIN_API_KEY"
```

3. The municipality can then use their own API key to manage their systems independently.

For a self-hosted deployment per municipality, use separate `.env` files with separate `DATABASE_URL` values.

---

## Security

### Reporting vulnerabilities

Please report security issues by email to [security@your-org.fi](mailto:security@your-org.fi) rather than opening a public GitHub issue. Include:

- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Any suggested fix (optional)

We aim to acknowledge reports within 2 business days and provide a fix within 14 days for critical issues.

### Scope

In scope for security reports:
- SQL injection or authentication bypass
- XSS in the frontend
- LLM prompt injection via citizen input
- Information disclosure (complaints visible to wrong municipality)

Out of scope:
- Rate limiting (handled by reverse proxy)
- Denial of service attacks

---

## Governance

AI-Ombudsman is maintained by the City of Tampere AI Programme. Major decisions (new features, architectural changes, license changes) are discussed openly in GitHub Issues before implementation.

We aim to follow the [publiccode.yml](https://yml.publiccode.tools/) standard for public sector software.
