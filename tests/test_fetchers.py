import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from modelcaps.fetchers import fetch_all
from modelcaps.fetchers.aider import parse_aider_html
from modelcaps.fetchers.chrome_ingest import load_chrome_captures
from modelcaps.fetchers.epoch_ai import parse_epoch_csv
from modelcaps.fetchers.models_dev import parse_models_dev
from modelcaps.fetchers.openrouter import parse_openrouter_models
from modelcaps.fetchers.tbench import parse_tbench_html
from modelcaps.schema import ChromeCaptureRecord, ObservationRecord


def test_parse_models_dev_keeps_all_benchmarks_and_variant_metadata():
    models_json = {
        "openai/gpt-5.5-pro": {
            "id": "openai/gpt-5.5-pro",
            "name": "GPT-5.5 Pro",
            "description": "High-reasoning flagship model for research and software engineering.",
            "family": "gpt-pro",
            "release_date": "2026-04-23",
            "last_updated": "2026-04-23",
            "reasoning": True,
            "tool_call": True,
            "open_weights": False,
            "limit": {"context": 400000, "output": 128000},
            "modalities": {"input": ["text", "image"], "output": ["text"]},
            "benchmarks": [
                {
                    "name": "FrontierMath",
                    "score": 52.4,
                    "metric": "accuracy",
                    "dataset": "Tier 1-3",
                    "source": "https://openai.com/index/introducing-gpt-5-5/",
                },
                {
                    "name": "FrontierMath",
                    "score": 39.6,
                    "metric": "accuracy",
                    "dataset": "Tier 4",
                    "source": "https://openai.com/index/introducing-gpt-5-5/",
                },
                {
                    "name": "Terminal-Bench",
                    "score": 64.7,
                    "metric": "pass@1",
                    "version": "2.1",
                    "harness": "Claude Code",
                    "variant": "high",
                    "source": "https://artificialanalysis.ai/agents/coding-agents",
                },
                {
                    "name": "GDPval-AA",
                    "score": 1554,
                    "metric": "Elo",
                    "variant": "max effort",
                    "source": "https://artificialanalysis.ai/evaluations/gdpval",
                },
                {
                    "name": "Artificial Analysis Intelligence Index",
                    "score": 62.0,
                    "version": "v5.0",
                    "source": "https://artificialanalysis.ai/models/gpt-5-5-pro",
                },
            ],
        }
    }
    api_json = {
        "openai": {
            "id": "openai",
            "models": {
                "gpt-5.5-pro": {
                    "id": "gpt-5.5-pro",
                    "canonical_model_id": "openai/gpt-5.5-pro",
                    "cost": {"input": 15.0, "output": 120.0},
                    "limit": {"context": 400000, "output": 128000},
                    "reasoning_options": [{"type": "effort", "values": ["medium", "high"]}],
                }
            },
        },
        "openrouter": {
            "id": "openrouter",
            "models": {
                "openai/gpt-5.5-pro": {
                    "id": "openai/gpt-5.5-pro",
                    "canonical_model_id": "openai/gpt-5.5-pro",
                    "cost": {"input": 15.0, "output": 120.0},
                }
            },
        },
    }

    catalog, observations = parse_models_dev(models_json, api_json)

    assert "openai/gpt-5.5-pro" in catalog
    meta = catalog["openai/gpt-5.5-pro"]
    assert meta["description"] == "High-reasoning flagship model for research and software engineering."
    assert meta["release_date"] == "2026-04-23"
    assert len(meta["providers"]) == 2
    assert meta["providers"][0]["cost"] == {"input": 15.0, "output": 120.0}

    assert len(observations) == 5
    assert all(isinstance(obs, ObservationRecord) for obs in observations)

    fm_rows = [o for o in observations if o.benchmark == "FrontierMath"]
    assert {o.dataset for o in fm_rows} == {"Tier 1-3", "Tier 4"}
    assert fm_rows[0].is_vendor_self_report is True

    tb = next(o for o in observations if o.benchmark == "Terminal-Bench")
    assert tb.version == "2.1"
    assert tb.harness == "Claude Code"
    assert tb.variant_condition == "high"
    assert tb.score == pytest.approx(64.7)
    assert tb.is_vendor_self_report is False

    gdp = next(o for o in observations if o.benchmark == "GDPval-AA")
    assert gdp.elo == pytest.approx(1554.0)
    assert gdp.score is None
    assert gdp.variant_condition == "max effort"

    assert any(o.benchmark == "Artificial Analysis Intelligence Index" for o in observations)


def test_parse_openrouter_extracts_default_effort_and_design_arena():
    categories_12 = [
        ("models", "website", 1309, 47.8, 39),
        ("models", "uicomponent", 1306, 50.4, 17),
        ("models", "3d", 1298, 52.8, 21),
        ("models", "svg", 1275, 49.0, 14),
        ("models", "graphicdesign", 1260, 48.2, 19),
        ("models", "gamedev", 1301, 51.7, 18),
        ("models", "dataviz", 1290, 51.0, 15),
        ("agents", "webapps", 1320, 56.0, 9),
        ("agents", "mobileapps", 1286, 61.1, 4),
        ("agents", "pdf", 1287, 63.8, 5),
        ("agents", "spreadsheet", 1135, 47.8, 24),
        ("agents", "htmlslides", 1245, 53.5, 11),
    ]
    payload = {
        "data": [
            {
                "id": "z-ai/glm-5.4",
                "canonical_slug": "z-ai/glm-5.4-20261123",
                "name": "Z.ai: GLM 5.4",
                "context_length": 200000,
                "pricing": {"prompt": "0.000001", "completion": "0.000004"},
                "reasoning": {
                    "mandatory": False,
                    "default_enabled": True,
                    "supported_efforts": ["none", "low", "medium", "high", "max"],
                    "default_effort": "high",
                },
                "benchmarks": {
                    "design_arena": [
                        {
                            "arena": arena,
                            "category": category,
                            "elo": elo,
                            "win_rate": win_rate,
                            "rank": rank,
                        }
                        for arena, category, elo, win_rate, rank in categories_12
                    ]
                },
            }
        ]
    }

    models_meta, observations = parse_openrouter_models(payload)

    assert models_meta["z-ai/glm-5.4"]["default_effort"] == "high"
    assert models_meta["z-ai/glm-5.4"]["supported_efforts"] == [
        "none",
        "low",
        "medium",
        "high",
        "max",
    ]
    assert len(observations) == 12
    assert {o.benchmark for o in observations} == {
        f"DesignArena {cat}" for _, cat, _, _, _ in categories_12
    }
    mobile = next(o for o in observations if o.benchmark == "DesignArena mobileapps")
    assert mobile.elo == pytest.approx(1286.0)
    assert mobile.win_rate == pytest.approx(0.611)
    assert mobile.variant_condition == "agents"
    assert mobile.source == "openrouter"


def test_parse_openrouter_extracts_artificial_analysis_indices():
    payload = {
        "data": [
            {
                "id": "qwen/qwen4-35b-a3b",
                "benchmarks": {
                    "design_arena": [],
                    "artificial_analysis": {
                        "intelligence_index": 25,
                        "coding_index": None,
                        "openness_index": 39.5,
                        "ignored_flag": True,
                    },
                },
            }
        ]
    }

    _, observations = parse_openrouter_models(payload)
    by_bench = {o.benchmark: o for o in observations}
    assert set(by_bench) == {
        "Artificial Analysis intelligence_index",
        "Artificial Analysis openness_index",
    }
    assert by_bench["Artificial Analysis intelligence_index"].score == pytest.approx(25.0)
    assert by_bench["Artificial Analysis intelligence_index"].metric == "index"
    assert by_bench["Artificial Analysis openness_index"].score == pytest.approx(39.5)


def test_parse_epoch_csv_handles_native_and_external_formats():
    gpqa_csv = (
        "Model version,mean_score,Best score (across scorers),Release date,Organization,stderr,Log viewer\n"
        "gpt-5-2025-08-07_high,0.851,0.854,2025-08-07,OpenAI,0.014,https://logs.epoch.ai/1\n"
        "flint,0.7398,0.7398,2026-10-21,Recursive,0.026,https://logs.epoch.ai/2\n"
    )
    gpqa_obs = parse_epoch_csv(gpqa_csv, "GPQA Diamond")
    assert len(gpqa_obs) == 2
    assert gpqa_obs[0].raw_model_id == "gpt-5-2025-08-07_high"
    assert gpqa_obs[0].effort == "high"
    assert gpqa_obs[0].score == pytest.approx(0.854)
    assert gpqa_obs[0].source == "epoch-ai"
    assert gpqa_obs[1].effort == "default"

    tbench_csv = (
        "Model version,Agent,Accuracy mean,Accuracy SE,Source\n"
        "gpt-5.5_unknown,NexAU-AHE,0.847,0.021,https://www.tbench.ai/leaderboard/terminal-bench/2.0\n"
    )
    tb_obs = parse_epoch_csv(tbench_csv, "Terminal-Bench")
    assert len(tb_obs) == 1
    assert tb_obs[0].harness == "NexAU-AHE"
    assert tb_obs[0].effort == "default"
    assert tb_obs[0].score == pytest.approx(0.847)

    aider_csv = (
        "Model version,Percent correct,Edit format,Cost,Source link\n"
        "gpt-oss-120b_high,41.8,diff,0.0033,https://aider.chat/docs/leaderboards/\n"
    )
    aider_obs = parse_epoch_csv(aider_csv, "Aider Polyglot")
    assert len(aider_obs) == 1
    assert aider_obs[0].score == pytest.approx(0.418)
    assert aider_obs[0].effort == "high"
    assert aider_obs[0].variant_condition == "diff"



def test_parse_epoch_csv_handles_percent_scores_elo_and_metadata_columns():
    pct_csv = (
        "Model version,Accuracy,Version,Subset,Variant\n"
        "claude-fable-5_medium,85.4%,v2,Tier 4,verified\n"
    )
    pct_obs = parse_epoch_csv(pct_csv, "FrontierMath")
    assert len(pct_obs) == 1
    assert pct_obs[0].score == pytest.approx(0.854)
    assert pct_obs[0].version == "v2"
    assert pct_obs[0].dataset == "Tier 4"
    assert pct_obs[0].variant_condition == "verified"
    assert pct_obs[0].effort == "medium"

    elo_csv = (
        "Model version,Arena Score,Dataset,Version\n"
        "gpt-5-high,1420,Hard-v2,2026.1\n"
    )
    elo_obs = parse_epoch_csv(elo_csv, "Codeforces")
    assert len(elo_obs) == 1
    assert elo_obs[0].elo == pytest.approx(1420.0)
    assert elo_obs[0].score is None
    assert elo_obs[0].metric == "Arena Score"
    assert elo_obs[0].dataset == "Hard-v2"
    assert elo_obs[0].version == "2026.1"

    # AtCoder Performance Elo (>100) parses into elo; 0..1 Average (%) stays unscaled; Binary accuracy & Score OPT@1 parse cleanly
    ale_csv = "Model version,Performance\ngpt-6.2-astra,2845.5\n"
    ale_obs = parse_epoch_csv(ale_csv, "ALE-Bench")
    assert len(ale_obs) == 1 and ale_obs[0].elo == pytest.approx(2845.5) and ale_obs[0].score is None

    ptb_csv = "Model version,Average (%)\nclaude-opus-5-5,0.447\n"
    ptb_obs = parse_epoch_csv(ptb_csv, "PostTrainBench")
    assert len(ptb_obs) == 1 and ptb_obs[0].score == pytest.approx(0.447)

    osw_csv = "Model version,Binary accuracy\ngpt-5.6-sol,0.314\n"
    osw_obs = parse_epoch_csv(osw_csv, "OSWorld")
    assert len(osw_obs) == 1 and osw_obs[0].score == pytest.approx(0.314)

    gso_csv = "Model version,Score OPT@1\nclaude-fable-5-2,0.882\n"
    gso_obs = parse_epoch_csv(gso_csv, "GSO")
    assert len(gso_obs) == 1 and gso_obs[0].score == pytest.approx(0.882)


def test_parse_aider_html_extracts_effort_variants_and_cost():
    html = """
    <html><body>
      <table>
        <thead>
          <tr>
            <th></th>
            <th>Model</th>
            <th>Percent correct</th>
            <th>Cost</th>
            <th class="col-command">Command</th>
            <th class="col-conform">Correct edit format</th>
            <th class="col-edit-format">Edit Format</th>
          </tr>
        </thead>
        <tbody>
          <tr id="main-row-0">
            <td>▶</td>
            <td><span>gpt-5 (high)</span></td>
            <td>88.0%</td>
            <td>$29.08</td>
            <td class="col-command"><span><code>aider --model openai/gpt-5</code></span></td>
            <td class="col-conform">91.6%</td>
            <td class="col-edit-format">diff</td>
          </tr>
          <tr class="details-row" id="details-0">
            <td colspan="7">
              <ul>
                <li>Reasoning effort: high</li>
                <li>Seconds per case: 142.3</li>
                <li>Total cost: 29.084</li>
              </ul>
            </td>
          </tr>
          <tr id="main-row-1">
            <td>▶</td>
            <td><span>gpt-5 (medium)</span></td>
            <td>86.7%</td>
            <td>$17.69</td>
            <td class="col-command"><span><code>aider --model openai/gpt-5</code></span></td>
            <td class="col-conform">88.4%</td>
            <td class="col-edit-format">diff</td>
          </tr>
          <tr class="details-row" id="details-1">
            <td colspan="7">
              <ul>
                <li>Reasoning effort: medium</li>
                <li>Seconds per case: 118.7</li>
                <li>Total cost: 17.693</li>
              </ul>
            </td>
          </tr>
        </tbody>
      </table>
    </body></html>
    """

    observations = parse_aider_html(html)
    assert len(observations) == 2

    high, medium = observations
    assert high.raw_model_id == "openai/gpt-5"
    assert high.effort == "high"
    assert high.score == pytest.approx(0.880)
    assert high.variant_condition == "diff"
    assert high.metadata["cost_usd"] == pytest.approx(29.08)
    assert high.metadata["seconds_per_case"] == pytest.approx(142.3)

    assert medium.raw_model_id == "openai/gpt-5"
    assert medium.effort == "medium"
    assert medium.score == pytest.approx(0.867)
    assert medium.metadata["cost_usd"] == pytest.approx(17.69)


def test_parse_tbench_html_preserves_harness_per_row():
    html = """
    <html><body>
      <div id="terminal-bench-leaderboard-export">
        <table>
          <thead>
            <tr>
              <th>RANK</th>
              <th>MODEL</th>
              <th>AGENT</th>
              <th>RESOLUTION RATE</th>
              <th>RELEASE DATE</th>
              <th>TOKENS</th>
              <th>COST</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>1</td>
              <td>Opus 5.5 ( max )</td>
              <td><a href="https://claude.com/product/claude-code">Claude Code</a></td>
              <td><strong>65.8%</strong> ± 3.1%</td>
              <td>Sep 22, 2026</td>
              <td>8.0B</td>
              <td>$4.7k</td>
            </tr>
            <tr>
              <td>2</td>
              <td>Gemini 4 Carbon ( high )</td>
              <td><a href="https://antigravity.google/">Antigravity CLI</a></td>
              <td><strong>64.5%</strong> ± 3.2%</td>
              <td>Oct 28, 2026</td>
              <td>3.8B</td>
              <td>$1.4k</td>
            </tr>
            <tr>
              <td>3</td>
              <td>GPT-5.6 ( high )</td>
              <td><a href="https://openai.com/codex/">Codex</a></td>
              <td><strong>62.1%</strong> ± 3.0%</td>
              <td>Jul 09, 2026</td>
              <td>5.1B</td>
              <td>$3.2k</td>
            </tr>
          </tbody>
        </table>
      </div>
      <footer>Resolution rate of Terminal-Bench 4.1 tasks.</footer>
    </body></html>
    """

    observations = parse_tbench_html(html)
    assert len(observations) == 3

    by_harness = {obs.harness: obs for obs in observations}
    assert set(by_harness) == {"Claude Code", "Antigravity CLI", "Codex"}

    assert by_harness["Claude Code"].raw_model_id == "Opus 5.5"
    assert by_harness["Claude Code"].effort == "max"
    assert by_harness["Claude Code"].score == pytest.approx(0.658)
    assert by_harness["Claude Code"].version == "4.1"
    assert by_harness["Claude Code"].metadata["ci_half_width"] == pytest.approx(0.031)

    assert by_harness["Antigravity CLI"].raw_model_id == "Gemini 4 Carbon"
    assert by_harness["Antigravity CLI"].effort == "high"
    assert by_harness["Codex"].raw_model_id == "GPT-5.6"
    assert by_harness["Codex"].score == pytest.approx(0.621)



def test_parse_tbench_html_preserves_non_effort_parentheticals():
    html = """
    <html><body>
      <table>
        <thead>
          <tr><th>RANK</th><th>MODEL</th><th>AGENT</th><th>RESOLUTION RATE</th></tr>
        </thead>
        <tbody>
          <tr>
            <td>1</td>
            <td>Claude 3.7 Sonnet (20250219)</td>
            <td>Claude Code</td>
            <td>60.0% ± 2.0%</td>
          </tr>
          <tr>
            <td>2</td>
            <td>Qwen3 (235B)</td>
            <td>Codex</td>
            <td>55.0% ± 2.5%</td>
          </tr>
          <tr>
            <td>3</td>
            <td>Kimi K3 ( thinking )</td>
            <td>Antigravity CLI</td>
            <td>62.0% ± 2.1%</td>
          </tr>
        </tbody>
      </table>
    </body></html>
    """
    observations = parse_tbench_html(html)
    assert len(observations) == 3
    assert observations[0].raw_model_id == "Claude 3.7 Sonnet (20250219)"
    assert observations[0].effort == "default"
    assert observations[1].raw_model_id == "Qwen3 (235B)"
    assert observations[1].effort == "default"
    assert observations[2].raw_model_id == "Kimi K3"
    assert observations[2].effort == "thinking"


def test_load_chrome_captures_parses_effort_observations(tmp_path: Path):
    aa_dir = tmp_path / "chrome" / "artificial-analysis"
    aa_dir.mkdir(parents=True)
    capture_file = aa_dir / "anthropic__claude-fable-5-2.json"
    capture_file.write_text(
        json.dumps(
            {
                "canonical_model_id": "anthropic/claude-fable-5-2",
                "source_slug": "artificial-analysis",
                "source_url": "https://artificialanalysis.ai/models/claude-fable-5-2",
                "captured_at": "2026-12-08T22:00:00Z",
                "raw_markdown_path": "sources/chrome/artificial-analysis/anthropic__claude-fable-5-2.md",
                "effort_observations": [
                    {"effort": "medium", "intelligence_index": 64.0, "tokens_per_sec": 88.0},
                    {"effort": "high", "intelligence_index": 68.5, "tokens_per_sec": 74.0},
                ],
                "qualitative_notes": ["Consistent tool calling at medium and high."],
                "tokens_per_sec": 74.0,
            }
        ),
        encoding="utf-8",
    )

    records = load_chrome_captures(tmp_path / "chrome")
    assert len(records) == 1
    rec = records[0]
    assert isinstance(rec, ChromeCaptureRecord)
    assert rec.canonical_model_id == "anthropic/claude-fable-5-2"
    assert len(rec.effort_observations) == 2
    assert rec.effort_observations[1]["effort"] == "high"
    assert rec.tokens_per_sec == pytest.approx(74.0)



def test_load_chrome_captures_missing_dir_and_path_inference(tmp_path: Path):
    assert load_chrome_captures(tmp_path / "does-not-exist") == []

    slug_dir = tmp_path / "chrome" / "intelligence-ai"
    slug_dir.mkdir(parents=True)
    (slug_dir / "openai__gpt-5.meta.json").write_text('{"ignored": true}', encoding="utf-8")
    (slug_dir / "openai__gpt-5.json").write_text(
        json.dumps(
            {
                "source_url": "https://intelligence.ai/models/gpt-5",
                "captured_at": "2026-12-08T22:00:00Z",
                "qualitative_notes": ["Inferred slug and canonical id from path."],
            }
        ),
        encoding="utf-8",
    )

    records = load_chrome_captures(tmp_path / "chrome")
    assert len(records) == 1
    assert records[0].source_slug == "intelligence-ai"
    assert records[0].canonical_model_id == "openai/gpt-5"


def test_fetch_all_writes_payloads_and_etag_meta_and_handles_304(tmp_path: Path):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("gpqa_diamond.csv", "Model version,mean_score\ngpt-5,0.85\n")
    zip_bytes = zip_buf.getvalue()

    seen_if_none_match: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "if-none-match" in request.headers:
            seen_if_none_match[url] = request.headers["if-none-match"]
            return httpx.Response(304, headers={"ETag": request.headers["if-none-match"]})
        if url.endswith("/models.json"):
            return httpx.Response(200, json={"openai/gpt-5": {"id": "openai/gpt-5"}}, headers={"ETag": '"etag-md-models"'})
        if url.endswith("/api.json"):
            return httpx.Response(200, json={"openai": {"id": "openai", "models": {}}}, headers={"ETag": '"etag-md-api"'})
        if url.endswith("/benchmark_data.zip"):
            return httpx.Response(200, content=zip_bytes, headers={"ETag": '"etag-epoch"'})
        if url.endswith("/api/v1/models"):
            return httpx.Response(200, json={"data": []}, headers={"ETag": '"etag-or"'})
        if "aider.chat" in url:
            return httpx.Response(200, text="<html><table></table></html>", headers={"ETag": '"etag-aider"'})
        if "tbench.ai" in url:
            return httpx.Response(200, text="<html><table></table></html>", headers={"ETag": '"etag-tbench"'})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        paths = fetch_all(tmp_path / "sources", client=client)

        assert paths["models_dev_models"].exists()
        assert paths["models_dev_api"].exists()
        assert paths["epoch_ai"].exists()
        assert (tmp_path / "sources" / "epoch_ai" / "csvs" / "gpqa_diamond.csv").exists()
        assert paths["openrouter"].exists()
        assert paths["aider"].exists()
        assert paths["tbench"].exists()

        meta = json.loads(
            paths["models_dev_models"].with_name("models.json.meta.json").read_text(encoding="utf-8")
        )
        assert meta["etag"] == '"etag-md-models"'
        assert meta["fetched_at"].endswith("Z")

        # Second run sends If-None-Match and preserves cached payloads on 304.
        paths_second = fetch_all(tmp_path / "sources", client=client)
        assert paths_second["models_dev_models"] == paths["models_dev_models"]
        assert seen_if_none_match["https://models.dev/models.json"] == '"etag-md-models"'


def test_parse_lmarena_boards_extracts_efforts_elo_and_inverted_hallucination():
    from modelcaps.fetchers.lmarena import parse_lmarena_boards

    payload = {
        "boards": {
            "text_style_control:creative_writing": [
                {"model_name": "Claude Fable 5.2 (Max)", "rating": 1524.7, "category": "creative_writing"},
            ],
            "text_style_control:non_english": [
                {"model_name": "Gemini 4 Carbon (High)", "rating": 1518.1, "category": "non_english"},
            ],
            "agent:overall": [
                {"model_name": "Gemini 4 Neon (xHigh)", "score": 0.2143, "category": "overall"},
            ],
            "agent_tool_efficiency:overall": [
                {"model_name": "Claude Opus 5.5 (Max)", "index_score": 1240.6, "category": "overall"},
            ],
            "agent_tool_hallucination:overall": [
                {"model_name": "GLM-5.3 (Max)", "score": 0.0126, "category": "overall"},
            ],
            "vision_style_control:ocr": [
                {"model_name": "Claude Fable 5.2 (Max)", "rating": 1302.1, "category": "ocr"},
            ],
            "search_style_control:overall": [
                {"model_name": "GPT-5.6 Sol (xHigh, Codex Harness)", "rating": 1410.0, "category": "overall"},
                {"model_name": "Claude Opus 4.6 (Search)", "rating": 1405.0, "category": "overall"},
                {"model_name": "GPT-4 (0613)", "rating": 1100.0, "category": "overall"},
            ],
        }
    }
    obs = parse_lmarena_boards(payload)
    assert len(obs) == 9
    by_bench = {o.benchmark: o for o in obs if o.benchmark != "LMArena search"}

    cw = by_bench["LMArena creative_writing"]
    assert cw.raw_model_id == "Claude Fable 5.2"
    assert cw.effort == "max"
    assert cw.elo == pytest.approx(1524.7)
    assert cw.score is None

    ag = by_bench["LMArena agent"]
    assert ag.raw_model_id == "Gemini 4 Neon"
    assert ag.effort == "xhigh"
    assert ag.score == pytest.approx(0.2143)

    te = by_bench["LMArena agent_tool_efficiency"]
    assert te.elo == pytest.approx(1240.6)

    # Hallucination rate is lower-is-better -> inverted to 1 - score so higher = better tool fidelity
    th = by_bench["LMArena agent_tool_hallucination"]
    assert th.raw_model_id == "GLM-5.3"
    assert th.effort == "max"
    assert th.score == pytest.approx(1.0 - 0.0126)

    search_obs = {o.raw_model_id: o for o in obs if o.benchmark == "LMArena search"}
    assert search_obs["GPT-5.6 Sol"].effort == "xhigh"
    assert search_obs["GPT-5.6 Sol"].harness == "codex"
    assert search_obs["Claude Opus 4.6"].effort == "default"
    assert search_obs["Claude Opus 4.6"].harness == "search"
    assert "GPT-4 (0613)" in search_obs


def test_parse_tau2_submissions_extracts_domains_and_efforts():
    from modelcaps.fetchers.tau2 import parse_tau2_submissions

    payload = {
        "submissions": [
            {
                "id": "claude-opus-5_sierra_2026-08-04",
                "model_name": "Claude Opus 5",
                "reasoning_effort": "max",
                "results": {
                    "airline": {"pass_1": 74.0},
                    "retail": None,
                    "banking_knowledge": {"pass_1": 48.71},
                },
            }
        ]
    }
    obs = parse_tau2_submissions(payload)
    assert len(obs) == 2
    by_ds = {o.dataset: o for o in obs}
    assert by_ds["airline"].benchmark == "tau2-bench"
    assert by_ds["airline"].effort == "max"
    assert by_ds["airline"].score == pytest.approx(0.74)
    assert by_ds["banking_knowledge"].score == pytest.approx(0.4871)


def test_parse_osworld_results_extracts_e2e_full_rows_and_skips_composite_agents():
    from modelcaps.fetchers.osworld import parse_osworld_results

    payload = {
        "results": [
            {
                "model": "Claude Opus 5",
                "reasoning": "max",
                "stepBudget": 500,
                "releaseVersion": "v2.1",
                "datasetScope": "full",
                "binaryAccuracy": 44.33,
                "partialScore": 77.67,
            },
            # Offline subset skipped when full is canonical
            {
                "model": "Claude Opus 5",
                "reasoning": "max",
                "stepBudget": 500,
                "releaseVersion": "v2.1",
                "datasetScope": "offline",
                "binaryAccuracy": 48.65,
            },
            # Third-party composite multi-agent harness skipped
            {
                "model": "NVIDIA Open Computer Agent (NOCA) w/ Claude Opus 5.5",
                "reasoning": "max",
                "stepBudget": 500,
                "releaseVersion": "v2.1",
                "datasetScope": "full",
                "binaryAccuracy": 44.44,
            },
        ]
    }
    obs = parse_osworld_results(payload)
    assert len(obs) == 1
    assert obs[0].benchmark == "OSWorld"
    assert obs[0].version == "v2.1"
    assert obs[0].raw_model_id == "Claude Opus 5"
    assert obs[0].effort == "max"
    assert obs[0].score == pytest.approx(0.4433)
