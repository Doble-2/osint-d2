"""Per-domain rate limiter con jitter y backoff exponencial.

Objetivo:
- Prevenir comportamiento DoS-adyacente al escanear cientos de sitios.
- Respetar la infraestructura de las plataformas escaneadas.
- Mejorar la precisión del escaneo evitando 429/503 por abuso.

Diseño:
- Un semáforo *por dominio* (hostname) limita requests concurrentes al mismo origen.
- Un delay mínimo + jitter temporal entre requests al mismo dominio.
- Retry con backoff exponencial y parsing de Retry-After en 429/503.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncIterator, Coroutine, Iterable
from collections import defaultdict
from contextlib import asynccontextmanager
from email.utils import parsedate_to_datetime
from itertools import islice
from typing import Any, TypeVar
from urllib.parse import urlparse

import httpx
from adapters.http_client import DEFAULT_TOTAL_TIMEOUT, guarded_request

T = TypeVar("T")


async def bounded_checks(
    checks: Iterable[Coroutine[Any, Any, T]], concurrency: int,
) -> AsyncIterator[T]:
    """Keep only a bounded number of checks scheduled at a time."""
    pending: set[asyncio.Task[T]] = set()
    checks = iter(checks)
    concurrency = min(50, max(1, concurrency))
    try:
        pending.update(asyncio.create_task(check) for check in islice(checks, concurrency))
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            pending.update(asyncio.create_task(check) for check in islice(checks, len(done)))
            for task in done:
                yield task.result()
    finally:
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)


# ---------------------------------------------------------------------------
# Domain extraction
# ---------------------------------------------------------------------------

def extract_domain(url: str) -> str:
    """Extrae el hostname del URL para agrupar por dominio.

    Usa hostname directo (no eTLD+1) para evitar dependencias externas.
    Esto cubre el 95%+ de los casos en site-lists OSINT.
    """
    try:
        parsed = urlparse(url)
        return (parsed.hostname or "unknown").lower().rstrip(".").removeprefix("www.")
    except Exception:
        return "unknown"


# ---------------------------------------------------------------------------
# Retry-After parsing
# ---------------------------------------------------------------------------

def parse_retry_after(header_value: str | None) -> float | None:
    """Parsea el header Retry-After (segundos o HTTP-date).

    Returns el número de segundos a esperar, o None si no es parseable.
    """
    if not header_value:
        return None

    # Intentar como número de segundos
    try:
        seconds = float(header_value)
        if seconds >= 0:
            return min(seconds, 120.0)  # Cap de seguridad: máximo 2 minutos
        return None
    except ValueError:
        pass

    # Intentar como HTTP-date (RFC 7231)
    try:
        retry_date = parsedate_to_datetime(header_value)
        delta = (retry_date.timestamp() - time.time())
        if delta > 0:
            return min(delta, 120.0)
        return 0.0
    except Exception:
        return None


# ---------------------------------------------------------------------------
# DomainRateLimiter
# ---------------------------------------------------------------------------

class DomainRateLimiter:
    """Rate limiter por dominio con jitter y backoff.

    Parámetros:
        per_domain_concurrency: Máx. requests simultáneos al mismo dominio.
        delay_ms:               Delay mínimo (ms) entre requests al mismo dominio.
        jitter_ms:              Jitter ± (ms) añadido al delay.
        retry_max_attempts:     Máx. reintentos en 429/503.
    """

    def __init__(
        self,
        *,
        per_domain_concurrency: int = 3,
        delay_ms: int = 200,
        jitter_ms: int = 100,
        retry_max_attempts: int = 3,
    ) -> None:
        self._per_domain_concurrency = max(1, per_domain_concurrency)
        self._delay_s = max(0, delay_ms) / 1000.0
        self._jitter_s = max(0, jitter_ms) / 1000.0
        self._retry_max = max(0, retry_max_attempts)

        # Estado por dominio
        self._domain_sems: dict[str, asyncio.Semaphore] = defaultdict(
            lambda: asyncio.Semaphore(self._per_domain_concurrency)
        )
        self._domain_last_request: dict[str, float] = defaultdict(float)

    def _compute_delay(self) -> float:
        """Calcula el delay con jitter aleatorio."""
        if self._delay_s <= 0 and self._jitter_s <= 0:
            return 0.0
        base = self._delay_s
        jitter = random.uniform(-self._jitter_s, self._jitter_s)
        return max(0.0, base + jitter)

    async def _wait_for_spacing(self, domain: str) -> None:
        # Aplicar delay temporal
        # Sin await entre leer y reservar, así que no hace falta lock; dormir con
        # un lock global detendría también a los demás dominios.
        now = time.monotonic()
        start = max(now, self._domain_last_request[domain] + self._compute_delay())
        self._domain_last_request[domain] = start
        if start > now:
            await asyncio.sleep(start - now)

    @asynccontextmanager
    async def throttle(self, url: str) -> AsyncIterator[None]:
        """Context manager para throttle por dominio.

        Uso:
            async with rate_limiter.throttle(url):
                resp = await client.get(url)
        """
        domain = extract_domain(url)
        async with self._domain_sems[domain]:
            await self._wait_for_spacing(domain)
            yield

    @property
    def retry_max_attempts(self) -> int:
        return self._retry_max

    @staticmethod
    def should_retry(status_code: int) -> bool:
        """Determina si el status code amerita un retry."""
        return status_code in (429, 503)

    @staticmethod
    def backoff_delay(attempt: int, retry_after: float | None = None) -> float:
        """Calcula el delay de backoff exponencial.

        Si hay un Retry-After válido, lo usa como base.
        Si no, usa backoff exponencial: 1s, 2s, 4s, 8s...
        """
        if retry_after is not None and retry_after > 0:
            # Añadir un pequeño jitter al Retry-After
            return retry_after + random.uniform(0.1, 0.5)
        # Backoff exponencial: 2^attempt seconds (1, 2, 4, 8...)
        base = min(2 ** attempt, 30)  # Cap en 30s
        return base + random.uniform(0.1, 0.5)


# ---------------------------------------------------------------------------
# Helper: request con retry integrado
# ---------------------------------------------------------------------------

async def request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    rate_limiter: DomainRateLimiter,
    *,
    headers: dict[str, str] | None = None,
    content: str | None = None,
    timeout: float = DEFAULT_TOTAL_TIMEOUT,
) -> httpx.Response:
    """Ejecuta un HTTP request con rate limiting y retry en 429/503.

    Flujo:
    1. Adquiere slot del dominio (throttle).
    2. Envía request.
    3. Si 429/503 → espera backoff → reintenta (hasta retry_max_attempts).
    4. Retorna la respuesta (sea exitosa o el último retry).
    """
    # Only read-only methods are safe to repeat after a transient response.
    max_retries = rate_limiter.retry_max_attempts if method.upper() in {"GET", "HEAD"} else 0
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    async with asyncio.timeout_at(deadline):
        for attempt in range(max_retries + 1):
            resp = await guarded_request(
                client, method, url, headers=headers, content=content,
                timeout=timeout, throttle=rate_limiter.throttle,
            )
            if attempt == max_retries or not rate_limiter.should_retry(resp.status_code):
                return resp
            retry_after = parse_retry_after(resp.headers.get("Retry-After"))
            delay = rate_limiter.backoff_delay(attempt, retry_after)
            if delay >= deadline - loop.time():
                return resp
            await asyncio.sleep(delay)
    raise AssertionError("Retry loop exhausted without a response")
