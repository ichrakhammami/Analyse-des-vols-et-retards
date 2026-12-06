from sklearn.ensemble import IsolationForest
def detect_unusual_days(eligible):
    """Rank unusual days using eligible volume, delay rate and average arrival delay."""
    days = eligible.groupby("date").agg(
        vols=("late", "size"),
        taux=("late", "mean"),
        retard_moyen=("arrival_delay", "mean"),
    )
    days = days.loc[days["vols"].ge(20)].copy()
    if len(days) < 20:
        return None
    days["taux"] *= 100
    model = IsolationForest(contamination=0.05, random_state=42)
    model.fit(days)
    flagged = days.loc[model.predict(days) == -1].copy()
    flagged["score"] = -model.decision_function(flagged) if not flagged.empty else []
    return flagged.sort_values("score", ascending=False)
