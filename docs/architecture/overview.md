# Architecture Overview

OSINT-D2 is inspired by Clean Architecture, separating domain logic from I/O adapters. The codebase is organized into three layers.

```mermaid
graph TB
    subgraph CLI["CLI Layer"]
        M["cli/main.py<br/>Typer + Rich"]
        D["cli/doctor.py"]
    end

    subgraph Core["Core (Domain + Services)"]
        Config["config.py<br/>AppSettings (Pydantic)"]
        Models["domain/models.py<br/>PersonEntity, SocialProfile, AnalysisReport"]
        Pipeline["services/identity_pipeline.py<br/>Scan orchestration"]
        Agent["services/agent_engine.py<br/>ReAct reasoning loop"]
        Tools["services/agent_tools.py<br/>9 tool definitions + dispatcher"]
        Trust["services/trust_anchor.py<br/>Tiered identity corroboration"]
        Guard["services/url_guard.py<br/>SSRF protection"]
    end

    subgraph Adapters["Adapters (I/O)"]
        HTTP["http_client.py<br/>httpx + proxy support"]
        VS["vector_store.py<br/>BM25 + stylometry"]
        Scanners["osint_sources/<br/>24 platform scanners"]
        Breach["breach_check.py<br/>HaveIBeenPwned"]
        Avatar["avatar_analyzer.py<br/>Perceptual dHash"]
        Phone["phone_scanner.py<br/>E.164 + carrier lookup"]
        Report["report_exporter.py<br/>PDF/HTML generation"]
        Graph["graph_exporter.py<br/>Entity graphs"]
        Web["web_server.py<br/>FastAPI + WebSocket"]
        Rate["rate_limiter.py<br/>Per-domain throttle"]
    end

    M --> Pipeline
    M --> Agent
    Web --> Pipeline
    Web --> Agent
    Agent --> Tools
    Tools --> Pipeline
    Tools --> VS
    Tools --> Avatar
    Tools --> Phone
    Tools --> Breach
    Tools --> HTTP
    Tools --> Guard
    Pipeline --> Scanners
    Pipeline --> Trust
    Scanners --> HTTP
    HTTP --> Rate

```

---

## Core

The core holds the domain models and orchestration. Most I/O lives in adapters, but the separation isn't strict yet: `core/services` imports adapters directly, and `agent_tools.py` and `resources_loader.py` make HTTP requests.

### Domain Models (`core/domain/models.py`)

Three Pydantic v2 models define the investigation data:

| Model | Purpose |
|-------|---------|
| **`PersonEntity`** | Root aggregate: target identifier + discovered profiles + optional AI analysis |
| **`SocialProfile`** | One profile on one platform: URL, username, network, exists flag, bio, avatar, metadata dict |
| **`AnalysisReport`** | AI-generated analysis: summary, highlights, confidence score, model used, raw payload |

Additional models: `HaveibeenpwnedBreach`, `HaveibeenpwnedProfiles` for breach data.

### Agent Engine (`core/services/agent_engine.py`)

The ReAct reasoning loop. See [Agent Mode](../guides/agent-mode.md) for details.

Key decisions:
- Uses the **OpenAI client** (compatible with DeepSeek, Anthropic, OpenAI, Groq, Ollama, OpenRouter)
- **Canonical URL citation checks**: normalizes trailing slashes and host casing in `evidence_urls` and returns explicit feedback on unobserved URLs to prevent retry loops
- **Forced report fallback**: if the agent exhausts steps, forces `generate_report` with `tool_choice`
- **Profile collection**: every tool result is parsed for `SocialProfile`-like entries and indexed into the vector store
- **Explicit target**: the target identifier is set by the caller (CLI/web), never guessed from the free-text objective

### Trust Anchor Verification (`core/services/trust_anchor.py`)

Tiered identity corroboration (`1.0` anchored, `0.85` verified proofs, `0.75` same-account/outbound links, `0.5` email or name+corroborator, `0.0` unconfirmed). See [Trust Anchor System](trust-anchors.md) and [Public Benchmarks](benchmarks.md).

### URL Guard (`core/services/url_guard.py`)

SSRF protection for the `fetch_url` agent tool. Blocks requests to:
- Private IP ranges (`10.x.x.x`, `172.16.x.x`, `192.168.x.x`)
- Loopback (`127.0.0.1`, `localhost`)
- Link-local (`169.254.x.x`)
- Cloud IMDS endpoints (`169.254.169.254`)

---

## Adapters

### Platform Scanners (`adapters/osint_sources/`)

24 dedicated scanners, each implementing platform-specific extraction:

| Scanner | Method | Extracted data |
|---------|--------|----------------|
| GitHub | REST API + automatic HTML fallback | Name, bio, location, email, repos, blog, X link (5,000 req/h with `GITHUB_TOKEN`, seamless HTML fallback on 403/429) |
| GitLab | Public REST API (`api/v4/users`) | Name, public email, avatar, canonical URL |
| Bluesky | Public AppView XRPC (`getProfile`) | Handle, display name, bio, avatar, followers/posts counts |
| Hacker News | Public Firebase JSON API | Bio, karma, submitted count, creation date, extracted email/websites |
| Docker Hub | Public Users JSON API | Full name, location, company, profile URL, avatar |
| Hugging Face | Public Overview JSON API | Full name, bio, avatar, followers, models/datasets/spaces counts |
| npm | Official Registry JSON API | Package count, top packages, public maintainer email |
| Keybase | Public Lookup JSON API | Name, bio, location, avatar, cryptographic `verified_proofs` (GitHub, X, DNS/web) |
| Dev.to | Structured HTML metadata | Name, bio, location, public email, website, GitHub/X links |
| Reddit | OAuth2 API (`oauth.reddit.com`) | Karma, cake day, bio, recent comments (requires Reddit OAuth credentials) |
| X / Instagram / Facebook | Public HTML + OG tags | Bio, metadata, anti-bot `unverified`/`limited` classification |
| Twitch | Public HTML + SPA filter | Display name, bio, avatar (rejects generic `200 OK` SPA shells) |
| + 10 more | Various | Platform-specific metadata (Telegram, Kaggle, SoundCloud, Dribbble, Behance, Medium, etc.) |

Additionally, **data-driven site lists** (WhatsMyName format) extend coverage to hundreds of additional sites without dedicated scrapers.

### Vector Store (`adapters/vector_store.py`)

Pure-Python in-memory search engine with two capabilities:

1. **Semantic search** (BM25): retrieve previously collected evidence by concept
2. **Stylometric correlation**: compare writing styles using character n-gram cosine similarity

Technical details:
- **No heavy deps**: no numpy, scipy, or ML frameworks. Sparse dicts + math only.
- **Trilingual stemming**: light suffix stripping for Spanish, English, Portuguese
- **Accent folding**: Unicode NFD normalization strips diacritics
- **BM25 parameters**: `k1=1.5` (term frequency saturation), `b=0.75` (document length normalization)
- **Stylometry guard**: minimum 40 characters to prevent false certainty from short texts

### Rate Limiter (`adapters/rate_limiter.py`)

Responsible scanning with per-domain throttling:

| Setting | Default | Env Var |
|---------|---------|---------|
| Delay between requests | 200ms | `OSINT_D2_REQUEST_DELAY_MS` |
| Jitter | ±100ms | `OSINT_D2_REQUEST_JITTER_MS` |
| Per-domain concurrency | 3 | `OSINT_D2_PER_DOMAIN_CONCURRENCY` |
| Retry attempts (429/503) | 3 | `OSINT_D2_RETRY_MAX_ATTEMPTS` |
| Global concurrency | 30 | `OSINT_D2_SITES_MAX_CONCURRENCY` |

Exponential backoff with jitter on 429/503 responses.

### Report Exporter (`adapters/report_exporter.py`)

Generates editorial UNSEEN / ARCTIC dossiers with:
- Identity card with avatar, classification level, and evidence tags
- 6D cognitive profile sections
- Entity relationship graph
- Risk/confidence matrix
- Full evidence appendix

The CLI renders **Jinja2 HTML → WeasyPrint → PDF**, and saves the HTML if WeasyPrint fails. The dashboard renders the same HTML with **Playwright** (headless Chromium), adding the graph page.

### Avatar Analyzer (`adapters/avatar_analyzer.py`)

Perceptual image comparison using **difference hash (dHash)**:
1. Resize to 9x8 grayscale
2. Compare adjacent pixels to generate 64-bit hash
3. Hamming distance between hashes = dissimilarity

Robust to JPEG compression, resizing, and minor color adjustments. Used by the agent's `compare_avatars` tool.

### HTTP Client (`adapters/http_client.py`)

Centralized `httpx.AsyncClient` factory with:
- Configurable proxy support (ScrapingAnt residential/datacenter)
- Custom User-Agent
- Timeout management
- HTML metadata extraction (title, description, social links, emails in page)

---

## Configuration (`core/config.py`)

All configuration via `pydantic-settings` with the `OSINT_D2_` prefix:

- **Resolution order**: env vars → user `~/.config/osint-d2/.env` → project `.env`
- **Cross-platform**: Windows (`%APPDATA%`), macOS (`~/Library/Application Support`), Linux (`~/.config`)
- **Typed validation**: Pydantic enforces types, ranges, and constraints at startup
