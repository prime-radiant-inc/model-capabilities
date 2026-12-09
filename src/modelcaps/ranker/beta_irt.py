"""Per-scope standardized Z-space Bayesian Beta-IRT ranker and invariant day-1 slot-in."""

from __future__ import annotations

import logging
import math
from collections import deque
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.linalg import LinAlgError, cho_factor, cho_solve
from scipy.optimize import minimize
from scipy.special import digamma, expit, gammaln, polygamma

from modelcaps.ranker.arena_bt import calibrate_arena_item, transform_elo
from modelcaps.schema import ObservationRecord, ScopeCalibration

logger = logging.getLogger(__name__)

_Y_LO, _Y_HI = 0.001, 0.999
_UNSAT_LO, _UNSAT_HI = 0.05, 0.95
_MU_EPS = 1e-12
_LOG_PHI_MEAN = math.log(20.0)
_LOG_PHI_MAX = math.log(100.0)
_D_VAR, _U_VAR, _V_VAR = 9.0, 0.35**2, 1.0
_MIN_ACTIVE_UNANCHORED = 5
_FRONTIER_S_MARGIN = 4.0
_EFFORT_RANK: dict[str, int] = {
    "none": 0,
    "minimal": 1,
    "low": 2,
    "medium": 3,
    "high": 4,
    "xhigh": 5,
    "max": 6,
}


@dataclass(frozen=True)
class _PreparedObs:
    op_key: tuple[str, str]
    item_key: str
    y: float


def _obs_item_key(obs: ObservationRecord) -> str:
    if obs.item_key:
        return obs.item_key
    metric = obs.metric.strip() or "score"
    return f"{obs.benchmark}|{obs.version}|{obs.dataset}|{metric}|{obs.variant_condition}|{obs.harness}"


def _clip_y(val: float) -> float:
    return min(_Y_HI, max(_Y_LO, float(val)))


def _floor_ceiling(obs: ObservationRecord, bmap: dict[str, Any] | None) -> tuple[float, float]:
    floor, ceiling = obs.metadata.get("floor"), obs.metadata.get("ceiling")
    if (floor is None or ceiling is None) and bmap is not None:
        entries = bmap.get("benchmarks") if isinstance(bmap.get("benchmarks"), dict) else bmap
        cfg = entries.get(obs.benchmark) if isinstance(entries, dict) else None
        if isinstance(cfg, dict):
            floor = cfg.get("floor") if floor is None else floor
            ceiling = cfg.get("ceiling") if ceiling is None else ceiling
    f_val = float(floor) if floor is not None else 0.0
    c_val = float(ceiling) if ceiling is not None else 1.0
    return (f_val, c_val) if c_val > f_val else (0.0, 1.0)


def _obs_to_y(
    obs: ObservationRecord,
    floor: float,
    ceiling: float,
    arena_cal: dict[str, float] | None,
) -> float | None:
    if obs.score is not None:
        return _clip_y((float(obs.score) - floor) / (ceiling - floor))
    if obs.elo is not None and arena_cal is not None:
        return transform_elo(float(obs.elo), arena_cal["mu"], arena_cal["sigma"])
    if obs.win_rate is not None:
        return _clip_y(float(obs.win_rate))
    return None


def _beta_ll_efim(
    y: np.ndarray, logit_y: np.ndarray, z: np.ndarray, d: np.ndarray, u: np.ndarray, v: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute Beta-IRT log-likelihood, score gradients, and Expected Fisher Information entries.

    Using Expected Fisher Information (EFIM) guarantees a positive-definite Laplace precision
    matrix everywhere in parameter space, eliminating indefinite-Hessian covariance explosions.
    """
    alpha, phi = np.exp(u), np.exp(v)
    eta = alpha * (z - d)
    mu = np.clip(expit(eta), _MU_EPS, 1.0 - _MU_EPS)
    a, b = np.maximum(mu * phi, _MU_EPS), np.maximum((1.0 - mu) * phi, _MU_EPS)
    log_y, log_1my = np.log(y), np.log1p(-y)
    ll = gammaln(phi) - gammaln(a) - gammaln(b) + (a - 1.0) * log_y + (b - 1.0) * log_1my

    dig_a, dig_b, dig_phi = digamma(a), digamma(b), digamma(phi)
    tri_a, tri_b, tri_phi = polygamma(1, a), polygamma(1, b), polygamma(1, phi)
    mu_1mmu = mu * (1.0 - mu)
    dl_dmu = phi * (logit_y - dig_a + dig_b)

    g_eta = dl_dmu * mu_1mmu
    g_v = phi * (dig_phi - mu * dig_a - (1.0 - mu) * dig_b + mu * log_y + (1.0 - mu) * log_1my)

    # Expected Fisher Information for (eta, v): strictly positive-definite for all (mu, phi).
    i_eta_eta = (phi**2) * (tri_a + tri_b) * (mu_1mmu**2)
    i_eta_v = phi * mu_1mmu * (a * tri_a - b * tri_b)
    i_vv = np.maximum(1e-12, (phi**2) * ((mu**2) * tri_a + ((1.0 - mu) ** 2) * tri_b - tri_phi))
    return ll, alpha, eta, g_eta, g_v, i_eta_eta, i_eta_v, i_vv


def _extract_components(edges: list[_PreparedObs]) -> list[tuple[set[tuple[str, str]], set[str]]]:
    op_items: dict[tuple[str, str], set[str]] = {}
    item_ops: dict[str, set[tuple[str, str]]] = {}
    for e in edges:
        op_items.setdefault(e.op_key, set()).add(e.item_key)
        item_ops.setdefault(e.item_key, set()).add(e.op_key)

    seen_ops: set[tuple[str, str]] = set()
    seen_items: set[str] = set()
    comps: list[tuple[set[tuple[str, str]], set[str]]] = []
    for root in sorted(op_items):
        if root in seen_ops:
            continue
        c_ops, c_items = {root}, set()
        seen_ops.add(root)
        q: deque[tuple[bool, Any]] = deque([(True, root)])
        while q:
            is_op, node = q.popleft()
            if is_op:
                for it in sorted(op_items[node]):
                    if it not in seen_items:
                        seen_items.add(it)
                        c_items.add(it)
                        q.append((False, it))
            else:
                for op in sorted(item_ops[node]):
                    if op not in seen_ops:
                        seen_ops.add(op)
                        c_ops.add(op)
                        q.append((True, op))
        comps.append((c_ops, c_items))
    return comps


def _invert_with_schur_and_jitter(
    scope: str, h_zz: np.ndarray, h_zt: np.ndarray, h_tt: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Verify PD of H_theta and Schur complement S_ZZ with minimal diagonal jitter fallback."""
    n_z, n_t = h_zz.shape[0], h_tt.shape[0]

    def _try_factor(jitter: float) -> tuple[np.ndarray, np.ndarray] | None:
        try:
            l_tt, low_tt = cho_factor(h_tt + jitter * np.eye(n_t), lower=True, check_finite=False)
            h_tt_inv = cho_solve((l_tt, low_tt), np.eye(n_t), check_finite=False)
            if n_z == 0:
                return np.zeros((0, 0), dtype=float), 0.5 * (h_tt_inv + h_tt_inv.T)
            k_mat = cho_solve((l_tt, low_tt), h_zt.T, check_finite=False)
            s_zz = (h_zz + jitter * np.eye(n_z)) - h_zt @ k_mat
            s_zz = 0.5 * (s_zz + s_zz.T)
            l_s, low_s = cho_factor(s_zz, lower=True, check_finite=False)
            sigma_zz = cho_solve((l_s, low_s), np.eye(n_z), check_finite=False)
            sigma_zz = 0.5 * (sigma_zz + sigma_zz.T)
            sigma_tt = h_tt_inv + k_mat @ sigma_zz @ k_mat.T
            return sigma_zz, 0.5 * (sigma_tt + sigma_tt.T)
        except LinAlgError:
            return None

    if (res := _try_factor(0.0)) is not None:
        return res

    full_h = np.block([[h_zz, h_zt], [h_zt.T, h_tt]]) if n_z > 0 else h_tt
    min_eig = float(np.linalg.eigvalsh(0.5 * (full_h + full_h.T))[0])
    jitter = max(1e-6, -min_eig + 1e-4)
    logger.warning("Indefinite Hessian in scope %s (min_eig=%.3e); applying jitter >= %.3e", scope, min_eig, jitter)
    for _ in range(12):
        if (res := _try_factor(jitter)) is not None:
            return res
        jitter *= 10.0
    raise LinAlgError(f"Failed to stabilize Hessian in scope {scope} at jitter={jitter:.3e}")


def _cholesky_pd(mat: np.ndarray) -> np.ndarray:
    sym = 0.5 * (mat + mat.T)
    for jitter in (0.0, 1e-10, 1e-8, 1e-6, 1e-4):
        try:
            return np.linalg.cholesky(sym + jitter * np.eye(sym.shape[0]))
        except LinAlgError:
            continue
    vals, vecs = np.linalg.eigh(sym)
    psd = (vecs * np.maximum(vals, 1e-8)) @ vecs.T
    return np.linalg.cholesky(0.5 * (psd + psd.T))


def _slot_in_se(
    c_hat: float,
    sigma_prior: float,
    item_order: list[str],
    items: dict[str, dict[str, float]],
    l_theta: np.ndarray,
    obs_pairs: list[tuple[str, float]],
) -> float:
    item_idx = {k: i for i, k in enumerate(item_order)}
    y_arr = np.array([y for _, y in obs_pairs], dtype=float)
    d_arr = np.array([items[k]["d"] for k, _ in obs_pairs], dtype=float)
    u_arr = np.array([items[k]["log_alpha"] for k, _ in obs_pairs], dtype=float)
    v_arr = np.array([items[k]["log_phi"] for k, _ in obs_pairs], dtype=float)
    _, alpha, eta, _, _, i_ee, i_ev, _ = _beta_ll_efim(
        y_arr, np.log(y_arr / (1.0 - y_arr)), np.full(len(obs_pairs), c_hat), d_arr, u_arr, v_arr
    )

    h_cc = 1.0 / (sigma_prior**2) + float(np.sum((alpha**2) * i_ee))
    if not math.isfinite(h_cc) or h_cc <= 1e-8:
        logger.warning("Non-positive slot-in H_CC=%.3e; clamping with prior floor", h_cc)
        h_cc = max(1e-6, 1.0 / (sigma_prior**2))

    # Cross-information g = -E[d^2 ll / (dc dtheta)] = [alpha^2 I_ee, -alpha eta I_ee, -alpha I_ev]
    # (signs cancel in quadratic form g^T Sigma_theta g, keeping exact alignment with joint H_zt)
    g_vec = np.zeros(3 * len(item_order), dtype=float)
    for pos, (k, _) in enumerate(obs_pairs):
        b = 3 * item_idx[k]
        g_vec[b + 0] += -(alpha[pos] ** 2) * i_ee[pos]
        g_vec[b + 1] += alpha[pos] * eta[pos] * i_ee[pos]
        g_vec[b + 2] += alpha[pos] * i_ev[pos]

    lt_g = l_theta.T @ g_vec if l_theta.size else np.zeros(0, dtype=float)
    return math.sqrt(max(1e-12, (1.0 / h_cc) + (1.0 / (h_cc**2)) * float(np.dot(lt_g, lt_g))))


def _effort_match_rank(obs_effort: str, target_effort: str) -> tuple[int, int, int]:
    """Rank candidate observations for a model's target operating effort (lower is better)."""
    if obs_effort == target_effort:
        return (0, 0, 0)
    if obs_effort == "default":
        return (1, 0, 0)
    if target_effort in _EFFORT_RANK and obs_effort in _EFFORT_RANK:
        return (2, abs(_EFFORT_RANK[obs_effort] - _EFFORT_RANK[target_effort]), -_EFFORT_RANK[obs_effort])
    return (3, 0, 0)


def fit_scope(
    scope: str,
    observations: list[ObservationRecord],
    graded_efforts: dict[str, str],
    active_models: set[str],
    anchors: tuple[tuple[str, str, float], tuple[str, str, float]] | None,
    benchmark_map: dict[str, Any] | None = None,
) -> ScopeCalibration:
    """Fit per-scope standardized Z-space Bayesian Beta-IRT and persist full calibration state."""
    anchor_map = (
        {(cid, eff.strip().lower() or "default"): float(zv) for cid, eff, zv in anchors}
        if anchors is not None
        else {}
    )

    # Calibrate strictly on independent third-party benchmarks (excluding vendor self-reports
    # and models-dev blog mirrors) so cherry-picked self-reported numbers cannot crown S tiers
    # or fabricate noisy thin scopes missing current frontier models.
    indep_obs = [
        o for o in observations if o.source != "models-dev" and not o.is_vendor_self_report
    ]
    indep_active = {
        cid
        for o in indep_obs
        if (cid := (o.canonical_model_id or o.raw_model_id).strip()) in active_models
    }
    if len(indep_active) < _MIN_ACTIVE_UNANCHORED and not anchor_map:
        return ScopeCalibration(scope=scope, status="uncalibrated", anchored=False)
    filtered_obs = indep_obs
    used_indep = True

    # Keep all explicit operating points (for multi-effort delta inspection) AND ensure each model's
    # graded_effort receives a nearest-effort fallback on items tested only at an adjacent effort.
    raw_by_key: dict[tuple[tuple[str, str], str], tuple[ObservationRecord, bool]] = {}
    by_model_item: dict[tuple[str, str], list[ObservationRecord]] = {}
    for obs in filtered_obs:
        if not (cid := (obs.canonical_model_id or obs.raw_model_id).strip()):
            continue
        item_key = _obs_item_key(obs)
        by_model_item.setdefault((cid, item_key), []).append(obs)
        raw_eff = (obs.effort or "default").strip().lower() or "default"
        is_exp = raw_eff != "default"
        eff = (
            (graded_efforts.get(cid) or "default").strip().lower() or "default"
            if raw_eff == "default" and (cid, "default") not in anchor_map
            else raw_eff
        )
        dedup_k = ((cid, eff), item_key)
        prev = raw_by_key.get(dedup_k)
        if prev is not None:
            if prev[1] and not is_exp:
                continue
            if prev[1] == is_exp and not prev[0].is_vendor_self_report and obs.is_vendor_self_report:
                continue
        raw_by_key[dedup_k] = (obs, is_exp)

    # Nearest-effort fallback into each model's graded_effort operating point when an item was
    # evaluated only at an adjacent effort (e.g., high on Terminal-Bench while graded at xhigh).
    for (cid, item_key), rows in by_model_item.items():
        target_eff = (graded_efforts.get(cid) or "default").strip().lower() or "default"
        if ((cid, target_eff), item_key) in raw_by_key:
            continue
        if (cid, target_eff) in anchor_map:
            continue
        best_obs = min(
            rows,
            key=lambda o: (
                *_effort_match_rank((o.effort or "default").strip().lower() or "default", target_eff),
                1 if o.is_vendor_self_report else 0,
            ),
        )
        raw_by_key[((cid, target_eff), item_key)] = (best_obs, False)

    # Filter out singleton items (< 2 distinct models) and stale items with too few active models
    # so retired historical benchmarks age out automatically during unattended daily recalibrations.
    item_models: dict[str, set[str]] = {}
    item_active_models: dict[str, set[str]] = {}
    for (cid, eff), item_key in raw_by_key:
        item_models.setdefault(item_key, set()).add(cid)
        target_eff = (graded_efforts.get(cid) or "default").strip().lower() or "default"
        if cid in active_models and eff == target_eff:
            item_active_models.setdefault(item_key, set()).add(cid)

    min_act_per_item = 4 if used_indep else 2
    valid_items = {
        ik
        for ik, mset in item_models.items()
        if len(mset) >= 2 and len(item_active_models.get(ik, ())) >= min_act_per_item
    }
    if not valid_items:
        valid_items = {
            ik
            for ik, mset in item_models.items()
            if len(mset) >= 2 and len(item_active_models.get(ik, ())) >= 2
        }
    raw_by_key = {k: v for k, v in raw_by_key.items() if k[1] in valid_items}

    arena_cands: dict[str, dict[tuple[str, str], float]] = {}
    for (op_key, item_key), (obs, _) in raw_by_key.items():
        if obs.score is None and obs.elo is not None:
            arena_cands.setdefault(item_key, {})[op_key] = float(obs.elo)

    arena_items: dict[str, dict[str, float]] = {}
    omitted_arena: set[str] = set()
    for item_key, op_elos in sorted(arena_cands.items()):
        graded_elos = {
            c: e for (c, ef), e in op_elos.items()
            if ef == (graded_efforts.get(c) or "default").strip().lower()
        }
        cal = calibrate_arena_item(
            graded_elos if len(graded_elos) >= 2 else {f"{c}|{ef}": v for (c, ef), v in op_elos.items()}
        )
        if cal is None:
            omitted_arena.add(item_key)
        else:
            arena_items[item_key] = {"mu": cal[0], "sigma": cal[1]}

    prepared: list[_PreparedObs] = []
    item_scales: dict[str, tuple[float, float]] = {}
    for (op_key, item_key), (obs, _) in sorted(raw_by_key.items()):
        if item_key in omitted_arena:
            continue
        floor, ceiling = _floor_ceiling(obs, benchmark_map)
        if (y := _obs_to_y(obs, floor, ceiling, arena_items.get(item_key))) is None:
            continue
        if obs.score is not None and (floor != 0.0 or ceiling != 1.0):
            item_scales[item_key] = (floor, ceiling)
        prepared.append(_PreparedObs(op_key=op_key, item_key=item_key, y=y))

    if not prepared:
        return ScopeCalibration(scope=scope, status="uncalibrated", anchored=False)

    components = _extract_components(prepared)

    def _active_count(ops: set[tuple[str, str]]) -> int:
        return len({
            cid for cid, eff in ops
            if cid in active_models
            and eff == ((graded_efforts.get(cid) or eff).strip().lower() if cid in graded_efforts else eff)
        })

    anchored, selected_comp = False, None
    if len(anchor_map) == 2:
        a_keys = list(anchor_map.keys())
        for c_ops, c_items in components:
            if a_keys[0] in c_ops and a_keys[1] in c_ops:
                selected_comp, anchored = (c_ops, c_items), True
                break

    if not anchored:
        eligible = [(ops, its) for ops, its in components if _active_count(ops) >= _MIN_ACTIVE_UNANCHORED]
        if not eligible:
            return ScopeCalibration(scope=scope, status="uncalibrated", anchored=False)
        selected_comp = max(eligible, key=lambda c: (_active_count(c[0]), len(c[0]), len(c[1]), sorted(c[0])[0]))

    comp_ops, comp_items = selected_comp
    comp_obs = [e for e in prepared if e.op_key in comp_ops and e.item_key in comp_items]
    fixed_anchors = anchor_map if anchored else {}
    free_ops = sorted(op for op in comp_ops if op not in fixed_anchors)
    item_order = sorted(comp_items)
    op_idx, item_idx = {op: i for i, op in enumerate(free_ops)}, {k: i for i, k in enumerate(item_order)}
    n_free, n_items = len(free_ops), len(item_order)

    obs_item_idx = np.array([item_idx[e.item_key] for e in comp_obs], dtype=int)
    obs_free_idx = np.array([op_idx.get(e.op_key, -1) for e in comp_obs], dtype=int)
    obs_is_free = obs_free_idx >= 0
    obs_fixed_z = np.array([fixed_anchors.get(e.op_key, 0.0) for e in comp_obs], dtype=float)
    obs_y = np.array([e.y for e in comp_obs], dtype=float)
    obs_logit_y = np.log(obs_y / (1.0 - obs_y))

    def _obj_grad(x: np.ndarray) -> tuple[float, np.ndarray]:
        z_f = x[:n_free]
        th = x[n_free:].reshape(n_items, 3)
        d, u, v = th[:, 0], th[:, 1], th[:, 2]
        z_obs = np.where(obs_is_free, z_f[np.maximum(obs_free_idx, 0)], obs_fixed_z)
        ll, alpha, eta, g_eta, g_v, _, _, _ = _beta_ll_efim(
            obs_y, obs_logit_y, z_obs, d[obs_item_idx], u[obs_item_idx], v[obs_item_idx]
        )
        nll = (
            0.5 * float(np.sum(z_f**2))
            + 0.5 * float(np.sum(d**2)) / _D_VAR
            + 0.5 * float(np.sum(u**2)) / _U_VAR
            + 0.5 * float(np.sum((v - _LOG_PHI_MEAN) ** 2)) / _V_VAR
            - float(np.sum(ll))
        )
        gz = z_f.copy()
        if np.any(obs_is_free):
            np.add.at(gz, obs_free_idx[obs_is_free], -(alpha * g_eta)[obs_is_free])
        gt = np.column_stack([d / _D_VAR, u / _U_VAR, (v - _LOG_PHI_MEAN) / _V_VAR])
        np.add.at(gt[:, 0], obs_item_idx, alpha * g_eta)
        np.add.at(gt[:, 1], obs_item_idx, -(eta * g_eta))
        np.add.at(gt[:, 2], obs_item_idx, -g_v)
        return nll, np.concatenate([gz, gt.ravel()])

    x0 = np.zeros(n_free + 3 * n_items, dtype=float)
    x0[n_free + 2 :: 3] = _LOG_PHI_MEAN
    bounds = [(-10.0, 10.0)] * n_free + [(-15.0, 15.0), (-1.0, 1.0), (-2.0, _LOG_PHI_MAX)] * n_items
    opt = minimize(_obj_grad, x0, method="L-BFGS-B", jac=True, bounds=bounds, options={"ftol": 1e-9, "gtol": 1e-5, "maxiter": 500})

    z_free_hat = opt.x[:n_free]
    th_hat = opt.x[n_free:].reshape(n_items, 3)
    d_hat, u_hat, v_hat = th_hat[:, 0], th_hat[:, 1], th_hat[:, 2]
    z_obs = np.where(obs_is_free, z_free_hat[np.maximum(obs_free_idx, 0)], obs_fixed_z)
    _, alpha, eta, _, _, i_ee, i_ev, i_vv = _beta_ll_efim(
        obs_y, obs_logit_y, z_obs, d_hat[obs_item_idx], u_hat[obs_item_idx], v_hat[obs_item_idx]
    )

    h_zz = np.eye(n_free, dtype=float)
    h_tt = np.diag(np.tile([1.0 / _D_VAR, 1.0 / _U_VAR, 1.0 / _V_VAR], n_items))
    h_zt = np.zeros((n_free, 3 * n_items), dtype=float)
    a2_i = (alpha**2) * i_ee
    a_eta_i = alpha * eta * i_ee
    a_iv = alpha * i_ev
    eta2_i = (eta**2) * i_ee
    eta_iv = eta * i_ev
    for k in range(len(comp_obs)):
        base, f_i = 3 * int(obs_item_idx[k]), int(obs_free_idx[k])
        h_tt[base + 0, base + 0] += a2_i[k]
        h_tt[base + 0, base + 1] -= a_eta_i[k]
        h_tt[base + 1, base + 0] -= a_eta_i[k]
        h_tt[base + 0, base + 2] -= a_iv[k]
        h_tt[base + 2, base + 0] -= a_iv[k]
        h_tt[base + 1, base + 1] += eta2_i[k]
        h_tt[base + 1, base + 2] += eta_iv[k]
        h_tt[base + 2, base + 1] += eta_iv[k]
        h_tt[base + 2, base + 2] += i_vv[k]
        if f_i >= 0:
            h_zz[f_i, f_i] += a2_i[k]
            h_zt[f_i, base + 0] -= a2_i[k]
            h_zt[f_i, base + 1] += a_eta_i[k]
            h_zt[f_i, base + 2] += a_iv[k]

    sigma_zz, sigma_tt = _invert_with_schur_and_jitter(scope, h_zz, h_zt, h_tt)
    z_by_op = {op: float(z_free_hat[i]) for i, op in enumerate(free_ops)} | fixed_anchors

    active_zs = [
        z_by_op[(cid, eff)]
        for cid in sorted(active_models)
        if (cid, eff := (graded_efforts.get(cid) or "default").strip().lower() or "default") in z_by_op
    ]
    scale_b = 140.0
    if anchored:
        scale_a, z_bar = 10.0, 0.0
    else:
        arr_z = np.asarray(active_zs, dtype=float)
        z_bar = float(np.mean(arr_z)) if arr_z.size else 0.0
        s_z = float(np.std(arr_z, ddof=0)) if arr_z.size else 0.0
        scale_a = 10.0 / s_z if s_z >= 1e-6 else 10.0

    mu_prior, sigma_prior, log_a = scale_b - scale_a * z_bar, scale_a, math.log(scale_a)
    items_out: dict[str, dict[str, float]] = {}
    for i, item_key in enumerate(item_order):
        entry = {"d": float(scale_b + scale_a * (d_hat[i] - z_bar)), "log_alpha": float(u_hat[i] - log_a), "log_phi": float(v_hat[i])}
        if item_key in item_scales:
            entry["floor"], entry["ceiling"] = item_scales[item_key]
        items_out[item_key] = entry

    j_diag = np.tile(np.array([scale_a, 1.0, 1.0], dtype=float), n_items)
    l_theta = _cholesky_pd((sigma_tt * j_diag[:, None]) * j_diag[None, :])

    unsat_counts: dict[tuple[str, str], int] = {}
    obs_by_op: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for e in comp_obs:
        obs_by_op.setdefault(e.op_key, []).append((e.item_key, e.y))
        if _UNSAT_LO <= e.y <= _UNSAT_HI:
            unsat_counts[e.op_key] = unsat_counts.get(e.op_key, 0) + 1

    estimates: dict[str, dict[str, Any]] = {}
    for op in sorted(comp_ops):
        cid, eff = op
        c_hat = float(scale_b + scale_a * (z_by_op[op] - z_bar))
        se = (
            float(scale_a * math.sqrt(max(1e-12, float(sigma_zz[op_idx[op], op_idx[op]]))))
            if op in op_idx
            else float(_slot_in_se(c_hat, sigma_prior, item_order, items_out, l_theta, obs_by_op[op]))
        )
        estimates[f"{cid}|{eff}"] = {
            "canonical_model_id": cid, "effort": eff, "c_hat": c_hat, "se": se, "n_unsaturated": unsat_counts.get(op, 0),
        }

    fitted_membership = sorted({cid for cid, _ in comp_ops})
    frozen_graded = {cid: (graded_efforts.get(cid) or "default").strip().lower() or "default" for cid in fitted_membership}
    active_ests = [
        estimates[f"{cid}|{frozen_graded[cid]}"]
        for cid in sorted(active_models)
        if cid in frozen_graded and f"{cid}|{frozen_graded[cid]}" in estimates
    ]
    cutoffs, leader = None, None
    if active_ests:
        c_vals = np.sort(np.array([e["c_hat"] for e in active_ests], dtype=float))
        # Tight frontier S bar: must clear BOTH the 90th percentile of the rolling 6-month active
        # cohort AND sit within 4.0 reporting points (0.4 SD) of the robust frontier ceiling
        # (2nd-highest active model when >=4 active models exist, resisting single-model noise).
        robust_top = float(c_vals[-2]) if c_vals.size >= 4 else float(c_vals[-1])
        s_cut = max(float(np.percentile(c_vals, 90)), robust_top - _FRONTIER_S_MARGIN)
        cutoffs = {
            "S": s_cut,
            "A": float(np.percentile(c_vals, 65)),
            "B": float(np.percentile(c_vals, 30)),
        }
        min_u, max_hw = (4, 6.0) if scope == "global" else (2, 8.0)
        elig = [
            e
            for e in active_ests
            if e["c_hat"] >= s_cut and e["n_unsaturated"] >= min_u and 1.645 * e["se"] <= max_hw
        ]
        if elig:
            best = max(elig, key=lambda e: e["c_hat"])
            leader = {"c_hat": float(best["c_hat"]), "se": float(best["se"])}

    l_theta_out = (np.round(np.tril(l_theta), 6) + 0.0).tolist() if l_theta.size else []
    return ScopeCalibration(
        scope=scope, status="calibrated", anchored=anchored, mu_prior=mu_prior, sigma_prior=sigma_prior,
        scale_a=scale_a, scale_b=scale_b, z_bar=z_bar, items=items_out, l_theta=l_theta_out,
        item_order=item_order, estimates=estimates, fitted_membership=fitted_membership,
        graded_efforts=frozen_graded, cutoffs=cutoffs, leader=leader, arena_items=arena_items,
    )


def slot_in_model(
    scope_cal: ScopeCalibration,
    canonical_id: str,
    effort: str,
    observations: list[ObservationRecord],
    graded_effort: str | None = None,
) -> tuple[float, float, int] | None:
    """Slot a new model operating point into a frozen calibrated scope using exact prior and L_theta."""
    if scope_cal.status != "calibrated" or not scope_cal.items:
        return None
    target_eff = (effort or "default").strip().lower() or "default"
    model_obs = [o for o in observations if (o.canonical_model_id or o.raw_model_id).strip() == canonical_id]
    if not model_obs:
        return None

    non_def = {(o.effort or "default").strip().lower() or "default" for o in model_obs} - {"default"}
    allow_remap = target_eff == (graded_effort or "").strip().lower() if graded_effort is not None else len(non_def) <= 1

    by_item: dict[str, tuple[float, tuple[int, int, int, int]]] = {}
    for obs in model_obs:
        raw_eff = (obs.effort or "default").strip().lower() or "default"
        if raw_eff != target_eff and not allow_remap:
            continue
        item_key = _obs_item_key(obs)
        if item_key not in scope_cal.items:
            continue
        cfg = scope_cal.items[item_key]
        fl, ce = float(obs.metadata.get("floor", cfg.get("floor", 0.0))), float(obs.metadata.get("ceiling", cfg.get("ceiling", 1.0)))
        if ce <= fl:
            fl, ce = 0.0, 1.0
        if (y := _obs_to_y(obs, fl, ce, scope_cal.arena_items.get(item_key))) is None:
            continue
        rank = (*_effort_match_rank(raw_eff, target_eff), 1 if obs.is_vendor_self_report else 0)
        if (prev := by_item.get(item_key)) is not None and prev[1] <= rank:
            continue
        by_item[item_key] = (y, rank)

    if not by_item:
        return None

    obs_pairs = sorted((k, y) for k, (y, _) in by_item.items())
    y_arr = np.array([y for _, y in obs_pairs], dtype=float)
    logit_y = np.log(y_arr / (1.0 - y_arr))
    d_arr = np.array([scope_cal.items[k]["d"] for k, _ in obs_pairs], dtype=float)
    u_arr = np.array([scope_cal.items[k]["log_alpha"] for k, _ in obs_pairs], dtype=float)
    v_arr = np.array([scope_cal.items[k]["log_phi"] for k, _ in obs_pairs], dtype=float)
    mu_p, sig_p = scope_cal.mu_prior, scope_cal.sigma_prior
    p_var = sig_p**2

    def _obj(x: np.ndarray) -> tuple[float, np.ndarray]:
        c_val = float(x[0])
        ll, alpha, _, g_eta, _, _, _, _ = _beta_ll_efim(y_arr, logit_y, np.full(len(obs_pairs), c_val), d_arr, u_arr, v_arr)
        return 0.5 * ((c_val - mu_p) ** 2) / p_var - float(np.sum(ll)), np.array([(c_val - mu_p) / p_var - float(np.sum(alpha * g_eta))], dtype=float)

    opt = minimize(_obj, np.array([mu_p], dtype=float), method="L-BFGS-B", jac=True, bounds=[(mu_p - 15.0 * sig_p, mu_p + 15.0 * sig_p)], options={"ftol": 1e-11, "gtol": 1e-7, "maxiter": 200})
    c_hat = float(opt.x[0])
    se = _slot_in_se(c_hat, sig_p, scope_cal.item_order, scope_cal.items, np.asarray(scope_cal.l_theta, dtype=float), obs_pairs)
    return c_hat, se, int(np.sum((y_arr >= _UNSAT_LO) & (y_arr <= _UNSAT_HI)))
