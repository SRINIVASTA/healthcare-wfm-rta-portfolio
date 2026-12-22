import math
import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds


def erlang_c_required(vol_30m, aht_sec, sla_target=0.80, target_sec=20):
    """Calculates minimum in-seat agents needed for a 30-min interval to meet target SLA."""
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


def build_shift_vector(n_intervals, start_idx, duration_intervals, lunch_offset):
    """
    Builds a binary 48-interval coverage vector with midnight wrap-around support.
    1 = Active on Queue, 0 = Off-Shift or 30-min Lunch Break.
    """
    vec = np.zeros(n_intervals, dtype=int)
    for step in range(duration_intervals):
        idx = (start_idx + step) % n_intervals
        vec[idx] = 1
    lunch_idx = (start_idx + lunch_offset) % n_intervals
    vec[lunch_idx] = 0
    return vec


def optimize_intraday_shifts(day_df, sla_target=0.80, shrinkage=0.25, is_us_holiday=False, is_india_holiday=False):
    """
    24/7 Pre-Shift Optimizer (48 half-hour intervals: 00:00 to 23:30 EST).
    Solves for minimum agents across 3 core shifts (with staggered 30-min lunches)
    and adjusts demand/capacity for US and Indian holidays.
    """
    intervals = day_df["interval_est"].tolist()
    n_int = len(intervals)  # 48 intervals for 24/7

    # Apply US Holiday call volume reduction (70% drop on US Federal Holidays)
    vol_multiplier = 0.30 if is_us_holiday else 1.0

    net_req = []
    for _, row in day_df.iterrows():
        adj_vol = row["forecast_call_volume"] * vol_multiplier
        base = erlang_c_required(adj_vol, row["forecast_aht_sec"], sla_target)
        # On Indian holidays, increase shrinkage buffer to account for 15% holiday leave cap
        effective_shrinkage = shrinkage + 0.15 if is_india_holiday else shrinkage
        net_req.append(math.ceil(base / (1.0 - (effective_shrinkage * 0.5))))
    net_req = np.array(net_req)

    # 3 Core 24/7 Shifts (Each 8.5 hrs = 17 intervals, split into 2 staggered 30-min lunch waves)
    # Index guide: 0 = 00:00, 12 = 06:00, 28 = 14:00, 44 = 22:00 EST
    shift_specs = (
        ("Shift 1 - Morning (06:00-14:30 EST | 16:30-01:00 IST) [Lunch Wave A]", 12, 17, 7),
        ("Shift 1 - Morning (06:00-14:30 EST | 16:30-01:00 IST) [Lunch Wave B]", 12, 17, 9),
        ("Shift 2 - Afternoon (14:00-22:30 EST | 00:30-09:00 IST) [Lunch Wave A]", 28, 17, 7),
        ("Shift 2 - Afternoon (14:00-22:30 EST | 00:30-09:00 IST) [Lunch Wave B]", 28, 17, 9),
        ("Shift 3 - Night (22:00-06:30 EST | 08:30-17:00 IST) [Lunch Wave A]", 44, 17, 7),
        ("Shift 3 - Night (22:00-06:30 EST | 08:30-17:00 IST) [Lunch Wave B]", 44, 17, 9),
    )

    shift_names = tuple(s[0] for s in shift_specs)
    A = np.column_stack(tuple(build_shift_vector(n_int, s[1], s[2], s[3]) for s in shift_specs))

    c = np.ones(len(shift_names))
    constraints = LinearConstraint(A, lb=net_req, ub=np.inf)
    integrality = np.ones(len(shift_names))
    bounds = Bounds(lb=0, ub=250)

    res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints)

    if res.success:
        opt_counts = np.round(res.x).astype(int)
    else:
        opt_counts = np.full(len(shift_names), 10, dtype=int)

    # Group Lunch Waves A & B into clean 3-Shift totals for display
    shift_1_total = int(opt_counts[0] + opt_counts[1])
    shift_2_total = int(opt_counts[2] + opt_counts[3])
    shift_3_total = int(opt_counts[4] + opt_counts[5])
    active_today_total = shift_1_total + shift_2_total + shift_3_total

    # 5-On / 2-Off Weekly Rotation Multiplier (1.4x total headcount needed for 7-day coverage)
    total_payroll_roster = math.ceil(active_today_total * 1.4)
    weekly_off_today = total_payroll_roster - active_today_total

    roster_plan = pd.DataFrame({
        "Shift_Name": [
            "Shift 1: Morning (06:00-14:30 EST / 16:30-01:00 IST)",
            "Shift 2: Afternoon (14:00-22:30 EST / 00:30-09:00 IST)",
            "Shift 3: Night (22:00-06:30 EST / 08:30-17:00 IST)",
            "Weekly Off (WO) / Holiday Leave Pool"
        ],
        "Working_Agents": [shift_1_total, shift_2_total, shift_3_total, weekly_off_today],
        "Lunch_Wave_A": [int(opt_counts[0]), int(opt_counts[2]), int(opt_counts[4]), 0],
        "Lunch_Wave_B": [int(opt_counts[1]), int(opt_counts[3]), int(opt_counts[5]), 0],
    })

    scheduled_supply = A @ opt_counts
    coverage_df = pd.DataFrame({
        "Interval_EST": intervals,
        "Forecast_Calls": (day_df["forecast_call_volume"].values * vol_multiplier).round().astype(int),
        "Required_Agents": net_req,
        "Optimized_Staff_Supply": scheduled_supply,
        "Net_Surplus_Deficit": scheduled_supply - net_req
    })

    return roster_plan, coverage_df
