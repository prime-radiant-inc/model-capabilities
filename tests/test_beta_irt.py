import logging
import math

import numpy as np
import pytest
from scipy.stats import spearmanr

from modelcaps.ranker.arena_bt import calibrate_arena_item, transform_elo
from modelcaps.ranker.beta_irt import (
    _invert_with_schur_and_jitter,
    fit_scope,
    slot_in_model,
)
from modelcaps.schema import ObservationRecord, ScopeCalibration


def _sigmoid(x: float) -> float:
    if x >= 0.0:
        return 1.0 / (1.0 + math.exp(-x))
    ex = math.exp(x)
    return ex / (1.0 + ex)


def _make_synthetic_panel(
    true_z: dict[tuple[str, str], float],
    item_params: list[tuple[str, float, float, float]],
    seed: int = 42,
    noise_sd: float = 0.01,
) -> list[ObservationRecord]:
    rng = np.random.default_rng(seed)
    observations: list[ObservationRecord] = []
    for (cid, eff), z in true_z.items():
        for bname, d_b, alpha_b, _phi_b in item_params:
            mu = _sigmoid(alpha_b * (z - d_b))
            noise = float(rng.normal(0.0, noise_sd)) if noise_sd > 0 else 0.0
            score = min(0.999, max(0.001, mu + noise))
            observations.append(
                ObservationRecord(
                    raw_model_id=cid,
                    canonical_model_id=cid,
                    benchmark=bname,
                    metric="accuracy",
                    effort=eff,
                    score=score,
                    source="epoch-ai",
                    item_key=f"{bname}|default|default|accuracy|default|none",
                )
            )
    return observations


def test_anchored_fit_recovers_latent_order_and_scales_anchors_to_130_150():
    anchor_lo = ("anthropic/claude-3-5-sonnet-20241022", "default")
    anchor_hi = ("openai/gpt-5", "high")

    true_z: dict[tuple[str, str], float] = {
        anchor_lo: -1.0,
        anchor_hi: 1.0,
    }
    zs = np.linspace(-2.0, 2.0, 23)
    for i, z in enumerate(zs):
        true_z[(f"synth/model-{i:02d}", "high")] = float(z)

    rng = np.random.default_rng(7)
    items = [
        (f"Bench-{j:02d}", float(d), float(a), 40.0)
        for j, (d, a) in enumerate(
            zip(np.linspace(-1.5, 1.5, 10), rng.uniform(1.2, 2.2, size=10), strict=True)
        )
    ]
    obs = _make_synthetic_panel(true_z, items, seed=42, noise_sd=0.015)

    graded_efforts = {cid: eff for cid, eff in true_z}
    active_models = {cid for cid, _ in true_z}
    anchors = (
        (anchor_lo[0], anchor_lo[1], -1.0),
        (anchor_hi[0], anchor_hi[1], 1.0),
    )

    cal = fit_scope("software_eng", obs, graded_efforts, active_models, anchors=anchors)
    ScopeCalibration.model_validate(cal.model_dump())

    assert cal.status == "calibrated"
    assert cal.anchored is True
    assert cal.scale_a == pytest.approx(10.0)
    assert cal.scale_b == pytest.approx(140.0)
    assert cal.z_bar == pytest.approx(0.0)
    assert cal.mu_prior == pytest.approx(140.0)
    assert cal.sigma_prior == pytest.approx(10.0)

    assert cal.estimates[f"{anchor_lo[0]}|{anchor_lo[1]}"]["c_hat"] == pytest.approx(130.0)
    assert cal.estimates[f"{anchor_hi[0]}|{anchor_hi[1]}"]["c_hat"] == pytest.approx(150.0)

    true_vec = []
    est_vec = []
    for (cid, eff), z in true_z.items():
        est = cal.estimates[f"{cid}|{eff}"]
        assert math.isfinite(est["se"]) and est["se"] > 0.0
        true_vec.append(z)
        est_vec.append(est["c_hat"])

    l_theta = np.asarray(cal.l_theta, dtype=float)
    assert np.allclose(l_theta, np.round(l_theta, 6), atol=0.0, rtol=0.0)
    assert np.all(np.triu(l_theta, k=1) == 0.0)
    for row in cal.l_theta:
        for val in row:
            assert val == round(val, 6)

    rho = spearmanr(true_vec, est_vec).statistic
    assert rho > 0.98


def test_unconstrained_jacobian_and_day1_twin_parity():
    # Active cohort sits higher than historical models so active z_bar != 0 and scale_a != 10.0.
    true_z: dict[tuple[str, str], float] = {}
    hist_zs = np.linspace(-2.0, -0.3, 10)
    for i, z in enumerate(hist_zs):
        true_z[(f"synth/hist-{i:02d}", "high")] = float(z)
    active_zs = np.linspace(0.1, 1.9, 15)
    for i, z in enumerate(active_zs):
        cid = "synth/model-x" if i == 7 else f"synth/model-{i:02d}"
        true_z[(cid, "high")] = float(z)

    items = [
        (f"Bench-{j:02d}", float(d), 1.6, 35.0)
        for j, d in enumerate(np.linspace(-1.5, 1.5, 10))
    ]
    obs = _make_synthetic_panel(true_z, items, seed=99, noise_sd=0.015)
    graded_efforts = {cid: eff for cid, eff in true_z}
    active_models = {cid for cid, _ in true_z if not cid.startswith("synth/hist-")}

    cal_full = fit_scope("architecture", obs, graded_efforts, active_models, anchors=None)
    assert cal_full.status == "calibrated"
    assert cal_full.anchored is False
    assert abs(cal_full.z_bar) > 0.1
    assert abs(cal_full.scale_a - 10.0) > 0.5

    # (a) Exact twin slotted into full cohort recovers identical C_hat.
    x_est = cal_full.estimates["synth/model-x|high"]
    twin_obs = [
        o.model_copy(update={"raw_model_id": "synth/model-x-twin", "canonical_model_id": "synth/model-x-twin"})
        for o in obs
        if o.canonical_model_id == "synth/model-x"
    ]
    twin_res = slot_in_model(cal_full, "synth/model-x-twin", "high", twin_obs)
    assert twin_res is not None
    c_twin, se_twin, n_unsat_twin = twin_res
    assert abs(c_twin - x_est["c_hat"]) < 0.05
    assert n_unsat_twin == x_est["n_unsaturated"]
    assert math.isfinite(se_twin) and se_twin > 0.0

    # (b) Leave-one-out recalibration vs day-1 slot-in parity within < 0.5 points.
    obs_no_x = [o for o in obs if o.canonical_model_id != "synth/model-x"]
    cal_no_x = fit_scope(
        "architecture",
        obs_no_x,
        {k: v for k, v in graded_efforts.items() if k != "synth/model-x"},
        active_models - {"synth/model-x"},
        anchors=None,
    )
    x_obs = [o for o in obs if o.canonical_model_id == "synth/model-x"]
    loo_res = slot_in_model(cal_no_x, "synth/model-x", "high", x_obs)
    assert loo_res is not None
    c_loo, se_loo, _ = loo_res
    assert abs(c_loo - x_est["c_hat"]) < 0.5
    assert math.isfinite(se_loo) and se_loo > 0.0

    # (c) Verify joint item covariance strictly exceeds block-diagonal-only variance when items correlate.
    l_theta = np.asarray(cal_full.l_theta, dtype=float)
    sigma_theta = l_theta @ l_theta.T
    # Zero out off-diagonal 3x3 item blocks to isolate block-diagonal item uncertainty.
    n_items = len(cal_full.item_order)
    sigma_block = np.zeros_like(sigma_theta)
    for b_idx in range(n_items):
        sl = slice(3 * b_idx, 3 * b_idx + 3)
        sigma_block[sl, sl] = sigma_theta[sl, sl]

    # Reconstruct EFIM g and H_CC from persisted items at c_twin to compare joint vs block-diagonal SE.
    from scipy.special import polygamma

    h_cc = 1.0 / (cal_full.sigma_prior**2)
    g_vec = np.zeros(3 * n_items, dtype=float)
    item_idx = {k: i for i, k in enumerate(cal_full.item_order)}
    for o in twin_obs:
        k = o.item_key
        assert k is not None
        p = cal_full.items[k]
        d_c, log_a_c, log_phi = p["d"], p["log_alpha"], p["log_phi"]
        alpha = math.exp(log_a_c)
        phi = math.exp(log_phi)
        eta = alpha * (c_twin - d_c)
        mu = _sigmoid(eta)
        a_param, b_param = mu * phi, (1.0 - mu) * phi
        tri_a, tri_b = polygamma(1, a_param), polygamma(1, b_param)
        mu1 = mu * (1.0 - mu)
        i_ee = (phi**2) * (tri_a + tri_b) * (mu1**2)
        i_ev = phi * mu1 * (a_param * tri_a - b_param * tri_b)

        h_cc += (alpha**2) * i_ee
        idx = item_idx[k]
        g_vec[3 * idx + 0] = -(alpha**2) * i_ee
        g_vec[3 * idx + 1] = alpha * eta * i_ee
        g_vec[3 * idx + 2] = alpha * i_ev

    var_joint_expected = 1.0 / h_cc + (1.0 / (h_cc**2)) * float(g_vec @ sigma_theta @ g_vec)
    var_block_expected = 1.0 / h_cc + (1.0 / (h_cc**2)) * float(g_vec @ sigma_block @ g_vec)
    assert se_twin == pytest.approx(math.sqrt(var_joint_expected), rel=1e-6)
    assert se_twin > math.sqrt(var_block_expected)


def test_disconnected_components_and_sparse_uncalibrated_scope():
    # (a) Disconnected anchor components -> main component only (>=5 active models), unanchored.
    comp_a_z = {
        ("anthropic/claude-3-5-sonnet-20241022", "default"): -1.0,
        ("synth/a1", "default"): -0.5,
        ("synth/a2", "default"): 0.0,
        ("synth/a3", "default"): 0.4,
        ("synth/a4", "default"): 0.8,
        ("synth/a5", "default"): 1.2,
    }
    comp_b_z = {
        ("openai/gpt-5", "high"): 1.0,
        ("synth/b1", "high"): 0.2,
        ("synth/b2", "high"): -0.3,
    }
    items_a = [(f"ItemA-{j}", float(d), 1.5, 30.0) for j, d in enumerate([-0.6, 0.0, 0.6])]
    items_b = [(f"ItemB-{j}", float(d), 1.5, 30.0) for j, d in enumerate([-0.4, 0.4])]
    obs = _make_synthetic_panel(comp_a_z, items_a, seed=11) + _make_synthetic_panel(
        comp_b_z, items_b, seed=12
    )

    graded_efforts = {cid: eff for cid, eff in {**comp_a_z, **comp_b_z}}
    active_models = set(graded_efforts.keys()) | {"synth/zero-evidence"}
    graded_efforts["synth/zero-evidence"] = "default"
    anchors = (
        ("anthropic/claude-3-5-sonnet-20241022", "default", -1.0),
        ("openai/gpt-5", "high", 1.0),
    )

    cal = fit_scope("cybersecurity", obs, graded_efforts, active_models, anchors=anchors)
    assert cal.status == "calibrated"
    assert cal.anchored is False
    assert set(cal.fitted_membership) == {cid for cid, _ in comp_a_z}
    assert "openai/gpt-5|high" not in cal.estimates
    assert "synth/zero-evidence" not in cal.fitted_membership

    # Model with observations only on excluded component items gets None from slot_in_model.
    excluded_obs = [
        ObservationRecord(
            raw_model_id="new/disjoint",
            canonical_model_id="new/disjoint",
            benchmark="ItemB-0",
            metric="accuracy",
            effort="default",
            score=0.7,
            source="epoch-ai",
            item_key="ItemB-0|default|default|accuracy|default|none",
        )
    ]
    assert slot_in_model(cal, "new/disjoint", "default", excluded_obs) is None

    # (b) 4-model unanchored domain -> uncalibrated.
    small_z = {f"synth/s{i}": (i - 1.5) * 0.6 for i in range(4)}
    small_obs = _make_synthetic_panel(
        {(cid, "default"): z for cid, z in small_z.items()},
        items_a,
        seed=13,
    )
    uncal = fit_scope(
        "regulated_domains",
        small_obs,
        {cid: "default" for cid in small_z},
        set(small_z.keys()),
        anchors=None,
    )
    assert uncal.status == "uncalibrated"
    assert uncal.cutoffs is None
    assert uncal.leader is None
    assert uncal.estimates == {}
    assert slot_in_model(uncal, "new/any", "default", small_obs) is None


def test_indefinite_hessian_jitter_guard_produces_finite_positive_se(caplog: pytest.LogCaptureFixture):
    # Extreme inverted saturated observations on a sparse panel create negative likelihood curvature.
    models = [f"synth/ext-{i}" for i in range(6)]
    obs: list[ObservationRecord] = []
    # Item 0: normal ordering
    scores_0 = [0.10, 0.25, 0.45, 0.60, 0.78, 0.90]
    # Item 1 & 2: extreme saturated inverted/U-shaped bimodal patterns pushing curvature negative
    scores_1 = [0.999, 0.001, 0.999, 0.001, 0.999, 0.001]
    scores_2 = [0.999, 0.999, 0.001, 0.001, 0.999, 0.001]

    for idx, cid in enumerate(models):
        for b_idx, sc in enumerate((scores_0[idx], scores_1[idx], scores_2[idx])):
            obs.append(
                ObservationRecord(
                    raw_model_id=cid,
                    canonical_model_id=cid,
                    benchmark=f"ExtBench-{b_idx}",
                    metric="accuracy",
                    effort="default",
                    score=sc,
                    source="epoch-ai",
                    item_key=f"ExtBench-{b_idx}|default|default|accuracy|default|none",
                )
            )

    with caplog.at_level(logging.WARNING):
        cal = fit_scope(
            "science_math",
            obs,
            {m: "default" for m in models},
            set(models),
            anchors=None,
        )

    assert cal.status == "calibrated"
    assert len(cal.estimates) == len(models)
    for est in cal.estimates.values():
        assert math.isfinite(est["c_hat"])
        assert math.isfinite(est["se"]) and est["se"] > 0.0

    l_theta = np.asarray(cal.l_theta, dtype=float)
    assert np.all(np.isfinite(l_theta))
    sigma_theta = l_theta @ l_theta.T
    eigvals = np.linalg.eigvalsh(sigma_theta)
    assert np.all(eigvals > 0.0)

    # Directly verify the Cholesky PD guard recovers finite PD covariances on an indefinite Hessian.
    h_zz = np.array([[1.0, 0.0], [0.0, -0.5]])
    h_zt = np.array([[0.3, 0.1, 0.0], [0.2, -0.4, 0.1]])
    h_tt = np.diag([2.0, -0.25, 1.5])
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        sigma_zz, sigma_tt = _invert_with_schur_and_jitter("sparse_test", h_zz, h_zt, h_tt)
    assert "Indefinite Hessian" in caplog.text
    assert np.all(np.isfinite(sigma_zz)) and np.all(np.linalg.eigvalsh(sigma_zz) > 0.0)
    assert np.all(np.isfinite(sigma_tt)) and np.all(np.linalg.eigvalsh(sigma_tt) > 0.0)


def test_arena_singleton_or_tied_cohort_returns_none():
    assert calibrate_arena_item({}) is None
    assert calibrate_arena_item({"openai/gpt-5": 1520.0}) is None
    assert calibrate_arena_item({"openai/gpt-5": 1500.0, "anthropic/claude-opus-5": 1500.0}) is None
    assert calibrate_arena_item({"a/1": 1400.0, "b/2": 1400.0 + 1e-8}) is None

    cal = calibrate_arena_item({"a/1": 1200.0, "b/2": 1400.0, "c/3": 1600.0})
    assert cal is not None
    mu, sigma = cal
    assert mu == pytest.approx(1400.0)
    assert sigma > 1e-6
    y_lo = transform_elo(500.0, mu, sigma)
    y_mid = transform_elo(1400.0, mu, sigma)
    y_hi = transform_elo(2500.0, mu, sigma)
    assert 0.001 <= y_lo < y_mid < y_hi <= 0.999
    assert y_mid == pytest.approx(0.5)

    # Tied Arena item inside fit_scope must be omitted cleanly without NaNs.
    base_z = {f"synth/m{i}": -1.0 + 0.4 * i for i in range(6)}
    items = [(f"Acc-{j}", -0.5 + 0.5 * j, 1.5, 30.0) for j in range(3)]
    obs = _make_synthetic_panel({(cid, "default"): z for cid, z in base_z.items()}, items, seed=21)
    for cid in base_z:
        obs.append(
            ObservationRecord(
                raw_model_id=cid,
                canonical_model_id=cid,
                benchmark="DesignArena website",
                metric="elo",
                effort="default",
                elo=1500.0,
                source="openrouter",
                item_key="DesignArena website|default|default|elo|default|none",
            )
        )
    scope_cal = fit_scope(
        "ui_visual",
        obs,
        {cid: "default" for cid in base_z},
        set(base_z.keys()),
        anchors=None,
    )
    assert scope_cal.status == "calibrated"
    assert "DesignArena website|default|default|elo|default|none" not in scope_cal.arena_items
    assert "DesignArena website|default|default|elo|default|none" not in scope_cal.items


def test_multi_effort_models_do_not_inflate_cohort_stats():
    items = [(f"Bench-{j}", float(d), 1.6, 35.0) for j, d in enumerate(np.linspace(-1.0, 1.0, 10))]

    # (a) 1 model at 5 efforts + 3 single-effort models = 4 active models -> MUST stay uncalibrated (< 5).
    four_models_ops: dict[tuple[str, str], float] = {
        ("openai/gpt-5", "minimal"): -1.2,
        ("openai/gpt-5", "low"): -0.5,
        ("openai/gpt-5", "medium"): 0.2,
        ("openai/gpt-5", "high"): 0.9,
        ("openai/gpt-5", "xhigh"): 1.6,
        ("synth/m1", "default"): -0.8,
        ("synth/m2", "default"): 0.0,
        ("synth/m3", "default"): 0.7,
    }
    obs_four = _make_synthetic_panel(four_models_ops, items, seed=31, noise_sd=0.005)
    graded_four = {
        "openai/gpt-5": "high",
        "synth/m1": "default",
        "synth/m2": "default",
        "synth/m3": "default",
    }
    uncal = fit_scope("terminal_ops", obs_four, graded_four, set(graded_four.keys()), anchors=None)
    assert uncal.status == "uncalibrated"

    # (b) 10 active models with multi-effort openai/gpt-5: cohort stats & leader use ONLY graded_effort rows.
    six_models_ops: dict[tuple[str, str], float] = {
        ("openai/gpt-5", "minimal"): -1.2,
        ("openai/gpt-5", "low"): -0.4,
        ("openai/gpt-5", "medium"): 0.4,
        ("openai/gpt-5", "high"): 1.3,
        ("openai/gpt-5", "xhigh"): 2.0,
    }
    for idx, z in enumerate(np.linspace(-1.5, 1.0, 9)):
        six_models_ops[(f"synth/m{idx}", "default")] = float(z)
    obs_six = _make_synthetic_panel(six_models_ops, items, seed=32, noise_sd=0.005)
    graded_six = {
        "openai/gpt-5": "high",
        **{f"synth/m{idx}": "default" for idx in range(9)},
    }

    cal = fit_scope("terminal_ops", obs_six, graded_six, set(graded_six.keys()), anchors=None)
    assert cal.status == "calibrated"
    assert cal.graded_efforts["openai/gpt-5"] == "high"
    assert len(cal.estimates) == 14  # all 14 operating points estimated

    # Cohort cutoffs and leader must match ONLY the 10 graded_effort rows under tight-frontier rules.
    graded_chats = np.sort(np.array([cal.estimates[f"{cid}|{eff}"]["c_hat"] for cid, eff in graded_six.items()]))
    assert cal.cutoffs is not None
    expected_s = max(float(np.percentile(graded_chats, 90)), float(graded_chats[-2]) - 4.0)
    assert cal.cutoffs["S"] == pytest.approx(expected_s)
    assert cal.cutoffs["A"] == pytest.approx(float(np.percentile(graded_chats, 65)))
    assert cal.cutoffs["B"] == pytest.approx(float(np.percentile(graded_chats, 30)))
    assert float(np.std(graded_chats, ddof=0)) == pytest.approx(10.0, abs=1e-5)
    assert float(np.mean(graded_chats)) == pytest.approx(140.0, abs=1e-5)

    # Leader must NOT use the higher xhigh operating point of openai/gpt-5.
    xhigh_c = cal.estimates["openai/gpt-5|xhigh"]["c_hat"]
    high_c = cal.estimates["openai/gpt-5|high"]["c_hat"]
    assert xhigh_c > high_c
    assert cal.leader is not None
    assert cal.leader["c_hat"] == pytest.approx(high_c)


def test_independent_benchmarks_filter_stale_items_and_vendor_self_reports():
    # 6 active models evaluated on 2 shared independent benchmarks + 1 stale 0-active benchmark +
    # 1 cherry-picked vendor self-report where a weak model claims 0.99.
    active = {f"vendor/new-{i}": -1.0 + 0.45 * i for i in range(6)}
    old = {f"vendor/old-{i}": -1.2 + 0.3 * i for i in range(4)}
    all_z = {**active, **old}
    items = [("Indep-A", -0.2, 1.4, 30.0), ("Indep-B", 0.3, 1.5, 30.0)]
    obs = _make_synthetic_panel({(cid, "max"): z for cid, z in all_z.items()}, items, seed=71)

    # Stale item evaluated only on old models (0 active models) must be dropped automatically.
    for cid, z in old.items():
        obs.append(
            ObservationRecord(
                raw_model_id=cid,
                canonical_model_id=cid,
                benchmark="Legacy-2024",
                metric="accuracy",
                effort="max",
                score=0.95,
                source="epoch-ai",
                item_key="Legacy-2024|default|default|accuracy|default|none",
            )
        )

    # Cherry-picked vendor self-report from models-dev must not contaminate an independent scope.
    for cid in all_z:
        obs.append(
            ObservationRecord(
                raw_model_id=cid,
                canonical_model_id=cid,
                benchmark="SelfReport-Bench",
                metric="accuracy",
                effort="max",
                score=0.99 if cid == "vendor/old-0" else 0.20,
                source="models-dev",
                is_vendor_self_report=True,
                item_key="SelfReport-Bench|default|default|accuracy|default|none",
            )
        )

    # Nearest-effort fallback: top active model evaluated at "high" on Indep-B while graded at "max".
    obs = [
        o.model_copy(update={"effort": "high"})
        if o.canonical_model_id == "vendor/new-5" and o.benchmark == "Indep-B"
        else o
        for o in obs
    ]

    cal = fit_scope(
        "software_eng",
        obs,
        {cid: "max" for cid in all_z},
        set(active.keys()),
        anchors=None,
    )
    assert cal.status == "calibrated"
    assert "Legacy-2024|default|default|accuracy|default|none" not in cal.items
    assert "SelfReport-Bench|default|default|accuracy|default|none" not in cal.items
    # vendor/new-5 must still top vendor/old-0 despite the self-report and adjacent-effort eval.
    assert cal.estimates["vendor/new-5|max"]["c_hat"] > cal.estimates["vendor/old-0|max"]["c_hat"]
    assert cal.estimates["vendor/new-5|max"]["n_unsaturated"] == 2
