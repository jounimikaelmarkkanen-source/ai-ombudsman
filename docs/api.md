# API Reference

Base URL: `http://localhost:8000` (development) / `https://your-domain.fi` (production)

Interactive documentation is available at `/docs` (Swagger UI) and `/redoc` (ReDoc) in development. Disable these in production by setting `FASTAPI_DOCS=false`.

---

## Authentication

Public endpoints (citizen-facing) require no authentication.

Admin endpoints require an API key in the `Authorization` header:

```
Authorization: Bearer <ADMIN_API_KEY>
```

---

## Public Endpoints

### Health Check

```
GET /health
```

**Response 200:**
```json
{
  "status": "ok",
  "version": "0.1.0",
  "db": "ok"
}
```

---

### List AI Systems

```
GET /api/systems
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `municipality` | string | Filter by municipality slug (e.g. `tampere`) |
| `risk_level` | string | `minimal`, `limited`, `high`, `unacceptable` |
| `status` | string | `active`, `piloting`, `decommissioned` |
| `lang` | string | Response language: `fi`, `en`, `sv` (default: `fi`) |
| `q` | string | Full-text search in name and description |
| `limit` | int | Max results, default 20, max 100 |
| `offset` | int | Pagination offset, default 0 |

**Response 200:**
```json
{
  "total": 12,
  "offset": 0,
  "limit": 20,
  "items": [
    {
      "id": "urn:tampere:ai:document-routing-2024",
      "municipality": "tampere",
      "name": "Asiakirjojen automaattinen reititys",
      "name_en": "Automatic Document Routing",
      "description": "Luokittelee saapuvat asiakirjat ja ohjaa ne oikealle toimialalle.",
      "risk_level": "limited",
      "status": "active",
      "vendor": "Acme Oy",
      "deployed_at": "2024-03-01",
      "eu_ai_act_articles": ["Art. 13", "Art. 50"],
      "fria_available": false
    }
  ]
}
```

---

### Get AI System Details

```
GET /api/systems/{system_id}
```

**Response 200:**
```json
{
  "id": "urn:tampere:ai:document-routing-2024",
  "municipality": "tampere",
  "municipality_name": "Tampereen kaupunki",
  "name": "Asiakirjojen automaattinen reititys",
  "name_en": "Automatic Document Routing",
  "description": "Luokittelee saapuvat asiakirjat ja ohjaa ne oikealle toimialalle.",
  "purpose": "Nopeuttaa asiakirjakasittelya ja vahentaa manuaalista tyota.",
  "risk_level": "limited",
  "risk_level_justification": "Jarjestelma ei tee sitovia paatoksia; ihminen tarkistaa ennen toimintaa.",
  "status": "active",
  "vendor": "Acme Oy",
  "vendor_contact": "support@acme.fi",
  "deployed_at": "2024-03-01",
  "last_reviewed_at": "2025-01-15",
  "data_sources": ["Saapuvat sahkopostit", "Kuntalaisen lomakkeet"],
  "affected_groups": ["Kuntalaiset", "Henkilosto"],
  "oversight_measures": "Toimialajohtaja tarkistaa luokittelut kuukausittain. Kaikki paatokset kirjataan.",
  "human_contact": "kirjaamo@tampere.fi",
  "eu_ai_act_articles": ["Art. 13", "Art. 50"],
  "fria_available": false,
  "complaint_count": 0
}
```

**Response 404:**
```json
{"detail": "System not found"}
```

---

### Get FRIA Report

```
GET /api/fria/{system_id}
```

Returns the most recent published Fundamental Rights Impact Assessment for a system.

**Response 200:**
```json
{
  "id": "fria-2025-001",
  "system_id": "urn:tampere:ai:social-benefit-scoring",
  "version": 2,
  "published_at": "2025-06-01",
  "assessor": "Tampereen kaupunki / tietohallinto",
  "risk_level": "high",
  "overall_score": 72,
  "eu_ai_act_article": "Art. 27",
  "categories": [
    {
      "name": "Ihmisarvo ja syrjimattomyys",
      "score": 80,
      "findings": "Jarjestelma on testattu sukupuoli- ja ikasyrjinnan varalta.",
      "recommendations": "Lisaa testeja etnisen taustan suhteen."
    }
  ],
  "summary": "Jarjestelma taytta EU AI Actin vaatimukset lahes kaikilta osin...",
  "open_issues": 2,
  "next_review_at": "2026-06-01"
}
```

---

### File a Complaint

```
POST /api/complaints
Content-Type: application/json
```

**Request Body:**
```json
{
  "municipality": "tampere",
  "system_id": "urn:tampere:ai:document-routing-2024",
  "category": "unfair_outcome",
  "description": "Hakemukseni kaytettiin tekoalyn paatoksessa ilman, etta minulle kerrottiin siita.",
  "contact_email": "kuntalainen@esimerkki.fi",
  "contact_name": "Erika Esimerkki",
  "preferred_language": "fi",
  "anonymous": false
}
```

**Complaint Categories:**
- `unfair_outcome` — Paatos tuntuu epaoikeudenmukaiselta
- `no_explanation` — En saanut selitysta (Art. 86)
- `not_informed` — En tiennyt tekoalyn kaytosta (Art. 50)
- `data_issue` — Jarjestelma kayttaa vaaria tietojani
- `other` — Muu asia

**Response 201:**
```json
{
  "id": "cmp-2025-04821",
  "ticket_number": "TAM-2025-04821",
  "status": "received",
  "routed_to": "Tietohallinto / tekoalyasiat",
  "routed_to_email": "ai-complaints@tampere.fi",
  "expected_response_days": 14,
  "reference_articles": ["Art. 86"],
  "created_at": "2025-11-03T09:14:22Z"
}
```

**Response 422:**
```json
{
  "detail": [
    {
      "loc": ["body", "description"],
      "msg": "String should have at most 5000 characters",
      "type": "string_too_long"
    }
  ]
}
```

---

### Get Complaint Status

```
GET /api/complaints/{ticket_number}
```

Citizens can look up their own complaint by ticket number (no auth required — the ticket number acts as a lookup token).

**Response 200:**
```json
{
  "ticket_number": "TAM-2025-04821",
  "status": "in_review",
  "status_label": "Kasittelyssa",
  "routed_to": "Tietohallinto / tekoalyasiat",
  "created_at": "2025-11-03T09:14:22Z",
  "last_updated_at": "2025-11-05T14:00:00Z",
  "expected_response_days": 14,
  "resolution": null
}
```

---

### Chat / Ask for Explanation (Art. 86)

```
POST /api/chat
Content-Type: application/json
```

**Request Body:**
```json
{
  "system_id": "urn:tampere:ai:document-routing-2024",
  "message": "Miten tama jarjestelma vaikuttaa hakemukseeni?",
  "session_id": "sess-abc123",
  "lang": "fi"
}
```

**Response 200:**
```json
{
  "reply": "Asiakirjojen automaattinen reititys luokittelee saapuvat hakemukset...",
  "sources": ["Jarjestelmarekisteri: asiakirjojen-automaattinen-reititys"],
  "session_id": "sess-abc123",
  "provider": "template"
}
```

---

## Admin Endpoints

All admin endpoints require `Authorization: Bearer <ADMIN_API_KEY>`.

### Create AI System

```
POST /api/admin/systems
Authorization: Bearer <key>
Content-Type: application/json
```

**Request Body:**
```json
{
  "municipality": "tampere",
  "name": "Asiakirjojen automaattinen reititys",
  "name_en": "Automatic Document Routing",
  "description": "...",
  "purpose": "...",
  "risk_level": "limited",
  "status": "active",
  "vendor": "Acme Oy",
  "deployed_at": "2024-03-01",
  "data_sources": ["Saapuvat sahkopostit"],
  "affected_groups": ["Kuntalaiset"],
  "oversight_measures": "...",
  "human_contact": "kirjaamo@tampere.fi"
}
```

**Response 201:** Full system object (same as `GET /api/systems/{id}`)

---

### Update AI System

```
PUT /api/admin/systems/{system_id}
Authorization: Bearer <key>
```

Accepts partial updates (same fields as create).

**Response 200:** Updated system object

---

### Create FRIA

```
POST /api/admin/fria
Authorization: Bearer <key>
Content-Type: application/json
```

**Request Body:**
```json
{
  "system_id": "urn:tampere:ai:social-benefit-scoring",
  "assessor": "Tampereen kaupunki / tietohallinto",
  "answers": [
    {
      "category": "Ihmisarvo ja syrjimattomyys",
      "question": "Onko jarjestelmaa testattu syrjinnalta?",
      "answer": "yes",
      "notes": "Testattu sukupuolen ja ian suhteen."
    }
  ],
  "publish": true
}
```

**Response 201:** FRIA report object

---

### List Complaints (Admin)

```
GET /api/admin/complaints
Authorization: Bearer <key>
```

**Query Parameters:** `municipality`, `status`, `category`, `limit`, `offset`

**Response 200:**
```json
{
  "total": 47,
  "items": [
    {
      "id": "cmp-2025-04821",
      "ticket_number": "TAM-2025-04821",
      "municipality": "tampere",
      "system_id": "urn:tampere:ai:document-routing-2024",
      "category": "no_explanation",
      "status": "in_review",
      "created_at": "2025-11-03T09:14:22Z",
      "contact_email": "***@esimerkki.fi"
    }
  ]
}
```

### Resolve Complaint

```
PATCH /api/admin/complaints/{id}/resolve
Authorization: Bearer <key>
Content-Type: application/json
```

```json
{
  "resolution": "closed_with_explanation",
  "notes": "Lahetetty kirjallinen selvitys 2025-11-10."
}
```

---

## Error Responses

All errors follow RFC 9457 (Problem Details):

```json
{
  "detail": "Human-readable error message"
}
```

| Status | Meaning |
|--------|---------|
| 400 | Bad request — invalid input |
| 401 | Missing or invalid API key |
| 403 | Forbidden — insufficient permissions |
| 404 | Resource not found |
| 422 | Validation error — see `detail` array |
| 429 | Rate limit exceeded |
| 500 | Internal server error |

---

## Rate Limiting

Rate limiting is not built into the application. It should be enforced at the reverse proxy (Nginx or a load balancer). Recommended limits:

| Endpoint | Limit |
|----------|-------|
| `POST /api/complaints` | 5 requests per IP per hour |
| `POST /api/chat` | 20 requests per IP per hour |
| `GET /api/systems*` | 100 requests per IP per minute |
| `GET /api/fria/*` | 60 requests per IP per minute |
| Admin endpoints | 30 requests per key per minute |

Example Nginx rate limiting (add to `nginx.conf`):

```nginx
limit_req_zone $binary_remote_addr zone=complaints:10m rate=5r/h;
location /api/complaints {
    limit_req zone=complaints burst=2 nodelay;
    proxy_pass http://backend:8000;
}
```

---

## CORS Configuration

Set `CORS_ORIGINS` in `.env` to the exact origin(s) of your frontend:

```
CORS_ORIGINS=https://ai.tampere.fi,https://www.tampere.fi
```

Wildcards are not supported in production. The backend will reject cross-origin requests from unlisted origins.

---

## Pagination

All list endpoints support `limit` (default 20, max 100) and `offset` parameters and return a `total` field for building pagination UI.

```
GET /api/systems?limit=10&offset=20
```
