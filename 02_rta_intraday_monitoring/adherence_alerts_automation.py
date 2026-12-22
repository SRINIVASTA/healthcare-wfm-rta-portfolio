import pandas as pd

def filter_adherence_alerts(df_log, late_threshold_mins=5, min_adherence_pct=92.0):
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
