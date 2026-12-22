import pandas as pd

def validate_medicaid_dataframes(df_route, df_hours):
    errors = []
    if df_route.duplicated(subset=["reason_code"]).any():
        errors.append("Duplicate reason_code(s) found.")
    if df_route["target_queue_id"].isna().any():
        errors.append("Unmapped target_queue_id found.")
    if ((df_route["sla_pct_goal"] < 50) | (df_route["sla_pct_goal"] > 100)).any():
        errors.append("Out-of-range sla_pct_goal detected.")
    for col in ["open_time_est", "close_time_est"]:
        if not df_hours[col].astype(str).str.match(r"^\d{2}:\d{2}$").all():
            errors.append(f"Invalid time format in {col}.")
    return errors
