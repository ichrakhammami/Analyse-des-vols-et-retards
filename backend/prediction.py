import pandas as pd
def forecast_delay_rate(eligible):
    """Backtest a seven-day moving average, then project the next seven days."""
    daily = eligible.groupby("date")["late"].mean().mul(100).asfreq("D")
    if len(daily) < 35 or daily.tail(7).isna().any():
        return None

    test = pd.DataFrame({
        "observed": daily,
        "model": daily.shift(1).rolling(7).mean(),
        "reference": daily.shift(1),
    }).iloc[int(len(daily) * 0.8):].dropna()
    if len(test) < 7:
        return None

    history = daily.tail(7).tolist()
    values = []
    for _ in range(7):
        value = sum(history[-7:]) / 7
        values.append(value)
        history.append(value)
    dates = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=7)
    projection = pd.Series(values, index=dates, name="Prévision (%)")
    mae = (test[["model", "reference"]].sub(test["observed"], axis=0)).abs().mean()
    return daily, projection, mae, len(test)
