import pandas as pd
import sys

def validate_medicaid_configs(
    routing_path="04_medicaid_routing_configs/medicaid_skill_routing_table.csv",
    hours_path="04_medicaid_routing_configs/interval_operating_hours.csv"
):
    errors = []
    df_route = pd.read_csv(routing_path)
    df_hours = pd.read_csv(hours_path)

    # 1. Check for duplicate reason codes
    dupes = df_route[df_route.duplicated(subset=["reason_code"], keep=False)]
    if not dupes.empty:
        errors.append(f"Duplicate reason_code(s) found: {dupes['reason_code'].tolist()}")

    # 2. Check for null/unmapped target queue IDs
    null_queues = df_route[df_route["target_queue_id"].isna() | (df_route["target_queue_id"].astype(str).str.strip() == "")]
    if not null_queues.empty:
        errors.append(f"Unmapped target_queue_id found for rows: {null_queues.index.tolist()}")

    # 3. Validate SLA goal percentage bounds (must be between 50% and 100%)
    invalid_sla = df_route[(df_route["sla_pct_goal"] < 50) | (df_route["sla_pct_goal"] > 100)]
    if not invalid_sla.empty:
        errors.append(f"Out-of-range sla_pct_goal in reason_code(s): {invalid_sla['reason_code'].tolist()}")

    # 4. Validate operating hours format (HH:MM)
    for col in ["open_time_est", "close_time_est"]:
        bad_time = df_hours[~df_hours[col].astype(str).str.match(r"^\d{2}:\d{2}$")]
        if not bad_time.empty:
            errors.append(f"Invalid time format in {col}: {bad_time[col].tolist()}")

    print("=" * 65)
    print("MEDICAID ROUTING & QUEUE CONFIGURATION AUDIT")
    print("=" * 65)
    if errors:
        print("❌ VALIDATION FAILED:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)
    else:
        print(f"✅ ALL CHECKS PASSED ({len(df_route)} routing codes & {len(df_hours)} queue schedules validated).")

if __name__ == "__main__":
    validate_medicaid_configs()
