import numpy as np


def performance(rows, meta):
    times = [float(r["latency_ms"]) for r in rows if r["status"] == "success"]
    total = sum(float(r["latency_ms"]) for r in rows)
    values = {k: meta[k] for k in ["device", "precision", "model_size_mb", "loading_s", "cold_ms", "batch_size"]}
    values.update(attempts=len(rows), successes=len(times),
                  throughput_per_s=1000*len(times)/total if total else None)
    for stat, f in [("mean", np.mean), ("median", np.median), ("min", min),
                    ("max", max), ("p95", lambda t: np.percentile(t, 95))]:
        values[stat+"_ms"] = float(f(times)) if times else None
    for key in ["peak_ram_mb", "peak_vram_mb", "reserved_vram_mb"]:
        values[key] = max((float(r[key]) for r in rows if r[key] != ""), default=None)
    for status in ("success", "failed", "timeout", "truncated"):
        values[status+"_rate"] = sum(r["status"] == status for r in rows)/len(rows) if rows else None
    return values
