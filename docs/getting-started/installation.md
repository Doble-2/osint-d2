# Installation

## Requirements

- **Python 3.11+** (tested on 3.11 through 3.14), unless you use Docker or a binary

These are optional. Scans work without them:

- **Chromium** — for dashboard PDFs and graph images. Install it with `osint-d2 doctor install-browser`, or accept the offer when you run `osint-d2 serve`
- **Pango** — for CLI PDFs (see [system dependencies](#system-dependencies)). Without it, `--export-pdf` creates an HTML file

---

## Install

=== "pipx (recommended)"

    Install pipx and Git first. If `osint-d2` is not found after installation, run `pipx ensurepath` and reopen your terminal.

    ```bash
    pipx install git+https://github.com/Doble-2/osint-d2.git
    osint-d2 scan johndoe
    ```

=== "Poetry (development)"

    ```bash
    git clone https://github.com/Doble-2/osint-d2.git
    cd osint-d2
    poetry install
    poetry run osint-d2 doctor install-browser
    ```

=== "pip"

    ```bash
    git clone https://github.com/Doble-2/osint-d2.git
    cd osint-d2
    pip install -e .
    playwright install chromium
    ```

=== "Docker"

    ```bash
    curl -fsSLO https://raw.githubusercontent.com/Doble-2/osint-d2/main/scripts/install-docker.sh
    sh install-docker.sh
    ```

    !!! success "Batteries included"
        The Docker image includes all native dependencies (Cairo, Pango, Chromium). **No additional system setup needed** — PDFs, graph PNGs, and the web dashboard work out of the box.

    See the [Docker Deployment guide](../guides/docker.md) for full configuration.

=== "Standalone Binary"

    Download a build from [GitHub Releases](https://github.com/Doble-2/osint-d2/releases), or build your own:

    ```bash
    git clone https://github.com/Doble-2/osint-d2.git
    cd osint-d2
    poetry install
    poetry run pip install "pyinstaller>=6.6"
    poetry run pyinstaller -y packaging/pyinstaller/osint-d2.spec
    ```

    The binary is output to `dist/osint-d2/`. Run `./osint-d2 --help` from that folder on macOS or Linux, or `.\osint-d2.exe --help` in PowerShell on Windows.

    !!! warning "Native dependencies"
        The standalone binary bundles Python code. Install [Pango](#system-dependencies) for CLI PDFs or use the HTML fallback. For a dashboard that can install Chromium for PDFs and graph images, use pipx or Docker.

---

## Standalone Binaries

The binaries bundle the Python code, but not Chromium or Pango. Scans work right away.

For releases with GitHub attestations, verify the downloaded archive before extraction. Replace `FILE` with the archive path.

```bash
gh attestation verify FILE --repo Doble-2/osint-d2
```

Check the repository, release tag and workflow in the output. If verification fails or an older release lacks an attestation, use pipx or build from reviewed source. Attestations establish archive provenance. The executables still lack native OS signatures and may trigger warnings.

To avoid these warnings, install with pipx or Docker.

---

## System Dependencies

Playwright and WeasyPrint require native libraries for headless browser rendering and PDF generation.

=== "Ubuntu / Debian"

    ```bash
    sudo apt-get update && sudo apt-get install -y \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
        libharfbuzz-subset0 \
        shared-mime-info
    ```

=== "Fedora / RHEL"

    ```bash
    sudo dnf install -y pango
    ```

=== "macOS"

    ```bash
    brew install pango
    export DYLD_FALLBACK_LIBRARY_PATH="$(brew --prefix)/lib:${DYLD_FALLBACK_LIBRARY_PATH:-$HOME/lib:/usr/local/lib:/usr/lib}"
    osint-d2 doctor run
    ```

=== "Windows"

    Follow the [WeasyPrint Windows instructions](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#windows) for PDF support, then:

    ```bash
    git clone https://github.com/Doble-2/osint-d2.git
    cd osint-d2
    pip install -e .
    playwright install chromium
    ```

    !!! note "PyPI"
        OSINT-D2 isn't on PyPI yet, so install from the repository.

---

## AI Provider Setup

Direct scans work without an LLM. Agent Mode needs one, and AI analysis uses it when available. Choose one:

=== "DeepSeek (default)"

    1. Get an API key at [platform.deepseek.com](https://platform.deepseek.com)
    2. Configure:

    ```env
    OSINT_D2_AI_PROVIDER=deepseek
    OSINT_D2_AI_API_KEY=sk-xxxxxxxxxxxxxxxx
    ```

=== "Anthropic (Claude)"

    ```env
    OSINT_D2_AI_PROVIDER=anthropic
    OSINT_D2_AI_API_KEY=sk-ant-xxxxxxxxxxxxxxxx
    # Uses https://api.anthropic.com/v1 and claude-haiku-4-5-20251001 by default
    ```

=== "OpenAI"

    ```env
    OSINT_D2_AI_PROVIDER=openai
    OSINT_D2_AI_API_KEY=sk-xxxxxxxxxxxxxxxx
    ```

=== "Ollama (local)"

    1. Install [Ollama](https://ollama.ai)
    2. Pull a model: `ollama pull llama3.1`
    3. Configure:

    ```env
    OSINT_D2_AI_PROVIDER=ollama
    OSINT_D2_AI_MODEL=llama3.1
    ```

    No API key needed. Inference stays on your machine, although scans still contact the sites being checked.

---

## Verify Installation

Run the built-in diagnostic tool:

```bash
poetry run osint-d2 doctor run
```

This checks:

- AI provider configuration (key, base URL, model)
- HTTP connectivity (outbound request to GitHub)
- WeasyPrint PDF rendering
- Playwright Chromium
- Have I Been Pwned key
- Proxy configuration (ScrapingAnt mode, key, country)

It lists how to fix each problem. Missing Chromium or Pango is only a note, because they're optional. It exits with code 1 only if the connection fails.

---

## Configuration File

OSINT-D2 reads settings from environment variables, the user config, and a `.env` in the current directory. See [where settings come from](configuration.md#where-settings-come-from).

All variables use the `OSINT_D2_` prefix. See the [Configuration reference](configuration.md) for the full list.

---

## Sherlock (About 470 Sites)

OSINT-D2 includes a **built-in async Sherlock engine** — no external packages required.

When you pass `--sherlock` to the `hunt` command, OSINT-D2 automatically downloads the official Sherlock site manifest (`data.json`) from GitHub and runs checks across its sites using its own concurrent runner.

```bash
osint-d2 hunt -u johndoe --sherlock
```

!!! tip "No `pip install sherlock-project` needed"
    Unlike earlier versions, OSINT-D2 v3.0 does not depend on the `sherlock-project` pip package. The manifest is fetched on demand and cached locally in `data/`.

The Sherlock manifest is pinned to upstream commit `8d04b636979db6f0895c16e2526e7e21f0184526` with SHA-256 `3fdfc6694c5cd99798881215554b09e617c6d5284a6219fae309882566a9fb30`. Downloaded bytes and cached bytes are checked before use; an outdated or modified cache is downloaded again. A failed verification leaves the existing cache untouched.

To update the manifest, select and review an upstream commit, download `sherlock_project/resources/data.json` from that commit, calculate its SHA-256 over the original bytes (for example, `shasum -a 256 data.json`), and update both constants in `src/core/resources_loader.py` and the values documented here. Run `pytest tests/test_resources_loader.py` afterwards.
