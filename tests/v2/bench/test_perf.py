"""The meter of time and memory, against the real program with its stand-in engine."""
import json
import os
import subprocess
import sys

import pytest

from bench import perf

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")


def test_a_percentile_is_a_measured_value():
    values = [float(i) for i in range(1, 21)]
    assert perf.percentile(values, 0.95) == 19 and perf.percentile(values, 0.5) == 10 and perf.percentile([7.0], 0.95) == 7


def test_the_samples_have_the_sizes_of_the_goals():
    texts = perf.samples()
    words = {size: [len(t.split()) for t in group] for size, group in texts.items()}
    assert max(words["frase"]) <= 25 and all(80 <= n <= 150 for n in words["parrafo"]) and all(300 <= n <= 380 for n in words["pagina"])
    assert len(texts["frase"]) >= 40                    # fewer and the 95th percentile is just the worst one


def test_peaks_are_of_the_sum_and_not_sums_of_the_peaks():
    mb = perf.MB
    rows = [{"a 1": (300 * mb, 100 * mb), "b 2": (10 * mb, 5 * mb)}, {"a 1": (100 * mb, 50 * mb), "b 2": (150 * mb, 90 * mb)}]
    out = perf.summary(rows, rows[-1])
    assert (out["peak_resident"], out["peak_private"], out["end_resident"]) == (310, 140, 250)
    assert out["end_by_process"] == [["b", 150, 90], ["a", 100, 50]]


def test_memory_of_a_process_that_exists_and_of_one_that_does_not():
    resident, private = perf.memory(os.getpid())
    assert resident > 5 * perf.MB and private > 5 * perf.MB and perf.memory(2 ** 31 - 4) is None


def test_goals_not_measured_are_not_passed():
    rows = {r["goal"]: r for r in perf.against_goals({"latency": {"frase": {"p95_ms": 1200}}, "processes_left": 0})}
    assert rows["1–2 frases en caliente, p95"]["ok"] is False and rows["Procesos vivos al cerrar"]["ok"] is True
    assert rows["Ventana lista para escribir"]["ok"] is None


def test_the_whole_meter(tmp_path):
    out = tmp_path / "perf.json"
    run = subprocess.run([sys.executable, "-m", "bench.perf", "--quick", "--out", str(out)], cwd=perf.ROOT, env={**os.environ, "DYSFR_FAKE": "1"},
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["processes_left"] == 0 and data["memory_mb"]["peak_resident"] > 10
    assert set(data["latency"]) == {"frase", "parrafo", "pagina"} and all(r["failed"] == 0 for r in data["latency"].values())
    assert data["goals"][0]["ok"] is None               # no window without a built program
