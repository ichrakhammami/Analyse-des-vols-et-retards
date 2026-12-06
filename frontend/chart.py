import streamlit as st
from matplotlib.figure import Figure

from backend.analysis import airport_rates


def show_stat_charts(eligible, airport_names):
    left, right = st.columns(2)
    with left:
        st.subheader("Taux par aéroport de départ")
        airports = airport_rates(eligible)
        if airports.empty:
            st.caption("Aucun aéroport n’atteint le minimum de 20 vols évaluables.")
        else:
            airports.index = [f"{code} · {airport_names.get(code, code)}" for code in airports.index]
            st.bar_chart(airports.rename("Taux de retard (%)"), horizontal=True)
        st.caption("Jusqu’à 12 aéroports, avec au moins 20 vols évaluables chacun.")
    with right:
        st.subheader("Taux par heure de départ prévue")
        hourly = eligible.groupby("scheduled_hour")["late"].mean().mul(100)
        hourly.index = [f"{hour:02d} h" for hour in hourly.index]
        st.bar_chart(hourly.rename("Taux de retard (%)"))

    st.subheader("Distribution des écarts à l’arrivée")
    fig = Figure(figsize=(6, 3), layout="constrained")
    ax = fig.subplots()
    ax.hist(eligible["arrival_delay"], bins=40, color="#247E88")
    ax.axvline(15, color="#A64725", linestyle="--", label="Seuil de 15 min")
    ax.set(xlabel="Écart à l’arrivée (min)", ylabel="Nombre de vols")
    ax.legend()
    st.pyplot(fig)


def show_anomalies(limit, days):
    st.subheader("Journées atypiques")
    if limit is None:
        st.caption("Il faut au moins huit jours comptant chacun 20 vols évaluables.")
        return
    st.caption(f"Seuil statistique de {limit:.1f} % (Q3 + 1,5 × écart interquartile).")
    if days.empty:
        st.info("Aucune journée au-dessus du seuil sur cette sélection.")
        return
    st.dataframe(
        days.reset_index()
        .assign(date=lambda data: data["date"].dt.date, taux=lambda data: data["taux"].round(1))
        .rename(columns={"date": "Date", "vols": "Vols évaluables", "taux": "Taux de retard (%)"}),
        hide_index=True,
    )