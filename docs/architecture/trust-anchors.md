# Trust Anchor System

Different people often share a handle. Trust anchors let you declare which accounts are known to belong to your target, so OSINT-D2 can check other profiles against the available evidence.

!!! example "The problem"
    Scanning `johndoe` finds a GitHub profile for John Doe, a Pinterest profile for Marco Bianchi, and a Kaggle profile for Li Wei (all fictitious). Without anchors, an agent might merge them into one person.

---

## How It Works

### 1. Declare anchors

```bash
osint-d2 agent johndoe --trust github:johndoe --trust email:john@example.com
```

| Type | Format | Example |
|------|--------|---------|
| Network | `network:username` | `github:johndoe` |
| Email | `email:address` | `email:john@example.com` |

Signals from several anchors are merged into a single reference identity.

### 2. Interpret the evidence

A declared account is an anchor (`1.0`). Its observed profile supplies a name, public email addresses (including `other_emails`), location, biography, avatar URL, linked X/Twitter handle (`twitter_username`), and personal website hosts (`blog`, `website`, `other_websites`). An email anchor supplies only the email address.

Candidates are assigned to explicit evidence tiers (not probabilities):

| Tier | Identity Status | Qualifying Evidence |
|---|---|---|
| `1.0` | `anchored` | Account explicitly declared via `--trust` |
| `0.85` | `corroborated` | Platform-verified cryptographic proof pointing to an anchor (e.g., Keybase `verified_proofs`) |
| `0.75` | `corroborated` | Same-account GitHub Gist (`github_gist`), or an outbound X/Twitter handle declared on an anchored profile |
| `0.5` | `corroborated` | Exact email match (including `npm` maintainer emails), or full name match plus at least one signal: normalized location, avatar URL hash, ≥2 shared bio keywords, matching linked `github_username` (e.g., Dev.to), or shared personal website domain |
| `0.0` | `unconfirmed` | Shared handle alone or matching name without corroboration (e.g., an unrelated npm maintainer sharing a handle) |

Generic social hosts (`github.com`, `x.com`, `vercel.com`, etc.) are excluded from personal website host matching so sharing a platform domain does not trigger false corroboration.

Direct scans with anchors mark uncorroborated matches as discarded. The agent retains them with annotations. A discarded profile may still exist and may even belong to the person.

## Offline & Public Benchmarks

Run the offline synthetic regression suite from a development checkout:

```bash
poetry run python -m pytest -q -s tests/test_attribution_benchmark.py
```

The synthetic fixture compares eight fictional profiles with one declared account (anchor excluded) to catch regressions in the core attribution rules.

| Metric | Calculation | Baseline |
|---|---|---|
| Precision | Correct attributions / accepted profiles | 2/3 (66.7%) |
| Recall | Correct attributions / actual matches | 2/4 (50%) |
| False positive rate | Incorrect attributions / unrelated profiles | 1/4 (25%) |

A namesake in the same city passes. A genuine owner who moved and another with a private profile fail. These deliberately ambiguous examples cannot estimate accuracy on real populations, source availability, or AI output.

For end-to-end telemetry across **50 real public open-source maintainers** using the autonomous agent, see [Public Benchmarks](benchmarks.md).

## Where to Use Them

```bash
# Agent mode
osint-d2 agent johndoe --trust github:johndoe --trust email:john@example.com

# Direct scans
osint-d2 scan johndoe --trust github:johndoe
osint-d2 hunt -u johndoe --trust github:johndoe

# Interactive wizard: answer yes to "Add trusted identity sources?"
osint-d2 wizard
```

In the [dashboard](../guides/web-dashboard.md), enter them under **Verified accounts**.

!!! tip "Best practice"
    Start with the platform where you're most confident about the identity. Profiles with a real name, bio, avatar, and location provide all four signals.

!!! note "This is a heuristic"
    A wrong anchor makes every later decision wrong, and a true match can be discarded if someone uses different names across platforms. Review what was discarded.
