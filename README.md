<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/assets/readme-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="brand/assets/readme-light.svg">
  <img src="brand/assets/readme-light.svg" alt="OSINT-D2 — Discover the unseen" width="100%">
</picture>

<p align="center">
  <strong>Open-source intelligence toolkit</strong> — investigate public identity data, separate candidate matches from namesakes, and document verifiable evidence.
</p>

<p align="center">
  <a href="https://github.com/Doble-2/osint-d2/actions/workflows/ci.yml"><img src="https://github.com/Doble-2/osint-d2/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/Doble-2/osint-d2/releases"><img src="https://img.shields.io/github/v/release/Doble-2/osint-d2?color=245B7A" alt="Latest release" /></a>
  <a href="https://osint-d2.angelcalderon.dev"><img src="https://img.shields.io/badge/Docs-osint--d2.angelcalderon.dev-245B7A" alt="Documentation" /></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-253745" alt="Python 3.11+" />
  <a href="https://github.com/Doble-2/osint-d2/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-253745" alt="MIT license" /></a>
</p>

> [!IMPORTANT]
> **Use OSINT-D2 only for lawful, authorized investigations.** Privacy law can apply even to public data, automated hits can be false positives, and AI features send identifiers and evidence to the configured model endpoint. Even with local **Ollama**, scans contact public sources. See [data flows](docs/legal/data-flows.md). Read [Security & Responsible Use](https://osint-d2.angelcalderon.dev/guides/security/) first.

OSINT-D2 is a command-line tool and local web dashboard for security researchers, journalists, and OSINT analysts. Provide a username, email address, or phone number, and it checks public sources, separates likely matches from namesakes, and generates structured reports in English, Spanish, Portuguese, Arabic, and Russian.

## Quick start

Direct scans need no API key. Agent mode and AI synthesis need an LLM provider key, or a local **Ollama** instance.

Try a fictional case with `osint-d2 serve` and **Explore a sample case**. The demo needs no credentials and makes no external queries. See the [attribution & public benchmarks](docs/architecture/trust-anchors.md#offline-public-benchmarks) for known limits and 50-subject evaluation telemetry.

### pipx

Requires Python 3.11+ and [pipx](https://pipx.pypa.io/).

```bash
pipx install git+https://github.com/Doble-2/osint-d2.git
osint-d2 scan johndoe
```

Run `osint-d2 doctor run` to check optional dependencies (Pango for CLI PDFs, Chromium for dashboard PDFs and graph PNGs), and `osint-d2 serve` to open the local dashboard.

### Docker

```bash
curl -fsSLO https://raw.githubusercontent.com/Doble-2/osint-d2/main/scripts/install-docker.sh
sh install-docker.sh
```

This creates an `osint-d2` folder with `docker-compose.yml` and a `.env` file, binding the dashboard to `127.0.0.1:8000` with persistent report storage. Run CLI commands inside the container via:

```bash
docker compose exec osint-d2 osint-d2 scan johndoe
```

### Poetry (development)

```bash
git clone https://github.com/Doble-2/osint-d2.git && cd osint-d2
poetry install
poetry run playwright install chromium
cp .env.example .env     # Configure your AI provider
poetry run osint-d2 doctor run
poetry run osint-d2 serve
```

### Prebuilt binaries

Download builds from [Releases](https://github.com/Doble-2/osint-d2/releases). Binaries are unsigned; see the [installation guide](https://osint-d2.angelcalderon.dev/getting-started/installation/#standalone-binaries) for OS security prompts and optional PDF dependencies.

> [!WARNING]
> **Local-only dashboard:** OSINT-D2 does not operate a hosted service. The web dashboard has no authentication by design and binds to `127.0.0.1` by default. Do not expose it to untrusted networks or the public internet.

## Output & workspace preview

<p align="center">
  <img src="docs/assets/demo-preview.gif" alt="OSINT-D2 UNSEEN/ARCTIC landing, sample PDF stack, and local web dashboard demo" width="840" />
</p>

Illustrative terminal flow using synthetic demo data (`example.com`, `demo-user`):

```text
OSINT-D2  /  UNSEEN
Open-source intelligence toolkit

[RUN] scan_username(username="demo-user")
      [OBS] 4 observed / 24 checked
[RUN] fetch_url(url="https://example.com/demo-user")
[OBS] Observed profile: github · demo-user [REV] Candidate · unconfirmed
[OK]  Concluded | Export: reports/osint-d2/.../demo-user.json
```

<p align="center">
  <img src="docs/assets/dashboard-report.png" alt="OSINT-D2 local dashboard showing a finished investigation report with synthetic demo data" width="800" />
</p>

<p align="center">
  <img src="docs/assets/dashboard-timeline.png" alt="OSINT-D2 timeline showing recorded investigation tool calls with synthetic demo data" width="760" />
</p>

## What it does & boundaries

| Capability | Details & limits |
|---|---|
| **Direct scans** | 24 native username scanners (including GitHub, GitLab, Bluesky, Hacker News, Docker Hub, Hugging Face, npm, Keybase, Dev.to) and 4 email scanners, plus optional [Sherlock](https://github.com/sherlock-project/sherlock) (~470 sites) and custom site lists. No AI required. |
| **Agent investigations** | An LLM selects tools, pivots to discovered emails or URLs, and writes a synthesis. Results are partial if steps run out or a source blocks requests. |
| **Trust anchor filtering** | Declare accounts you have already verified (`--trust github:johndoe`). Profiles with contradicting metadata are discarded; remaining hits stay labeled as unconfirmed unless corroborated. |
| **Identity correlation** | Perceptual avatar hashing (`dHash`) and character n-gram stylometry provide similarity signals, not proof of identity. |
| **Reports & graphs** | Editorial PDF dossiers (WeasyPrint in CLI, Chromium in dashboard), HTML fallback, JSON, Obsidian Canvas, and multi-vector SVG/PNG graphs. |
| **Provider choice** | DeepSeek, Anthropic, OpenAI, Groq, OpenRouter, Hugging Face, or local inference via **Ollama**. |

## Usage

```bash
# Quick username scan (no AI)
osint-d2 scan johndoe

# Multi-target hunt with Sherlock
osint-d2 hunt -u johndoe,jdoe123 -e john@example.com --sherlock

# Agent investigation with trust anchor and PDF export
osint-d2 agent johndoe --trust github:johndoe --max-steps 10 --export-pdf

# Clean JSON output for pipes (automatic when stdout is not a TTY)
osint-d2 scan johndoe --format json | jq '.profiles[] | select(.exists)'
```

See the [CLI reference](https://osint-d2.angelcalderon.dev/guides/cli-reference/) for all commands and flags.

## Configuration

Set your AI provider and key in `.env` (or interactively with `osint-d2 doctor setup-ai`):

```env
# DeepSeek (default)
OSINT_D2_AI_PROVIDER=deepseek
OSINT_D2_AI_API_KEY=sk-xxxxxxxx

# Anthropic (Claude)
OSINT_D2_AI_PROVIDER=anthropic
OSINT_D2_AI_API_KEY=sk-ant-xxxxxxxx

# OpenAI
OSINT_D2_AI_PROVIDER=openai
OSINT_D2_AI_API_KEY=sk-xxxxxxxx

# Ollama (local, no API key required)
OSINT_D2_AI_PROVIDER=ollama
OSINT_D2_AI_MODEL=llama3.1
```

Optional integrations:

- **Breach checks:** `OSINT_D2_HIBP_API_KEY` queries the official [Have I Been Pwned API](https://haveibeenpwned.com/API/Key) (sends the full email address).
- **Proxy:** `OSINT_D2_PROXY_API_KEY` routes requests through ScrapingAnt.

## Agent tools

| Tool | Purpose |
|---|---|
| `scan_username` | Check a username across the 24 native scanners |
| `scan_email` | Gravatar and PGP keyservers, with optional local-part pivot |
| `breach_check` | Query Have I Been Pwned (opt-in, requires key) |
| `fetch_url` | Extract emails and social links with SSRF protection |
| `compare_avatars` | Compare images using perceptual dHash |
| `scan_phone` | Carrier, country, line type, and WhatsApp registration check |
| `search_vector_memory` | BM25 keyword search over collected evidence |
| `correlate_stylometry` | Compare writing style with character n-grams |
| `generate_report` | Produce the final structured summary |

Sensitive inference sections (OCEAN personality, ideology, attack surface) are disabled by default and require `--sensitive-inferences`. They are speculative model inferences and must be verified independently.

## Documentation & security

- [Installation](https://osint-d2.angelcalderon.dev/getting-started/installation/) and [Quick Start](https://osint-d2.angelcalderon.dev/getting-started/quickstart/)
- [Web Dashboard](https://osint-d2.angelcalderon.dev/guides/web-dashboard/) and [Agent Mode](https://osint-d2.angelcalderon.dev/guides/agent-mode/)
- [Trust Anchors](https://osint-d2.angelcalderon.dev/architecture/trust-anchors/) and [Architecture](https://osint-d2.angelcalderon.dev/architecture/overview/)
- [REST & WebSocket API](https://osint-d2.angelcalderon.dev/api/endpoints/)
- [Security & Responsible Use](https://osint-d2.angelcalderon.dev/guides/security/) and [SECURITY.md](SECURITY.md)
- [LLM & Crawler Index (`llms.txt`)](https://osint-d2.angelcalderon.dev/llms.txt)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [scanner contribution guide](https://osint-d2.angelcalderon.dev/contributing/adding-scanners/).

```bash
poetry install
poetry run pytest
poetry run ruff check .
```

## Author & License

Created and maintained by **[Ángel Calderón (Doble-2)](https://angelcalderon.dev)** · [MIT](LICENSE)
