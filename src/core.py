import math
from typing import Any, Dict, List, Optional

def _calc_wait_ratio(obs: Dict[str, Any]) -> Optional[float]:
    exp = obs.get("expected_wait_minutes")
    wait = obs.get("waited_minutes")
    if exp is None or wait is None or exp <= 0:
        return None
    return round(wait / exp, 4)

def classify_queue(
    obs: Dict[str, Any],
    stall_ratio: float = 3.0,
    congestion_ratio: float = 1.0,
) -> Dict[str, Any]:
    reasons: List[str] = []
    verdict = "normal_queue"
    action = "keep_waiting"
    wait_ratio = _calc_wait_ratio(obs)

    if obs.get("allocated"):
        verdict = "already_allocated"
        action = "out_of_scope"
        reasons.append("allocated")
        return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

    if wait_ratio is None:
        verdict = "inconclusive"
        action = "probe"
        reasons.append("missing or non-positive expected wait")
        return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

    platform = obs.get("platform_status", "unknown")
    position = obs.get("position")
    delta = obs.get("position_delta")

    if platform == "incident":
        verdict = "platform_incident"
        action = "wait_or_switch"
        reasons.append("platform incident")
        return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

    if wait_ratio >= stall_ratio and delta == 0:
        verdict = "likely_stalled"
        action = "cancel_requeue_or_switch"
        reasons.append("high wait ratio with no movement")
        return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

    if platform == "congested" and wait_ratio >= congestion_ratio:
        verdict = "platform_congestion"
        action = "wait_or_switch"
        reasons.append("congested platform with high wait ratio")
        return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

    if position is None and delta is None and wait_ratio >= 2.0:
        verdict = "unknown_no_signal"
        action = "probe_or_switch"
        reasons.append("no position info and high wait ratio")
        return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

    # default normal_queue
    return {"verdict": verdict, "action": action, "wait_ratio": wait_ratio, "reasons": reasons}

def classify_batch(observations: List[Dict[str, Any]], **kw) -> Dict[str, Any]:
    results = [classify_queue(obs, **kw) for obs in observations]
    counts: Dict[str, int] = {}
    for r in results:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    total = len(observations)
    if total == 0:
        batch_verdict = "inconclusive"
    elif any(r["verdict"] == "likely_stalled" for r in results):
        batch_verdict = "has_stalled"
    elif any(r["verdict"] in ("platform_incident", "platform_congestion",
                              "unknown_no_signal", "inconclusive") for r in results):
        batch_verdict = "needs_attention"
    else:
        batch_verdict = "all_normal"
    return {
        "verdict": batch_verdict,
        "total": total,
        "counts": counts,
        "results": results,
    }

def summarize(result: Dict[str, Any]) -> str:
    if "total" in result:
        return f'verdict={result["verdict"]} total={result["total"]}'
    else:
        return f'verdict={result["verdict"]} action={result["action"]}'
