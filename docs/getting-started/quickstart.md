# Quick Start

This tutorial takes you from installation to your first result, then to an AI-assisted investigation. Direct scans need no API key.

Preview a complete fictional case before installing anything. Open the [English PDF](../assets/samples/north_demo.pdf) or the [Spanish PDF](../assets/samples/luz_demo.pdf).

!!! warning "Before you start"
    Only investigate where you have a lawful basis and, where required, authorization. Practice on a username of your own. See [Security & Responsible Use](../guides/security.md).

Use these commands after a [pipx or pip installation](installation.md). With Poetry, prefix each command with `poetry run`. With Docker, go to the directory with `docker-compose.yml` and prefix the command with `docker compose exec osint-d2`. With a downloaded binary, replace `osint-d2` with `./osint-d2` on macOS or Linux, or `.\osint-d2.exe` in PowerShell, from the extracted directory.

## 1. Check your setup

```bash
osint-d2 doctor run
```

The table shows what works, and what to do about anything that doesn't. A missing AI key is fine for now.

## 2. Run your first scan

```bash
osint-d2 scan your-username
```

Read **Scan** for the source response and **Attribution** for evidence of ownership. An observed account (`OBS`) can still be an unconfirmed candidate (`REV`). A blocked request (`LIM`) leaves the account’s existence unresolved.

!!! tip "If a source shows an error"
    Some platforms block automated requests. The scan continues with the others, and the error appears in that row.

## 3. Check ownership against a known account

Declare an account you control. The scan discards matches that lack [corroboration](../architecture/trust-anchors.md), including some genuine accounts with sparse profiles.

```bash
osint-d2 scan your-username --trust github:your-username
```

## 4. Save the results

```bash
osint-d2 hunt -u your-username --export-json --export-pdf
```

Files are saved in a separate case folder under `reports/osint-d2/`. The terminal shows their exact paths. Retention and `purge` apply to these managed cases. Earlier exports stay where they were and can be reviewed and removed manually.

<div class="os-screenshot" markdown>

![First page of a dossier with demo data](../assets/dossier-demo.png){ width="420" }
<div class="os-screenshot__caption">PDF dossier (demo data)</div>

</div>

## 5. Run an agent investigation

Agent mode needs an AI provider, and sends scan results to it unless you use Ollama. Add your provider to `.env`:

```env
OSINT_D2_AI_PROVIDER=deepseek
OSINT_D2_AI_API_KEY=sk-your-key
```

Then run:

```bash
osint-d2 agent your-username --trust github:your-username --max-steps 6
```

Each tool call appears as it runs, followed by the report. Treat the report as a set of leads to verify. See [Agent Mode](../guides/agent-mode.md).

## 6. Try the dashboard

```bash
osint-d2 serve
```

Open <http://127.0.0.1:8000>. With Docker the dashboard starts with the container, so skip the `serve` command. See the [Web Dashboard guide](../guides/web-dashboard.md).

## Commands at a glance

| Command | Use it for | AI |
|---------|-----------|----|
| `scan` | One username | Optional (`--deep-analyze`) |
| `scan-email` | One email | Optional (`--deep-analyze`) |
| `hunt` | Several targets, Sherlock, site lists, breach checks | Optional (`--ai`) |
| `agent` | Autonomous investigation | Required |
| `analyze` | AI analysis of a saved JSON file | Falls back to a local heuristic without a key |
| `phone` | Phone number lookup | No |
| `wizard` | Guided prompts | Depends on the choices |

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Agent mode needs an AI provider key` | Set `OSINT_D2_AI_API_KEY`, run `osint-d2 doctor setup-ai`, or use Ollama |
| `command not found: osint-d2` | For pipx, run `pipx ensurepath` and open a new terminal. With Poetry use `poetry run osint-d2`. With a binary, run it from its extracted directory. |
| PDF export creates an HTML file | Install the [system libraries](installation.md#system-dependencies), then run `doctor run` |
| `--breach-check requires a HaveIBeenPwned API key` | Set `OSINT_D2_HIBP_API_KEY`, or remove the flag |
| A setting seems to be ignored | Environment variables and the project `.env` override user settings. See [precedence](configuration.md#where-settings-come-from) |
| Output is JSON instead of a table | Output is being piped. Add `--format table` |
