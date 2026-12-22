import pandas as pd

def run_adherence_audit(login_csv_path="data/simulated_agent_login_logs.csv", late_threshold_mins=5, min_adherence_pct=92.0):
    df = pd.read_csv(login_csv_path)

    # Filter agents breaching late login threshold or schedule adherence SLA
    alerts = df[
        (df["late_minutes"] > late_threshold_mins) |
        (df["schedule_adherence_pct"] < min_adherence_pct)
    ].copy()

    alerts["alert_reason"] = alerts.apply(
        lambda r: "Late Login (>5m) & Low Adherence"
        if (r["late_minutes"] > late_threshold_mins and r["schedule_adherence_pct"] < min_adherence_pct)
        else ("Late Login (>5m)" if r["late_minutes"] > late_threshold_mins else "Low Schedule Adherence (<92%)"),
        axis=1
    )

    alerts = alerts.sort_values(by=["date", "late_minutes"], ascending=[True, False])

    print("=" * 65)
    print(f"RTA SCHEDULE ADHERENCE AUDIT | Total Exceptions Flagged: {len(alerts)}")
    print("=" * 65)
    if alerts.empty:
        print("All agents within adherence thresholds.")
    else:
        print(alerts[["date", "agent_id", "scheduled_start_est", "actual_login_est", "late_minutes", "schedule_adherence_pct", "alert_reason"]].to_string(index=False))

    return alerts

if __name__ == "__main__":
    run_adherence_audit()
