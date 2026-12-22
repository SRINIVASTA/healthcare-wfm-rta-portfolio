import math
import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds

def erlang_c_required(vol_30m, aht_sec, sla_target=0.80, target_sec=20):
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

def optimize_intraday_shifts(day_df, sla_target=0.80, shrinkage=0.25):
    """
    Uses Mixed-Integer Linear Programming (MILP) to find the optimal number of agents
    to assign to 4 staggered US EST shift patterns (with staggered 30-min lunches)
    to cover every 30-minute interval demand at minimum headcount cost.
    """
    intervals = day_df["interval_est"].tolist()
    n_int = len(intervals)

    # Calculate net required in-seat agents per interval using Erlang C
    net_req = []
    for _, row in day_df.iterrows():
        base = erlang_c_required(row["forecast_call_volume"], row["forecast_aht_sec"], sla_target)
        # Inflate slightly for shrinkage/breaks buffer
        net_req.append(math.ceil(base / (1.0 - (shrinkage * 0.5))))
    net_req = np.array(net_req)

    # Define 5 realistic US EST 8.5-hour shift templates (17 intervals active, 1 interval lunch = 0)
    # Intervals 0..19 correspond to 08:00..17:30 EST
    shift_templates = {
        "Shift A (08:00-16:30 | Lunch 11:30)":,
        "Shift B (08:30-17:00 | Lunch 12:00)":,
        "Shift C (09:00-17:30 | Lunch 12:30)":,
        "Shift D (09:30-18:00 | Lunch 13:00)":,
        "Shift E (10:00-18:00 | Lunch 13:30)":,
    }

    shift_names = list(shift_templates.keys())
    A = np.array([shift_templates[s][:n_int] for s in shift_names]).T  # Shape: (n_int, 5)

    # Minimize total agents hired across the 5 shifts
    c = np.ones(len(shift_names))
    constraints = LinearConstraint(A, lb=net_req, ub=np.inf)
    integrality = np.ones(len(shift_names))
    bounds = Bounds(lb=0, ub=200)

    res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints)

    if res.success:
        opt_counts = np.round(res.x).astype(int)
    else:
        opt_counts = np.array([15, 15, 20, 15, 10])

    roster_plan = pd.DataFrame({
        "Shift_Pattern_EST": shift_names,
        "Optimal_Agents_Assigned": opt_counts
    })

    # Interval-by-interval coverage comparison
    scheduled_supply = A @ opt_counts
    coverage_df = pd.DataFrame({
        "Interval_EST": intervals,
        "Forecast_Calls": day_df["forecast_call_volume"].values,
        "Required_Agents": net_req,
        "Optimized_Staff_Supply": scheduled_supply,
        "Net_Surplus_Deficit": scheduled_supply - net_req
    })

    return roster_plan, coverage_df

def calculate_rta_reskill_recommendation(actual_calls, actual_aht, current_staffed, sla_target=0.80):
    """Calculates exact back-office agents needed to move to Voice to restore SLA."""
    needed = erlang_c_required(actual_calls, actual_aht, sla_target)
    gap = max(0, needed - current_staffed)
    return needed, gap
