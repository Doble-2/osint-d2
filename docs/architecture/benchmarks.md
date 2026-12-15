# Public Benchmarks

OSINT-D2 includes an evaluation harness ([`scripts/run_public_benchmark.py`](https://github.com/Doble-2/osint-d2/blob/main/scripts/run_public_benchmark.py)) that benchmarks the full **autonomous AI agent** (`AgentEngine`) across **50 well-known open-source maintainers** (`@rauchg`, `@torvalds`, `@gvanrossum`, `@dhh`, `@sindresorhus`, `@tiangolo`, `@karpathy`, `@kentcdodds`, `@feross`, `@bagder`, and 40 peers).

!!! note "Methodology & Ethical Scope"
    Each run investigates public handles with a single declared `github:<handle>` trust anchor, `max_steps=6`, and breach checks disabled. Results write only aggregate JSONL telemetry to `/tmp` — no personal dossiers, raw responses, or API keys are committed to the repository.

<div class="os-kpi-grid">
  <div class="os-kpi">
    <div class="os-kpi__label">Completed &amp; Named</div>
    <div class="os-kpi__value">50<em>/50</em></div>
    <div class="os-kpi__note">0 failures · 100% real names resolved</div>
  </div>
  <div class="os-kpi">
    <div class="os-kpi__label">Clean Agent Finish</div>
    <div class="os-kpi__value">100<em>%</em></div>
    <div class="os-kpi__note">Up from 76% (+24 pp)</div>
  </div>
  <div class="os-kpi">
    <div class="os-kpi__label">Median Latency</div>
    <div class="os-kpi__value">27.9<em>s</em></div>
    <div class="os-kpi__note">p95 43.0 s · avg 4.9 steps</div>
  </div>
  <div class="os-kpi">
    <div class="os-kpi__label">Corroborated Links</div>
    <div class="os-kpi__value">175</div>
    <div class="os-kpi__note">43.8× vs baseline (4 → 175)</div>
  </div>
</div>

---

## Before → After Hardening (v1 vs v2)

Running the 50-subject benchmark surfaced four concrete bottlenecks: strict citation rejections triggering `generate_report` retry loops, Cloudflare blocking on `npm`, a 100% soft-404 rate on `twitch`, and missing corroboration bridges in `trust_anchor.py`. Fixing those produced the following v1 → v2 delta (both measured with `claude-haiku-4-5-20251001` on Python 3.11 without a `GITHUB_TOKEN`):

| Metric | Baseline (v1) | Hardened (v2) | Change |
|--------|---------------|---------------|--------|
| Clean agent finish (`finished_naturally`) | 38 / 50 (76%) | 50 / 50 (100%) | **+24 pp** |
| Corroborated cross-platform profiles | 4 | 175 | **43.8×** |
| p95 investigation latency | 61.8 s | 43.0 s | **−30%** |
| Total wall time (50 subjects) | 6m 07s (conc. 5) | 4m 21s (conc. 6) | **−29%** |
| Mean steps per investigation | 6.00 | 4.88 | **−18.7%** |
| Cited `evidence_urls` per report | 3.74 | 5.52 | **+48%** |
| `npm` profiles resolved (API vs Cloudflare) | 0 / 50 blocked | 32 / 50 found | **0% blocked** |
| `twitch` soft-404 false positives | 50 / 50 found | 7 / 50 found | **−86% FP** |
| `gravatar_profile` email pivots discovered | 5 | 31 | **6.2×** |
| `ubuntu_keyserver` PGP pivots discovered | 1 | 12 | **12×** |
| `github` without `GITHUB_TOKEN` (HTML fallback) | API until 403 | 50 / 50 `github_html` | **Zero rate-limit stalls** |

!!! tip "Namesakes remain isolated"
    Corroboration gains do not relax namesake protection. For example, an unrelated npm maintainer holding `@torvalds` is kept `unconfirmed` (`0.0`) instead of being attributed to Linus Torvalds.

---

## Per-Network Telemetry (v2)

Across the 50 public targets, the agent discovered **653 existing profile records** (13.1 per subject): **50** anchored, **175** automatically corroborated, and **428** kept unconfirmed for manual review.

| Source | Status Breakdown (50 subjects) | Corroborated | Notes |
|--------|--------------------------------|--------------|-------|
| **GitHub** (`github`) | 44 found · 4 absent · 2 error | 50 (anchor) | Automatic public HTML fallback after API rate limit (`github_html`) |
| **GitHub Gist** (`github_gist`) | 44 found · 6 absent | 50 | Same GitHub account namespace (`0.75`) |
| **X / Twitter** (`x`, `github_user`) | 45 found · 5 absent (+37 outbound) | 37 + 37 | Linked directly from anchored GitHub profiles (`0.75`) |
| **npm** (`npm`) | 32 found · 18 absent | 0 (email pivot) | Registry JSON search; surfaced emails unlocking Gravatar & PGP pivots |
| **Dev.to** (`devto`) | 29 found · 21 absent | 23 | HTML parser extracts name, bio, email, GitHub/X links, and website |
| **Keybase** (`keybase`) | 34 found · 16 absent | 21 | Lookup JSON API exposes cryptographic `verified_proofs` (`0.85`) |
| **Gravatar** (`gravatar`, `_profile`) | 30 / 31 found · 8 / 7 absent | 4 | Driven by public emails found via `npm` & profile metadata |
| **Ubuntu Keyserver / OpenPGP** | 12 / 3 found · 24 / 28 absent | 0 | PGP key discovery from extracted email addresses |
| **Kaggle / SoundCloud / Dribbble** | 28 / 34 / 14 found | 0 | Clean HTTP existence + metadata checks |
| **About.me / Telegram / Pinterest / Facebook** | 16 / 34 / 42 / 18 found | 0 / 0 / 1 / 2 | Anti-bot / login-wall pages flagged `unverified` instead of false positives |
| **Twitch** (`twitch`) | 7 found · 43 absent | 0 | Generic SPA `200 OK` shell rejected as `absent` |
| **Reddit** (`reddit`) | 49 error | — | Intentionally omitted without [Reddit OAuth](../guides/reddit.md) credentials |
| **GitLab / Instagram** | 50 limited / 45 limited | — | Aggressive upstream rate limiting (`429`/`403`) |
| **Medium / Product Hunt / Behance** | 49 / 49 / 46 blocked | — | Cloudflare / WAF bot protection without residential proxy |

---

## Reproducing the Benchmark

Run the script from a development checkout with Python 3.11+ and an Anthropic (or OpenAI-compatible) API key. Results stream to JSONL in `/tmp` so interrupted runs resume cleanly:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
python scripts/run_public_benchmark.py \
  --limit 50 \
  --concurrency 6 \
  --max-steps 6 \
  --output /tmp/osint_d2_benchmark/results.jsonl
```

Pass `--fresh` to clear a previous `/tmp` output file before starting, or `--api-key-file /path/to/key` to avoid exporting secrets in shell history. See [Trust Anchor System](trust-anchors.md) for the corroboration rules evaluated by this suite.
