"""Statistical utilities for Part 7 validation and analysis.

Implemented with Python standard library only so the analysis pipeline runs in
any Python 3.10+ environment without requiring SciPy or NumPy.

Definitions of symbols used across this module:
    n          : number of independent replications (or samples)
    alpha      : significance level, alpha = 1 - confidence (e.g., 0.05 for 95% CI)
    df (nu)    : degrees of freedom (n - 1 for single/paired sample; Welch-Satterthwaite
                 effective df for unpaired two-sample comparison)
    t_crit     : two-sided Student-t critical value t_{1 - alpha/2, df}
    HW         : confidence interval half-width = t_crit * s / sqrt(n)
    RHW        : relative half-width = HW / |mean|
    CV         : sample coefficient of variation = s / mean
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Regularized incomplete beta function & Student-t quantile (pure stdlib)
# ---------------------------------------------------------------------------
def _betacf(a: float, b: float, x: float) -> float:
    """Evaluate continued fraction for incomplete beta function via Lentz's method."""
    max_iter = 200
    eps = 3.0e-14
    fpmin = 1.0e-300

    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d

    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break

    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b) for 0 <= x <= 1, a > 0, b > 0."""
    if x < 0.0 or x > 1.0:
        raise ValueError(f"x must be in [0, 1], got {x}")
    if a <= 0.0 or b <= 0.0:
        raise ValueError(f"a and b must be > 0, got a={a}, b={b}")
    if x == 0.0:
        return 0.0
    if x == 1.0:
        return 1.0

    ln_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    bt = math.exp(ln_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_cdf(t_val: float, df: float) -> float:
    """Cumulative distribution function of Student's t distribution with df > 0."""
    if df <= 0.0 or not math.isfinite(df):
        raise ValueError(f"df must be finite and > 0, got {df}")
    if t_val == 0.0:
        return 0.5
    x = df / (df + t_val * t_val)
    ib = betainc(0.5 * df, 0.5, x)
    if t_val > 0.0:
        return 1.0 - 0.5 * ib
    return 0.5 * ib


def t_ppf(p: float, df: float) -> float:
    """Inverse CDF (quantile) of Student's t distribution with df > 0.

    Accurate to ~1e-12 across all df > 0 (including non-integer Welch df).
    """
    if not (0.0 < p < 1.0):
        raise ValueError(f"p must be strictly in (0, 1), got {p}")
    if df <= 0.0:
        raise ValueError(f"df must be > 0, got {df}")
    if math.isinf(df):
        return normal_ppf(p)
    if p == 0.5:
        return 0.0
    if p < 0.5:
        return -t_ppf(1.0 - p, df)

    # Exact closed form for df = 1 (Cauchy) and df = 2
    if df == 1.0:
        return math.tan(math.pi * (p - 0.5))
    if df == 2.0:
        u = 2.0 * p - 1.0
        return math.sqrt(2.0) * u / math.sqrt(1.0 - u * u)

    # Target: I_x(df/2, 1/2) = q = 2*(1 - p), where x = df / (df + t^2) in (0, 1)
    q = 2.0 * (1.0 - p)
    a = 0.5 * df
    b = 0.5
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if mid == lo or mid == hi:
            break
        val = betainc(a, b, mid)
        if val < q:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-14 * max(1.0, mid):
            break
    x = 0.5 * (lo + hi)
    return math.sqrt(df * (1.0 - x) / x)


def normal_ppf(p: float) -> float:
    """Inverse standard normal CDF via Acklam's rational approximation (~1e-9)."""
    if not (0.0 < p < 1.0):
        raise ValueError(f"p must be in (0, 1), got {p}")
    if p < 0.5:
        return -normal_ppf(1.0 - p)
    if p == 0.5:
        return 0.0

    # Bisection on erfc for exact double-precision consistency
    lo, hi = 0.0, 10.0
    while 0.5 * math.erfc(-hi / math.sqrt(2.0)) < p:
        hi *= 2.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        cdf = 0.5 * math.erfc(-mid / math.sqrt(2.0))
        if cdf < p:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13:
            break
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# Basic descriptive statistics & replication confidence intervals
# ---------------------------------------------------------------------------
def finite_values(values: Iterable[Optional[float]]) -> List[float]:
    """Filter out None and non-finite (NaN/inf) values."""
    out: List[float] = []
    for v in values:
        if v is None:
            continue
        fv = float(v)
        if math.isfinite(fv):
            out.append(fv)
    return out


def nearest_rank(sorted_vals: Sequence[float], q: float) -> float:
    """Nearest-rank quantile matching loadgen/summarize.py and simulation/co_engine.py."""
    if not sorted_vals:
        return math.nan
    k = max(1, math.ceil(q * len(sorted_vals)))
    return float(sorted_vals[min(k - 1, len(sorted_vals) - 1)])


def sample_mean_std(values: Sequence[float]) -> Tuple[float, float]:
    """Return (mean, sample_std) with ddof=1; std is NaN if n < 2."""
    n = len(values)
    if n == 0:
        return math.nan, math.nan
    mean = sum(values) / n
    if n < 2:
        return mean, math.nan
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    return mean, math.sqrt(max(0.0, var))


def mean_cv(values: Sequence[float]) -> Tuple[float, float]:
    """Return (mean, CV = sample_std / mean)."""
    mean, std = sample_mean_std(values)
    if not math.isfinite(mean) or not math.isfinite(std) or mean <= 0.0:
        return mean, math.nan
    return mean, std / mean


@dataclass(frozen=True)
class CIResult:
    """Summary of a replication mean and two-sided Student-t confidence interval."""

    n: int
    mean: float
    std: float
    ci_halfwidth: Optional[float]
    ci_low: Optional[float]
    ci_high: Optional[float]
    rel_halfwidth: Optional[float]
    confidence: float


def mean_ci(values: Iterable[Optional[float]], confidence: float = 0.95) -> CIResult:
    """Compute sample mean and two-sided Student-t CI over finite replication values."""
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")
    vals = finite_values(values)
    n = len(vals)
    if n == 0:
        return CIResult(0, math.nan, math.nan, None, None, None, None, confidence)
    mean, std = sample_mean_std(vals)
    if n < 2:
        return CIResult(n, mean, math.nan, None, None, None, None, confidence)

    t_crit = t_ppf(0.5 * (1.0 + confidence), n - 1)
    hw = t_crit * std / math.sqrt(n)
    rhw = (hw / abs(mean)) if abs(mean) > 0.0 else None
    return CIResult(
        n=n,
        mean=mean,
        std=std,
        ci_halfwidth=hw,
        ci_low=mean - hw,
        ci_high=mean + hw,
        rel_halfwidth=rhw,
        confidence=confidence,
    )


# ---------------------------------------------------------------------------
# Two-sample / paired difference confidence intervals for validation
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DiffCIResult:
    """Difference CI for (sim - meas) via paired-t (CRN) or Welch-Satterthwaite t."""

    method: str  # "paired_t" | "welch_t" | "insufficient"
    n_sim: int
    n_meas: int
    diff_mean: float
    df: Optional[float]
    ci_halfwidth: Optional[float]
    ci_low: Optional[float]
    ci_high: Optional[float]
    zero_in_ci: Optional[bool]
    p_value: Optional[float]


def paired_diff_ci(
    sim_vals: Sequence[float],
    meas_vals: Sequence[float],
    confidence: float = 0.95,
) -> DiffCIResult:
    """Paired-t CI on d_i = sim_i - meas_i (for Common Random Numbers matched by seed)."""
    pairs = [
        (float(s), float(m))
        for s, m in zip(sim_vals, meas_vals)
        if math.isfinite(s) and math.isfinite(m)
    ]
    n = len(pairs)
    if n == 0:
        return DiffCIResult("insufficient", 0, 0, math.nan, None, None, None, None, None, None)
    diffs = [s - m for s, m in pairs]
    mean_d, std_d = sample_mean_std(diffs)
    if n < 2:
        return DiffCIResult("insufficient", n, n, mean_d, None, None, None, None, None, None)

    df = float(n - 1)
    se = std_d / math.sqrt(n)
    if se == 0.0:
        zero_in = abs(mean_d) == 0.0
        p_val = 1.0 if zero_in else 0.0
        return DiffCIResult("paired_t", n, n, mean_d, df, 0.0, mean_d, mean_d, zero_in, p_val)

    t_crit = t_ppf(0.5 * (1.0 + confidence), df)
    hw = t_crit * se
    lo, hi = mean_d - hw, mean_d + hw
    t_stat = abs(mean_d) / se
    p_val = 2.0 * (1.0 - t_cdf(t_stat, df))
    return DiffCIResult(
        method="paired_t",
        n_sim=n,
        n_meas=n,
        diff_mean=mean_d,
        df=df,
        ci_halfwidth=hw,
        ci_low=lo,
        ci_high=hi,
        zero_in_ci=(lo <= 0.0 <= hi),
        p_value=p_val,
    )


def welch_diff_ci(
    sim_vals: Iterable[Optional[float]],
    meas_vals: Iterable[Optional[float]],
    confidence: float = 0.95,
) -> DiffCIResult:
    """Welch-Satterthwaite two-sample t-CI on (mean_sim - mean_meas)."""
    sv = finite_values(sim_vals)
    mv = finite_values(meas_vals)
    ns, nm = len(sv), len(mv)
    if ns == 0 or nm == 0:
        return DiffCIResult("insufficient", ns, nm, math.nan, None, None, None, None, None, None)
    ms, ss = sample_mean_std(sv)
    mm, sm = sample_mean_std(mv)
    diff = ms - mm
    if ns < 2 or nm < 2:
        return DiffCIResult("insufficient", ns, nm, diff, None, None, None, None, None, None)

    vs = (ss * ss) / ns
    vm = (sm * sm) / nm
    se2 = vs + vm
    if se2 == 0.0:
        zero_in = abs(diff) == 0.0
        p_val = 1.0 if zero_in else 0.0
        return DiffCIResult(
            "welch_t", ns, nm, diff, float(ns + nm - 2), 0.0, diff, diff, zero_in, p_val
        )

    denom = (vs * vs) / (ns - 1) + (vm * vm) / (nm - 1)
    df = (se2 * se2) / denom if denom > 0.0 else float(ns + nm - 2)
    se = math.sqrt(se2)
    t_crit = t_ppf(0.5 * (1.0 + confidence), df)
    hw = t_crit * se
    lo, hi = diff - hw, diff + hw
    t_stat = abs(diff) / se
    p_val = 2.0 * (1.0 - t_cdf(t_stat, df))
    return DiffCIResult(
        method="welch_t",
        n_sim=ns,
        n_meas=nm,
        diff_mean=diff,
        df=df,
        ci_halfwidth=hw,
        ci_low=lo,
        ci_high=hi,
        zero_in_ci=(lo <= 0.0 <= hi),
        p_value=p_val,
    )


def intervals_overlap(
    a_low: Optional[float],
    a_high: Optional[float],
    b_low: Optional[float],
    b_high: Optional[float],
) -> Optional[bool]:
    """Return True if [a_low, a_high] intersects [b_low, b_high], else False (None if incomplete)."""
    vals = (a_low, a_high, b_low, b_high)
    if any(v is None or not math.isfinite(v) for v in vals):
        return None
    return max(a_low, b_low) <= min(a_high, b_high)  # type: ignore[type-var]


def relative_error_pct(sim_val: float, meas_val: float) -> Tuple[float, float]:
    """Return (signed_rel_err_pct, abs_rel_err_pct) relative to meas_val."""
    if not (math.isfinite(sim_val) and math.isfinite(meas_val)) or meas_val == 0.0:
        return math.nan, math.nan
    signed = 100.0 * (sim_val - meas_val) / meas_val
    return signed, abs(signed)
