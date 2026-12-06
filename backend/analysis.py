import pandas as pd

LATE_THRESHOLD = 15


def prepare(records):
    frame = pd.DataFrame(records)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["arrival_delay"] = pd.to_numeric(frame["arrival_delay"], errors="coerce")
    frame["departure_delay"] = pd.to_numeric(frame["departure_delay"], errors="coerce")
    frame["scheduled_hour"] = frame["scheduled_departure"].str[:2].astype(int) % 24

    eligible = frame.loc[
        ~frame["cancelled"] & ~frame["diverted"] & frame["arrival_delay"].notna()
    ].copy()
    eligible["late"] = eligible["arrival_delay"].ge(LATE_THRESHOLD)

    return frame, eligible


def kpis(frame, eligible):
    delayed = eligible.loc[eligible["late"], "arrival_delay"]
    rate = 100 * len(delayed) / len(eligible) if len(eligible) else None
    mean = delayed.mean() if len(delayed) else None
    return {
        "total": len(frame),
        "evaluable": len(eligible),
        "rate": rate,
        "mean": mean,
    }


def anomalies(eligible):
    daily = eligible.groupby("date")["late"].agg(vols="size", taux="mean")
    daily = daily.query("vols >= 20").copy()
    if len(daily) < 8:
        return None, daily.iloc[0:0]
    daily["taux"] *= 100
    q1, q3 = daily["taux"].quantile([0.25, 0.75])
    threshold = q3 + 1.5 * (q3 - q1)
    return threshold, daily.loc[daily["taux"] > threshold].sort_values("taux", ascending=False)


def airport_rates(eligible):
    grouped = eligible.groupby("origin")["late"].agg(total="size", rate="mean")
    return grouped.query("total >= 20").nlargest(12, "rate")["rate"].mul(100)


def add_names(frame, airlines, airports):
    result = frame
    references = [("airline", airlines), ("origin", airports), ("destination", airports)]
    for code, reference in references:
        if code not in frame or not reference:
            continue
        table = pd.DataFrame({code: list(reference), f"{code}_name": list(reference.values())})
        result = result.merge(table, on=code, how="left", validate="many_to_one")

        result[f"{code}_name"] = result[f"{code}_name"].fillna(result[code])
    return result


def airline_summary(eligible, airlines):
    grouped = eligible.groupby("airline")["late"]
    summary = pd.concat(
        [grouped.size().rename("vols"), grouped.mean().mul(100).round(1).rename("taux")],
        axis=1,
    ).reset_index()
    summary = add_names(summary, airlines, {})
    summary = summary[["airline_name", "vols", "taux"]]
    summary.columns = ["Compagnie", "Vols évaluables", "Taux de retard (%)"]
    return summary.sort_values("Taux de retard (%)", ascending=False)


def correlations(eligible):
    columns = [
        c for c in ["departure_delay", "arrival_delay", "scheduled_hour", "distance"]
        if c in eligible.columns
    ]
    return eligible[columns].corr().round(2)
