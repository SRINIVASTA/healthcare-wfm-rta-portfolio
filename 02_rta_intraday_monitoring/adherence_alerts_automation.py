import math
import pandas as pd

def _erlang_c_live(vol_30m, aht_sec, sla_target=0.80, target_sec=20):
    """Calculates live in-seat agents required to hit target SLA."""
    if vol_30m <= 0:
        return 1
    u = (vol_30m * aht_sec) / 1800.0
    agents = math.ceil(u) + 1
    while agents < 300:
        c = agents
        erlang_b_inv = 1.0
        for i in range(1, c + 1):
            erlang_b_inv = 1.0 + (i / u) * erlang_b_inv
        pw = 1.0 / (1.0 + (1.0 - (u / c)) * (c / u) * (erlang_b_inv - 1.0))
        sl = 1.0 - pw * math.exp(-(c - u) * (target_sec / aht_sec))
        if sl >= sla_target:
            return agents
        agents += 1
    return agents

def filter_adherence_alerts(df_log, late_threshold_mins=5, min_adherence_pct=92.0):
    """Flags agents breaching late login thresholds or schedule adherence SLAs."""
    alerts = df_log[
        (df_log["late_minutes"] > late_threshold_mins) |
        (df_log["schedule_adherence_pct"] < min_adherence_pct)
    ].copy()

    alerts["alert_reason"] = alerts.apply(
        lambda r: "Late Login & Low Adherence"
        if (r["late_minutes"] > late_threshold_mins and r["schedule_adherence_pct"] < min_adherence_pct)
        else ("Late Login" if r["late_minutes"] > late_threshold_mins else "Low Adherence"),
        axis=1
    )
    return alerts.sort_values(by=["date", "late_minutes"], ascending=[True, False])

def optimize_live_rta_response(day_df, spike_pct=0, absent_agents=0, cross_trained_pool=12, sla_target=0.80):
    """
    Live Intraday Re-Optimizer: Solves interval-by-interval for the optimal mix of:
    1) Zero-cost cross-trained Claims agents reskilled to Voice (capped at pool)
    2) Voluntary Overtime (OT) hours triggered only when the back-office pool is exhausted
    """
    results = []
    for _, row in day_df.iterrows():
        sim_calls = int(round(row["actual_call_volume"] * (1 + spike_pct / 100.0)))
        sim_aht = int(round(row["actual_aht_sec"] * (1 + (spike_pct * 0.25) / 100.0)))
        base_staff = max(1, int(row["actual_staffed_agents"]) - absent_agents)

        req_agents = _erlang_c_live(sim_calls, sim_aht, sla_target)
        deficit = max(0, req_agents - base_staff)

        reskilled_from_bo = min(deficit, cross_trained_pool)
        ot_agents_needed = deficit - reskilled_from_bo
        final_staff = base_staff + reskilled_from_bo + ot_agents_needed

        action = "On Target (No Action)"
        if reskilled_from_bo > 0 and ot_agents_needed == 0:
            action = f"Pull {reskilled_from_bo} Claims -> Voice"
        elif ot_agents_needed > 0:
            action = f"Pull {reskilled_from_bo} Claims + {ot_agents_needed} OT"

        results.append({
            "Interval_EST": row["interval_est"],
            "Live_Call_Vol": sim_calls,
            "Available_Voice_Staff": base_staff,
            "ErlangC_Required": req_agents,
            "Reskill_Claims_to_Voice": reskilled_from_bo,
            "Voluntary_OT_Triggered": ot_agents_needed,
            "Post_Opt_Staff": final_staff,
            "Live_RTA_Action": action
        })

    return pd.DataFrame(results)
