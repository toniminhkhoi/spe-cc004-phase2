"""Closed-form steady-state results for the six queueing models.

Notation (same as the report symbol table):
    lam  arrival rate (req/s)
    mu   service rate of one server (req/s), mu = 1/S
    c    number of servers
    K    system capacity, jobs in queue + in service
    a    offered load lam/mu
    rho  per-server load a/c

Every function returns a dict with the same keys:
    L     mean number of jobs in the system (time average)
    Lq    mean number of jobs waiting, not in service (time average)
    W     mean response time of an accepted job (s)
    Wq    mean waiting time before service of an accepted job (s)
    U     server utilization, busy servers / c (NaN for c = infinity)
    Pb    probability that an arriving job is blocked (0 without K)
    X     throughput of accepted jobs (req/s)
    R_p90 90th percentile of response time, only where a simple
          closed form exists (M/M/1, M/M/inf), else NaN

M/M/1/K and M/M/n/n use their own textbook formulas instead of calling
mmck(), so test_theory.py can check them against the general M/M/c/K sum.
"""

from __future__ import annotations

import math
from typing import Dict, Optional

NAN = float("nan")


def _result(L, Lq, W, Wq, U, Pb, X, R_p90=NAN) -> Dict[str, float]:
    return {"L": L, "Lq": Lq, "W": W, "Wq": Wq, "U": U, "Pb": Pb, "X": X, "R_p90": R_p90}


def _check_rates(lam: float, mu: float) -> None:
    if lam <= 0 or mu <= 0:
        raise ValueError("lam and mu must be > 0")


def mm1(lam: float, mu: float) -> Dict[str, float]:
    _check_rates(lam, mu)
    rho = lam / mu
    if rho >= 1:
        raise ValueError("M/M/1 has no steady state for rho >= 1")
    W = 1.0 / (mu - lam)
    Wq = rho / (mu - lam)
    # Response time of M/M/1 FCFS is exponential with rate mu - lam.
    R_p90 = math.log(10.0) / (mu - lam)
    return _result(L=rho / (1 - rho), Lq=rho * rho / (1 - rho), W=W, Wq=Wq,
                   U=rho, Pb=0.0, X=lam, R_p90=R_p90)


def mm1k(lam: float, mu: float, K: int) -> Dict[str, float]:
    _check_rates(lam, mu)
    if K < 1:
        raise ValueError("K must be >= 1")
    rho = lam / mu
    if abs(rho - 1.0) < 1e-12:
        p0 = 1.0 / (K + 1)
        pK = p0
        L = K / 2.0
    else:
        p0 = (1 - rho) / (1 - rho ** (K + 1))
        pK = p0 * rho ** K
        L = rho / (1 - rho) - (K + 1) * rho ** (K + 1) / (1 - rho ** (K + 1))
    lam_eff = lam * (1 - pK)
    Lq = L - (1 - p0)
    return _result(L=L, Lq=Lq, W=L / lam_eff, Wq=Lq / lam_eff,
                   U=1 - p0, Pb=pK, X=lam_eff)


def mminf(lam: float, mu: float) -> Dict[str, float]:
    _check_rates(lam, mu)
    # Every job starts service at once, so response time = service time ~ Exp(mu).
    return _result(L=lam / mu, Lq=0.0, W=1.0 / mu, Wq=0.0, U=NAN, Pb=0.0,
                   X=lam, R_p90=math.log(10.0) / mu)


def erlang_b(n: int, a: float) -> float:
    """Erlang B blocking probability, by the recursion B(k) = a B(k-1) / (k + a B(k-1))."""
    b = 1.0
    for k in range(1, n + 1):
        b = a * b / (k + a * b)
    return b


def mmnn(lam: float, mu: float, n: int) -> Dict[str, float]:
    _check_rates(lam, mu)
    if n < 1:
        raise ValueError("n must be >= 1")
    a = lam / mu
    B = erlang_b(n, a)
    lam_eff = lam * (1 - B)
    L = a * (1 - B)
    return _result(L=L, Lq=0.0, W=1.0 / mu, Wq=0.0, U=L / n, Pb=B, X=lam_eff)


def erlang_c(c: int, a: float) -> float:
    """Erlang C: probability that an arriving job has to wait in M/M/c."""
    rho = a / c
    if rho >= 1:
        raise ValueError("M/M/c has no steady state for rho >= 1")
    s = sum(a ** k / math.factorial(k) for k in range(c))
    top = a ** c / (math.factorial(c) * (1 - rho))
    return top / (s + top)


def mmc(lam: float, mu: float, c: int) -> Dict[str, float]:
    _check_rates(lam, mu)
    if c < 1:
        raise ValueError("c must be >= 1")
    a = lam / mu
    rho = a / c
    C = erlang_c(c, a)
    Lq = C * rho / (1 - rho)
    Wq = Lq / lam
    W = Wq + 1.0 / mu
    return _result(L=lam * W, Lq=Lq, W=W, Wq=Wq, U=rho, Pb=0.0, X=lam)


def mmck(lam: float, mu: float, c: int, K: int) -> Dict[str, float]:
    """General M/M/c/K from the birth-death state probabilities p_0..p_K."""
    _check_rates(lam, mu)
    if c < 1 or K < c:
        raise ValueError("need c >= 1 and K >= c")
    a = lam / mu
    weights = []
    for n in range(K + 1):
        if n <= c:
            weights.append(a ** n / math.factorial(n))
        else:
            weights.append(a ** c / math.factorial(c) * (a / c) ** (n - c))
    total = sum(weights)
    p = [w / total for w in weights]
    pK = p[K]
    lam_eff = lam * (1 - pK)
    L = sum(n * pn for n, pn in enumerate(p))
    Lq = sum((n - c) * pn for n, pn in enumerate(p) if n > c)
    busy = sum(min(n, c) * pn for n, pn in enumerate(p))
    return _result(L=L, Lq=Lq, W=L / lam_eff, Wq=Lq / lam_eff,
                   U=busy / c, Pb=pK, X=lam_eff)


def tandem_mmc_delay(lam: float, mu: float, c: int, D: float) -> Dict[str, float]:
    """M/M/c CPU station followed by a fixed delay D with infinitely many servers.

    This is the Part 5 structure with post_io_returns_to_cpu = False. Each job's
    response time is its CPU-station response time plus exactly D, so only W
    and R_p90 shift by D. L, Lq, Wq, U, Pb and X stay those of the CPU station,
    because the simulator reports L and Lq for the CPU station only.
    """
    out = dict(mm1(lam, mu) if c == 1 else mmc(lam, mu, c))
    out["W"] += D
    out["R_p90"] += D
    return out


def theory_for(model: str, lam: float, S: float, c: Optional[int] = None,
               K: Optional[int] = None, D: float = 0.0) -> Dict[str, float]:
    """Dispatch by model name. S is the mean service time (s), mu = 1/S."""
    mu = 1.0 / S
    if model == "mm1":
        return mm1(lam, mu)
    if model == "mm1k":
        return mm1k(lam, mu, K)
    if model == "mminf":
        return mminf(lam, mu)
    if model == "mmnn":
        return mmnn(lam, mu, c)
    if model == "mmc":
        return mmc(lam, mu, c)
    if model == "mmck":
        return mmck(lam, mu, c, K)
    if model == "tandem":
        return tandem_mmc_delay(lam, mu, c, D)
    raise ValueError(f"unknown model: {model}")
