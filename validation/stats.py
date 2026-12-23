#!/usr/bin/env python3
"""validation/stats.py — bootstrap / Monte Carlo and statistical
uncertainty (plan section 7).

  (a) Trade bootstrap: 10 000 resamples with replacement, same trade
      count (44 test / 158 full period).  Primary: r_i = P&L_i / equity
      at entry, total = prod(1 + r_i) - 1.  Secondary: R-multiples
      (R_i = P&L_i / planned risk = 0.25 % of equity at entry).
  (b) Moving-block bootstrap of daily returns: block 20 trading days
      (robustness 10 and 40), 10 000 reps, Sharpe with the SAME
      methodology as the report (sqrt(252), rf = 0, ddof=1).  Blocks are
      drawn with replacement with cyclic wraparound at the end of the
      series.
  (c) Permutation null model: random entry timing, everything else
      identical to the strategy.  10 000 VALID runs, p = (k+1)/(B+1).
      INTERPRETATION DECISION (the plan does not state it explicitly):
      the sampled day is the ENTRY day (entry at its open); the signal
      day is the previous day (ATR, FX and sizing from the previous
      day — mirroring the original engine's timing).  Eligible entry
      days run from the day after the first valid SMA(50) to the last
      row.  A run is VALID when it reaches at least 40 of the 44 test
      trades; a run that hits the 8 % drawdown halt is VALID.  Sampling
      continues until 10 000 valid runs; attempts / valid / discarded
      (count + share) are reported.
      Implementation: a trade-level simulator with vectorised MTM (no
      day loop — 10 000 runs x 14 540 days would be far too slow).
      Each trade's exit (stop 1.5x ATR on Low, gap at open, or SMA exit
      signal at the next open, whichever first) is precomputed once per
      eligible entry day; the exit timing does not depend on size, so
      the precomputation is valid for every run.  Limits are evaluated
      chronologically on the trade's daily equity path (halt 8 % to the
      end of the run, daily-loss pause of new entries the next day);
      a trade whose entry day falls on a pause day is dropped (as the
      original engine drops a pending entry blocked by a pause).
  (d) Deflated Sharpe Ratio (Bailey & Lopez de Prado, 2014) with the
      DAILY Sharpe (0.34/sqrt(252)), T = 4 362, GMM/delta variance with
      a Newey-West HAC estimate of the long-run covariance of the
      moment vector (Bartlett kernel, lag 20).  N = 4 nominal (robustness
      N = 7).  Bonferroni p_adj = min(1, 4*p) as the secondary check.
  (e) Statistical power: SE_annual = SE_daily * sqrt(252),
      power = Phi(0.3 / SE_annual - 1.645) for the minimum effect
      delta = 0.3 at alpha = 0.05.

Fixed seed 20261223 for all RNGs (numpy Generator), deterministic order.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

from validation.common import SEED, TRADING_DAYS_PER_YEAR

EULER_GAMMA = 0.5772156649015329


# ---------------------------------------------------------------------------
# (a) Trade bootstrap
# ---------------------------------------------------------------------------

def trade_bootstrap(pnl_eur, equity_at_entry, reps: int = 10000,
                    seed: int = SEED, risk_pct: float = 0.0025) -> dict:
    """Bootstrap of trades (with replacement, same count).

    Returns percentiles (2.5 / 25 / 50 / 75 / 97.5) of the total
    compounded return and of the total R-multiple.
    """
    pnl = np.asarray(pnl_eur, dtype=float)
    eq = np.asarray(equity_at_entry, dtype=float)
    n = len(pnl)
    r = pnl / eq
    r_mult = pnl / (risk_pct * eq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(reps, n))
    totals = np.prod(1.0 + r[idx], axis=1) - 1.0
    totals_r = r_mult[idx].sum(axis=1)
    pct = [2.5, 25, 50, 75, 97.5]
    return {
        "n_trades": int(n),
        "reps": int(reps),
        "total_return_pct": {str(p): float(np.percentile(totals * 100.0, p))
                             for p in pct},
        "total_return_ci": (float(np.percentile(totals, 2.5)),
                            float(np.percentile(totals, 97.5))),
        "total_r_pct": {str(p): float(np.percentile(totals_r, p))
                        for p in pct},
        "total_r_ci": (float(np.percentile(totals_r, 2.5)),
                       float(np.percentile(totals_r, 97.5))),
        "mean_r": float(np.mean(r)),
    }


# ---------------------------------------------------------------------------
# (b) Moving-block bootstrap of daily returns -> Sharpe CI
# ---------------------------------------------------------------------------

def _sharpe_rows(sample: np.ndarray) -> np.ndarray:
    """Annualised Sharpe per row of a (reps, T) returns matrix."""
    mean = sample.mean(axis=1)
    std = sample.std(axis=1, ddof=1)
    out = np.where(std > 0, mean / np.where(std > 0, std, 1.0)
                   * math.sqrt(TRADING_DAYS_PER_YEAR), 0.0)
    return out


def block_bootstrap_sharpe(returns, block: int = 20, reps: int = 10000,
                           seed: int = SEED) -> dict:
    """Moving-block bootstrap (cyclic wraparound) of daily returns."""
    r = np.asarray(returns, dtype=float)
    t = len(r)
    nblocks = int(math.ceil(t / block))
    rng = np.random.default_rng(seed)
    offsets = np.arange(block)
    sharpes = np.empty(reps, dtype=float)
    batch = 500
    for start in range(0, reps, batch):
        b = min(batch, reps - start)
        starts = rng.integers(0, t, size=(b, nblocks))
        idx = (starts[:, :, None] + offsets[None, None, :]) % t
        sample = r[idx.reshape(b, -1)[:, :t]]
        sharpes[start:start + b] = _sharpe_rows(sample)
    pct = [2.5, 25, 50, 75, 97.5]
    return {
        "block": int(block),
        "reps": int(reps),
        "sharpe_pct": {str(p): float(np.percentile(sharpes, p)) for p in pct},
        "sharpe_ci": (float(np.percentile(sharpes, 2.5)),
                      float(np.percentile(sharpes, 97.5))),
    }


# ---------------------------------------------------------------------------
# (c) Permutation null model
# ---------------------------------------------------------------------------

class NullModel:
    """Precomputed exit table + vectorised trade-level simulator."""

    def __init__(self, data: pd.DataFrame, config: dict):
        self.dates = data.index
        self.n = len(data)
        self.opens = data["Open"].to_numpy(dtype=float)
        self.lows = data["Low"].to_numpy(dtype=float)
        self.closes = data["Close"].to_numpy(dtype=float)
        self.eurusd = data["eurusd"].to_numpy(dtype=float)
        self.atr = data["atr"].to_numpy(dtype=float)
        self.exit_sig = data["exit_signal"].fillna(False).to_numpy(dtype=bool)
        self.spread = float(config["spread_usd"])
        self.slippage = float(config["slippage_usd"])
        self.commission = float(config["commission_usd"])
        self.half_cost = self.spread / 2.0 + self.slippage
        self.stop_mult = float(config["stop_atr_mult"])
        self.risk_frac = float(config["risk_per_trade_pct"]) / 100.0
        self.min_size = float(config["min_position_oz"])
        self.step = float(config["position_step_oz"])
        self.max_dd = float(config["max_drawdown_pct"]) / 100.0
        self.daily_limit = float(config["daily_loss_limit_pct"]) / 100.0
        self.initial = float(config["initial_capital_eur"])
        # First valid SMA(50) row: signal days start there.
        first_sma50 = data["sma_slow"].first_valid_index()
        self.first_signal_row = int(data.index.get_loc(first_sma50))
        # Next SMA exit-signal day at or after each row (or -1).
        nxt = np.full(self.n, -1, dtype=int)
        last = -1
        for i in range(self.n - 1, -1, -1):
            if self.exit_sig[i]:
                last = i
            nxt[i] = last
        self.next_exit_sig = nxt
        self._precompute_exits()

    def _precompute_exits(self):
        """Exit (row, price, reason) for every eligible entry day."""
        n = self.n
        c = self.half_cost
        exit_row = np.full(n, -1, dtype=int)
        exit_price = np.full(n, np.nan, dtype=float)
        exit_reason = np.full(n, "", dtype=object)
        eligible = np.zeros(n, dtype=bool)
        for e in range(self.first_signal_row + 1, n):
            atr_sig = self.atr[e - 1]
            if not np.isfinite(atr_sig) or atr_sig <= 0:
                continue
            eligible[e] = True
            entry_price = self.opens[e] + c
            stop = entry_price - self.stop_mult * atr_sig
            below = self.lows[e:] <= stop
            j_stop = int(np.argmax(below)) + e if below.any() else None
            j_sig = int(self.next_exit_sig[e])
            if j_sig == -1:
                j_sig = None
            if j_stop is not None and (j_sig is None or j_stop <= j_sig):
                # Stop hit (checked before the close signal of that day).
                if self.opens[j_stop] < stop:
                    price, reason = self.opens[j_stop] - c, "gap_stop"
                else:
                    price, reason = stop - c, "stop"
                exit_row[e], exit_price[e], exit_reason[e] = j_stop, price, reason
            elif j_sig is not None:
                if j_sig <= n - 2:
                    exit_row[e] = j_sig + 1
                    exit_price[e] = self.opens[j_sig + 1] - c
                    exit_reason[e] = "signal"
                else:
                    exit_row[e] = n - 1
                    exit_price[e] = self.closes[n - 1] - c
                    exit_reason[e] = "end_of_data"
            else:
                exit_row[e] = n - 1
                exit_price[e] = self.closes[n - 1] - c
                exit_reason[e] = "end_of_data"
        self.eligible = eligible
        self.exit_row = exit_row
        self.exit_price = exit_price
        self.exit_reason = exit_reason

    def _position_size(self, equity_eur: float, entry_row: int) -> float:
        fx_sig = self.eurusd[entry_row - 1]
        atr_sig = self.atr[entry_row - 1]
        entry_price = self.opens[entry_row] + self.half_cost
        stop = entry_price - self.stop_mult * atr_sig
        risk_usd = equity_eur * self.risk_frac * fx_sig
        loss_per_oz = (entry_price - stop) + self.half_cost
        budget = risk_usd - 2.0 * self.commission
        if loss_per_oz <= 0 or budget <= 0:
            return 0.0
        size = math.floor(budget / loss_per_oz / self.step) * self.step
        size = round(size, 2)
        return size if size >= self.min_size else 0.0

    def simulate_one(self, rng: np.random.Generator, target_total: int,
                     boundary_idx: int,
                     entry_rows: list[int] | None = None) -> dict:
        """One null run: sample entries, simulate chronologically.

        ``entry_rows`` overrides the random sampling (used to validate
        the simulator against the original strategy's entries).
        """
        n = self.n
        c = self.half_cost
        if entry_rows is None:
            free = self.eligible.copy()
            accepted: list[int] = []
            while len(accepted) < target_total:
                free_idx = np.flatnonzero(free)
                if len(free_idx) == 0:
                    break
                e = int(rng.choice(free_idx))
                x = int(self.exit_row[e])
                accepted.append(e)
                free[e:x + 1] = False
            accepted.sort()
        else:
            accepted = sorted(entry_rows)
        return self._simulate_chronological(accepted, boundary_idx)

    def _simulate_chronological(self, accepted: list[int],
                                boundary_idx: int) -> dict:
        """Chronological simulation of a fixed entry-day list."""
        n = self.n
        c = self.half_cost
        realised = 0.0
        peak = float(self.initial)
        halted = False
        pause_days: set[int] = set()
        trades: list[dict] = []
        for e in accepted:
            if halted:
                break
            if e in pause_days:
                continue  # entry blocked by a daily-loss pause: dropped
            base = self.initial + realised  # flat: equity at signal close
            size = self._position_size(base, e)
            if size < self.min_size:
                continue
            x = int(self.exit_row[e])
            entry_price = self.opens[e] + c
            exit_price = float(self.exit_price[e])
            reason = str(self.exit_reason[e])
            pnl_eur = ((exit_price - entry_price) * size
                       - 2.0 * self.commission) / self.eurusd[x]
            # Daily equity path over [e, x].
            idx = np.arange(e, x + 1)
            unreal = ((self.closes[idx] - c) - entry_price) * size \
                / self.eurusd[idx] - 2.0 * self.commission / self.eurusd[idx]
            eq = base + unreal
            eq[-1] = base + pnl_eur
            prev = np.empty(len(idx), dtype=float)
            prev[0] = base
            prev[1:] = eq[:-1]
            change = eq / prev - 1.0
            run_peak = np.maximum.accumulate(
                np.concatenate([[peak], eq]))
            peak_path = run_peak[1:]
            dd = (peak_path - eq) / peak_path
            halt_pos = np.flatnonzero(dd >= self.max_dd)
            if len(halt_pos):
                h = int(halt_pos[0])
                h_row = e + h
                pnl_halt = ((self.closes[h_row] - c - entry_price) * size
                            - 2.0 * self.commission) / self.eurusd[h_row]
                realised += pnl_halt
                eq_h = self.initial + realised
                # Daily-loss events up to and including the halt day
                # (halt-day equity is the post-liquidation value).
                eq_trunc = eq[:h + 1].copy()
                eq_trunc[h] = eq_h
                prev_trunc = np.empty(h + 1, dtype=float)
                prev_trunc[0] = base
                if h > 0:
                    prev_trunc[1:] = eq_trunc[:-1]
                ch_trunc = eq_trunc / prev_trunc - 1.0
                for k in np.flatnonzero(ch_trunc <= -self.daily_limit):
                    pause_days.add(e + int(k) + 1)
                trades.append({
                    "entry_row": e, "exit_row": h_row,
                    "entry_price": entry_price,
                    "exit_price": self.closes[h_row] - c,
                    "size_oz": size, "pnl_eur": pnl_halt,
                    "exit_reason": "halt",
                })
                peak = max(peak, float(np.max(eq_trunc)))
                halted = True
                break
            for k in np.flatnonzero(change <= -self.daily_limit):
                pause_days.add(e + int(k) + 1)
            peak = max(peak, float(np.max(eq)))
            realised += pnl_eur
            trades.append({
                "entry_row": e, "exit_row": x,
                "entry_price": entry_price, "exit_price": exit_price,
                "size_oz": size, "pnl_eur": pnl_eur,
                "exit_reason": reason,
            })

        # Full daily equity curve (vectorised from the executed trades).
        realised_daily = np.zeros(n, dtype=float)
        unreal_curve = np.zeros(n, dtype=float)
        for tr in trades:
            e, x = tr["entry_row"], tr["exit_row"]
            realised_daily[x] += tr["pnl_eur"]
            if x > e:
                seg = slice(e, x)
                unreal_curve[seg] += (
                    ((self.closes[seg] - c) - tr["entry_price"])
                    * tr["size_oz"] / self.eurusd[seg]
                    - 2.0 * self.commission / self.eurusd[seg]
                )
        equity = self.initial + np.cumsum(realised_daily) + unreal_curve
        n_test = sum(1 for tr in trades if tr["exit_row"] >= boundary_idx)
        boundary_equity = float(equity[boundary_idx - 1])
        test_eq = np.concatenate([[boundary_equity], equity[boundary_idx:]])
        test_ret = test_eq[1:] / test_eq[:-1] - 1.0
        test_sharpe = float(
            (test_ret.mean() / test_ret.std(ddof=1)
             * math.sqrt(TRADING_DAYS_PER_YEAR)) if len(test_ret) > 1
            and test_ret.std(ddof=1) > 0 else 0.0)
        test_return = float(test_eq[-1] / test_eq[0] - 1.0)
        return {
            "n_trades": len(trades),
            "n_test_trades": int(n_test),
            "test_sharpe": test_sharpe,
            "test_return": test_return,
            "halted": bool(halted),
            "equity": equity,
            "trades": trades,
        }

    def run(self, target_total: int, boundary_idx: int,
            valid_runs: int = 10000, seed: int = SEED) -> dict:
        """Sample until ``valid_runs`` valid runs are collected."""
        rng = np.random.default_rng(seed)
        sharpes: list[float] = []
        returns: list[float] = []
        test_counts: list[int] = []
        attempts = 0
        discarded = 0
        while len(sharpes) < valid_runs:
            attempts += 1
            res = self.simulate_one(rng, target_total, boundary_idx)
            if res["n_test_trades"] < 40:
                discarded += 1
                continue
            sharpes.append(res["test_sharpe"])
            returns.append(res["test_return"])
            test_counts.append(res["n_test_trades"])
        sharpes_arr = np.array(sharpes)
        returns_arr = np.array(returns)
        return {
            "attempts": int(attempts),
            "valid": int(valid_runs),
            "discarded": int(discarded),
            "discarded_share": float(discarded / attempts) if attempts else 0.0,
            "sharpe_median": float(np.median(sharpes_arr)),
            "sharpe_p95": float(np.percentile(sharpes_arr, 95)),
            "sharpe_mean": float(np.mean(sharpes_arr)),
            "return_median": float(np.median(returns_arr)),
            "test_trades_median": float(np.median(test_counts)),
            "test_trades_min": int(np.min(test_counts)),
            "test_trades_max": int(np.max(test_counts)),
            "sharpes": sharpes_arr,
            "returns": returns_arr,
        }


# ---------------------------------------------------------------------------
# (d) Deflated Sharpe Ratio (GMM/delta + Newey-West HAC)
# ---------------------------------------------------------------------------

def hac_sharpe_variance(returns, lag: int = 20) -> dict:
    """GMM/delta variance of the Sharpe estimator (Lo 2002).

    Moment vector m_t = (r_t, r_t^2)'; Sharpe g(mu, nu) = mu/sqrt(nu-mu^2).
    Omega is the Newey-West HAC estimate with a Bartlett kernel, lag 20.
    Returns Var(SR_hat) in DAILY units plus the pieces (gradient, Omega,
    skewness, kurtosis, and the IID special-case variance).
    """
    r = np.asarray(returns, dtype=float)
    t = len(r)
    mu = float(np.mean(r))
    nu = float(np.mean(r ** 2))
    sigma2 = nu - mu ** 2
    sigma = math.sqrt(sigma2)
    sr_daily = mu / sigma
    m = np.column_stack([r, r ** 2])
    dm = m - m.mean(axis=0)
    gamma0 = dm.T @ dm / t
    omega = gamma0.copy()
    for j in range(1, lag + 1):
        gj = dm[j:].T @ dm[:-j] / t
        w = 1.0 - j / (lag + 1)
        omega += w * (gj + gj.T)
    grad = np.array([(sigma2 + mu ** 2) / sigma ** 3,
                     -mu / (2.0 * sigma ** 3)])
    var = float((1.0 / t) * grad @ omega @ grad)
    # IID special case (Lo 2002): Var = (1/T)[1 - g3*SR + (g4-1)/4 * SR^2].
    mean_c = mu
    m2 = float(np.mean((r - mean_c) ** 2))
    m3 = float(np.mean((r - mean_c) ** 3))
    m4 = float(np.mean((r - mean_c) ** 4))
    skew = m3 / m2 ** 1.5
    kurt = m4 / m2 ** 2  # kurtosis, not excess
    var_iid = float((1.0 / t) * (1.0 - skew * sr_daily
                                 + (kurt - 1.0) / 4.0 * sr_daily ** 2))
    return {
        "T": int(t),
        "mu": mu,
        "nu": nu,
        "sigma": sigma,
        "sr_daily": float(sr_daily),
        "gradient": grad,
        "omega": omega,
        "var_hac": var,
        "se_daily": math.sqrt(var),
        "skewness": float(skew),
        "kurtosis": float(kurt),
        "var_iid": var_iid,
        "se_iid": math.sqrt(var_iid),
    }


def deflated_sharpe_ratio(sr_daily: float, se_daily: float,
                          n_trials: int) -> dict:
    """DSR = Phi((SR_hat - SR0) / sqrt(Var(SR_hat)))."""
    var = se_daily ** 2
    se = se_daily
    sr0 = se * ((1.0 - EULER_GAMMA) * norm.ppf(1.0 - 1.0 / n_trials)
                + EULER_GAMMA * norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    dsr = float(norm.cdf((sr_daily - sr0) / se)) if se > 0 else 0.0
    return {"sr0": float(sr0), "dsr": dsr, "n_trials": int(n_trials)}


def statistical_power(se_daily: float, delta: float = 0.3,
                      alpha: float = 0.05) -> dict:
    """Power to detect the minimum effect delta (annualised Sharpe).

    SE_annual = SE_daily * sqrt(252); power = Phi(delta/SE_annual - z).
    """
    se_annual = se_daily * math.sqrt(TRADING_DAYS_PER_YEAR)
    z = float(norm.ppf(1.0 - alpha))
    power = float(norm.cdf(delta / se_annual - z)) if se_annual > 0 else 0.0
    return {
        "se_daily": float(se_daily),
        "se_annual": float(se_annual),
        "power": power,
        "delta": float(delta),
        "alpha": float(alpha),
    }
