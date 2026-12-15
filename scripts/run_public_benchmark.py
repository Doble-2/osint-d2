"""Benchmark OSINT-D2's autonomous agent on 50 public open-source figures.

Reads the API key from an environment variable or ``--api-key-file`` (never
hardcoded) and writes incremental JSONL metrics to ``--output`` (default:
``/tmp/osint_d2_benchmark/results.jsonl``) so personal scan outputs stay out
of the repository.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import SecretStr

# Ensure ``src/`` is importable when run directly.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from core.config import AppSettings  # noqa: E402
from core.domain.language import Language  # noqa: E402
from core.services.agent_engine import AgentEngine, AgentStep  # noqa: E402

SUBJECTS: list[tuple[str, str, str]] = [
    ("rauchg", "Guillermo Rauch", "web"),
    ("torvalds", "Linus Torvalds", "systems"),
    ("gvanrossum", "Guido van Rossum", "languages"),
    ("dhh", "David Heinemeier Hansson", "web"),
    ("sindresorhus", "Sindre Sorhus", "oss"),
    ("antirez", "Salvatore Sanfilippo", "systems"),
    ("gaearon", "Dan Abramov", "web"),
    ("yyx990803", "Evan You", "web"),
    ("kentcdodds", "Kent C. Dodds", "web"),
    ("tiangolo", "Sebastián Ramírez", "python"),
    ("karpathy", "Andrej Karpathy", "ai"),
    ("mitchellh", "Mitchell Hashimoto", "systems"),
    ("kelseyhightower", "Kelsey Hightower", "infra"),
    ("feross", "Feross Aboukhadijeh", "security"),
    ("Rich-Harris", "Rich Harris", "web"),
    ("mholt", "Matt Holt", "systems"),
    ("BurntSushi", "Andrew Gallant", "rust"),
    ("dtolnay", "David Tolnay", "rust"),
    ("jvns", "Julia Evans", "systems"),
    ("simonw", "Simon Willison", "python"),
    ("mitsuhiko", "Armin Ronacher", "python"),
    ("tannerlinsley", "Tanner Linsley", "web"),
    ("t3dotgg", "Theo Browne", "web"),
    ("addyosmani", "Addy Osmani", "web"),
    ("paulirish", "Paul Irish", "web"),
    ("wesbos", "Wes Bos", "web"),
    ("cassidoo", "Cassidy Williams", "web"),
    ("shanselman", "Scott Hanselman", "systems"),
    ("jeresig", "John Resig", "web"),
    ("defunkt", "Chris Wanstrath", "oss"),
    ("mojombo", "Tom Preston-Werner", "oss"),
    ("matz", "Yukihiro Matsumoto", "languages"),
    ("tenderlove", "Aaron Patterson", "languages"),
    ("jakearchibald", "Jake Archibald", "web"),
    ("chriscoyier", "Chris Coyier", "web"),
    ("mdo", "Mark Otto", "web"),
    ("getify", "Kyle Simpson", "web"),
    ("leerob", "Lee Robinson", "web"),
    ("shadcn", "shadcn", "web"),
    ("developit", "Jason Miller", "web"),
    ("antfu", "Anthony Fu", "web"),
    ("ljharb", "Jordan Harband", "web"),
    ("isaacs", "Isaac Z. Schlueter", "oss"),
    ("hadley", "Hadley Wickham", "data"),
    ("jakevdp", "Jake VanderPlas", "data"),
    ("fchollet", "François Chollet", "ai"),
    ("geohot", "George Hotz", "ai"),
    ("jedisct1", "Frank Denis", "security"),
    ("FiloSottile", "Filippo Valsorda", "security"),
    ("bagder", "Daniel Stenberg", "systems"),
]


def _norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def _name_matches(expected: str, haystack: str) -> bool:
    exp = _norm(expected)
    hay = _norm(haystack)
    if exp in hay:
        return True
    parts = [p for p in exp.split() if len(p) >= 3]
    return len(parts) >= 2 and all(p in hay for p in parts)


async def evaluate_subject(
    handle: str,
    expected_name: str,
    category: str,
    *,
    settings: AppSettings,
    max_steps: int,
    semaphore: asyncio.Semaphore,
) -> dict[str, Any]:
    async with semaphore:
        t0 = time.perf_counter()
        tools_called: list[str] = []
        step_errors: list[str] = []

        def on_step(step: AgentStep) -> None:
            if step.tool_name:
                tools_called.append(step.tool_name)
            if step.reasoning and step.reasoning.startswith("LLM error:"):
                step_errors.append(step.reasoning)

        engine = AgentEngine(settings=settings, enable_breach_check=False, on_step=on_step)
        objective = (
            f"Investigate the public open-source footprint of username '{handle}'. "
            "Focus on corroborated public developer profiles and stop as soon as you have clear evidence."
        )
        error_msg: str | None = None
        try:
            result = await engine.run(
                objective,
                language=Language.ENGLISH,
                max_steps=max_steps,
                trust_anchors=[f"github:{handle}"],
                target=handle,
            )
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            return {
                "handle": handle,
                "expected_name": expected_name,
                "category": category,
                "elapsed_s": round(time.perf_counter() - t0, 2),
                "ok": False,
                "error": error_msg,
                "tools_called": tools_called,
            }

        elapsed = round(time.perf_counter() - t0, 2)
        profiles = result.person.profiles
        found_profiles = [p for p in profiles if p.exists]
        status_by_net: dict[str, str] = {}
        github_api_mode: str | None = None
        identity_counts: Counter[str] = Counter()
        corroborated_nets: list[str] = []
        unconfirmed_nets: list[str] = []
        profile_names: list[str] = []

        for p in profiles:
            meta = p.metadata if isinstance(p.metadata, dict) else {}
            if p.network_name == "github" and p.exists:
                github_api_mode = str(meta.get("api") or "github")
            scan_st = str(meta.get("scan_status") or ("found" if p.exists else "absent"))
            status_by_net[p.network_name] = scan_st
            if p.exists:
                id_st = str(meta.get("identity_status") or "untagged")
                identity_counts[id_st] += 1
                if id_st == "corroborated":
                    corroborated_nets.append(p.network_name)
                elif id_st == "unconfirmed":
                    unconfirmed_nets.append(p.network_name)
                for k in ("name", "display_name"):
                    v = meta.get(k)
                    if isinstance(v, str) and v.strip():
                        profile_names.append(v.strip())

        report = result.person.analysis
        summary = (report.summary if report else "") or ""
        raw_report = (report.raw if report and isinstance(report.raw, dict) else {}) or {}
        evidence_urls = raw_report.get("evidence_urls") or []
        confidence = report.confidence if report else None

        combined_text = " ".join(profile_names) + "\n" + summary
        name_hit = _name_matches(expected_name, combined_text)

        return {
            "handle": handle,
            "expected_name": expected_name,
            "category": category,
            "elapsed_s": elapsed,
            "ok": not step_errors,
            "error": "; ".join(step_errors) if step_errors else None,
            "finished_naturally": result.finished_naturally,
            "total_steps": result.total_steps,
            "tools_called": tools_called,
            "github_api_mode": github_api_mode,
            "profiles_scanned": len(profiles),
            "profiles_found": len(found_profiles),
            "networks_found": sorted({p.network_name for p in found_profiles}),
            "anchored": identity_counts["anchored"],
            "corroborated": identity_counts["corroborated"],
            "unconfirmed": identity_counts["unconfirmed"],
            "corroborated_nets": sorted(set(corroborated_nets)),
            "unconfirmed_nets": sorted(set(unconfirmed_nets)),
            "report_confidence": confidence,
            "evidence_urls_count": len(evidence_urls),
            "summary_chars": len(summary),
            "name_identified": name_hit,
            "status_by_net": status_by_net,
        }


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(records)
    if not n:
        return {"count": 0}
    ok_recs = [r for r in records if r.get("ok")]
    times = [r["elapsed_s"] for r in records]
    steps = [r.get("total_steps", 0) for r in ok_recs]
    confs = [r["report_confidence"] for r in ok_recs if isinstance(r.get("report_confidence"), (int, float))]
    found_counts = [r.get("profiles_found", 0) for r in ok_recs]

    tool_counter: Counter[str] = Counter()
    net_status: dict[str, Counter[str]] = {}
    corroborated_by_net: Counter[str] = Counter()
    unconfirmed_by_net: Counter[str] = Counter()
    gh_modes: Counter[str] = Counter()

    for r in ok_recs:
        tool_counter.update(r.get("tools_called", []))
        if r.get("github_api_mode"):
            gh_modes[r["github_api_mode"]] += 1
        for net, st in (r.get("status_by_net") or {}).items():
            net_status.setdefault(net, Counter())[st] += 1
        corroborated_by_net.update(r.get("corroborated_nets", []))
        unconfirmed_by_net.update(r.get("unconfirmed_nets", []))

    sorted_times = sorted(times)
    p95 = sorted_times[min(len(sorted_times) - 1, int(len(sorted_times) * 0.95))]

    return {
        "count": n,
        "ok": len(ok_recs),
        "failed": n - len(ok_recs),
        "finished_naturally": sum(1 for r in ok_recs if r.get("finished_naturally")),
        "name_identified": sum(1 for r in ok_recs if r.get("name_identified")),
        "latency_s": {
            "median": round(statistics.median(times), 2),
            "mean": round(statistics.mean(times), 2),
            "p95": round(p95, 2),
            "max": round(max(times), 2),
            "min": round(min(times), 2),
        },
        "steps_mean": round(statistics.mean(steps), 2) if steps else 0,
        "profiles_found_mean": round(statistics.mean(found_counts), 2) if found_counts else 0,
        "profiles_found_total": sum(found_counts),
        "anchored_total": sum(r.get("anchored", 0) for r in ok_recs),
        "corroborated_total": sum(r.get("corroborated", 0) for r in ok_recs),
        "unconfirmed_total": sum(r.get("unconfirmed", 0) for r in ok_recs),
        "confidence_mean": round(statistics.mean(confs), 3) if confs else None,
        "evidence_urls_mean": round(statistics.mean(r.get("evidence_urls_count", 0) for r in ok_recs), 2) if ok_recs else 0,
        "github_modes": dict(gh_modes),
        "tools_called": dict(tool_counter.most_common()),
        "corroborated_by_net": dict(corroborated_by_net.most_common()),
        "unconfirmed_by_net": dict(unconfirmed_by_net.most_common()),
        "network_status": {k: dict(v) for k, v in sorted(net_status.items())},
    }


async def run_benchmark(args: argparse.Namespace) -> None:
    if args.api_key_file:
        api_key = Path(args.api_key_file).read_text(encoding="utf-8").strip()
    else:
        api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("OSINT_D2_AI_API_KEY") or ""
    if not api_key:
        raise SystemExit("Missing API key: pass --api-key-file or set ANTHROPIC_API_KEY")

    settings = AppSettings(
        ai_provider="anthropic",
        ai_base_url=args.base_url,
        ai_model=args.model,
        ai_api_key=SecretStr(api_key),
        ai_timeout_seconds=60.0,
        http_timeout_seconds=12.0,
        ai_max_retries=3,
    )

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    done: dict[str, dict[str, Any]] = {}
    if args.fresh and out_path.exists():
        out_path.unlink()
    elif out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("ok"):
                done[rec["handle"]] = rec

    targets = SUBJECTS[: args.limit]
    pending = [(h, n, c) for (h, n, c) in targets if h not in done]
    print(f"Benchmark: {len(targets)} subjects ({len(done)} cached, {len(pending)} to run), model={args.model}, concurrency={args.concurrency}, max_steps={args.max_steps}", flush=True)

    sem = asyncio.Semaphore(args.concurrency)
    lock = asyncio.Lock()
    t_start = time.perf_counter()

    async def worker(idx: int, handle: str, name: str, cat: str) -> None:
        rec = await evaluate_subject(handle, name, cat, settings=settings, max_steps=args.max_steps, semaphore=sem)
        async with lock:
            done[handle] = rec
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            status = "OK" if rec.get("ok") else f"ERR({rec.get('error')})"
            print(
                f"[{len(done):02d}/{len(targets):02d}] @{handle:<16} {status:<4} "
                f"{rec['elapsed_s']:5.1f}s steps={rec.get('total_steps',0)} "
                f"found={rec.get('profiles_found',0):2d} corr={rec.get('corroborated',0)} "
                f"unconf={rec.get('unconfirmed',0):2d} gh={rec.get('github_api_mode') or '-'} "
                f"conf={rec.get('report_confidence')}",
                flush=True,
            )

    await asyncio.gather(*(worker(i, h, n, c) for i, (h, n, c) in enumerate(pending, 1)))

    ordered = [done[h] for (h, _, _) in targets if h in done]
    summary = summarize(ordered)
    summary["total_wall_s"] = round(time.perf_counter() - t_start, 2)
    summary["model"] = args.model
    summary["max_steps"] = args.max_steps

    summary_path = out_path.with_name("summary.json")
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== SUMMARY ===", flush=True)
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="OSINT-D2 50-subject autonomous agent benchmark")
    parser.add_argument("--api-key-file", default=None)
    parser.add_argument("--base-url", default="https://api.anthropic.com/v1")
    parser.add_argument("--model", default="claude-haiku-4-5-20251001")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=6)
    parser.add_argument("--output", default="/tmp/osint_d2_benchmark/results.jsonl")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    asyncio.run(run_benchmark(args))


if __name__ == "__main__":
    main()
