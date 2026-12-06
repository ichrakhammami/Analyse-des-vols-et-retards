from datetime import datetime, time, timedelta

from matplotlib.figure import Figure
import pandas as pd
import streamlit as st
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from backend.analysis import add_names, airport_rates, anomalies, prepare
from backend.database import DATABASE_NAME, aggregate_delays, connect, ensure_indexes
from frontend.flight_form import show_delete_form, show_edit_form, show_flight_form
from backend.report import build_report
from frontend.bonuses import show_analytics_bonuses, show_email_alert


@st.cache_resource
def get_database():
    return connect()[DATABASE_NAME]


@st.cache_data(ttl=600, show_spinner="Chargement des vols depuis MongoDB…")
def load_records(_collection, filters):
    return list(_collection.find(filters, {"_id": 0}))


def show_analysis(collection, filters, airline_names, airport_names, alert):
    records = load_records(collection, filters)
    if not records:
        st.info("Aucun vol ne correspond à ces filtres.")
        return
    frame, eligible = prepare(records)
    delayed = eligible.loc[eligible["late"], "arrival_delay"]
    rate = 100 * len(delayed) / len(eligible) if len(eligible) else None

    rate_text = f"{rate:.1f} %" if rate is not None else "—"
    mean_text = f"{delayed.mean():.1f} min" if len(delayed) else "—"
    triggered = rate is not None and rate >= alert
    limit, days = anomalies(eligible)

    total_kpi, rate_kpi, delay_kpi = st.columns(3)
    total_kpi.metric("Vols enregistrés", f"{len(frame):,}".replace(",", " "), border=True)
    rate_kpi.metric("Vols en retard", rate_text, border=True)
    delay_kpi.metric("Retard moyen à l’arrivée", mean_text, border=True)
    st.caption(f"{len(eligible):,} vols évaluables. Retard moyen calculé sur les vols arrivés avec au moins 15 min de retard.".replace(",", " "))
    st.download_button(
        "Télécharger le rapport PDF",
        data=build_report(frame, eligible, rate_text, mean_text, alert, triggered, limit, days),
        file_name="rapport-vols-et-retards.pdf",
        mime="application/pdf",
        on_click="ignore",
    )
    if triggered:
        st.warning(f"Alerte automatique · le taux de retard de {rate:.1f} % atteint le seuil de {alert} %.")

    show_email_alert(collection, filters, alert, rate, triggered)

    if eligible.empty:
        st.info("La sélection ne contient aucun retard à l’arrivée mesurable.")
    else:
        show_charts(collection, filters, eligible, airline_names, airport_names)
        show_anomalies(limit, days)
        show_analytics_bonuses(eligible)

    st.subheader("Détail des vols")
    fields = ["date", "airline_name", "flight_number", "origin_name", "destination_name",
              "scheduled_departure", "arrival_delay", "cancelled", "diverted"]
    latest = frame.sort_values("date", ascending=False).head(200)
    preview = add_names(latest, airline_names, airport_names)[fields].copy()
    preview["date"] = preview["date"].dt.date
    preview["scheduled_departure"] = preview["scheduled_departure"].str.replace(
        r"^(..)(..)$", r"\1:\2", regex=True
    )
    preview.columns = ["Date", "Compagnie", "Vol", "Départ", "Arrivée", "Départ prévu",
                       "Retard à l’arrivée (min)", "Annulé", "Dérouté"]
    st.caption("Jusqu’à 200 vols affichés, du plus récent au plus ancien.")
    st.dataframe(preview, hide_index=True)


def show_charts(collection, filters, eligible, airline_names, airport_names):
    st.subheader("Évolution mensuelle")
    months = aggregate_delays(collection, filters, {"$dateToString": {"date": "$date", "format": "%Y-%m"}})
    by_month = pd.DataFrame(months).set_index("_id")["rate"].dropna().rename("Taux de retard (%)")
    if len(by_month) == 1:
        st.bar_chart(by_month)
    else:
        st.line_chart(by_month)

    left, right = st.columns(2)
    with left:
        st.subheader("Taux par compagnie")
        airlines = pd.DataFrame(aggregate_delays(collection, filters, "$airline"))
        airlines = airlines.dropna(subset=["rate"]).rename(columns={"_id": "airline"})
        airlines = add_names(airlines, airline_names, airport_names)
        rates = airlines.set_index(airlines["airline"] + " · " + airlines["airline_name"])["rate"]
        st.bar_chart(rates.rename("Taux de retard (%)"), horizontal=True)
    with right:
        st.subheader("Taux par aéroport de départ")
        airports = airport_rates(eligible)
        if airports.empty:
            st.caption("Aucun aéroport n’atteint le minimum de 20 vols évaluables.")
        else:
            table = add_names(
                airports.rename("rate").rename_axis("origin").reset_index(),
                airline_names, airport_names,
            )
            chart = table.set_index(table["origin"] + " · " + table["origin_name"])["rate"]
            st.bar_chart(chart.rename("Taux de retard (%)"), horizontal=True)
        st.caption("Jusqu’à 12 aéroports, avec au moins 20 vols évaluables chacun.")

    left, right = st.columns(2)
    with left:
        st.subheader("Taux par heure de départ prévue")
        hourly = eligible.groupby("scheduled_hour")["late"].mean().mul(100)
        hourly.index = [f"{hour:02d} h" for hour in hourly.index]
        st.bar_chart(hourly.rename("Taux de retard (%)"))
    with right:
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
        days.reset_index().assign(date=lambda data: data["date"].dt.date, taux=lambda data: data["taux"].round(1))
        .rename(columns={"date": "Date", "vols": "Vols évaluables", "taux": "Taux de retard (%)"}),
        hide_index=True,
    )

def main():
    st.set_page_config(page_title="Vols et retards", page_icon="✈️", layout="wide")
    st.title("Vols et retards aéroportuaires", anchor=False)
    db = get_database()
    collection = db.flights
    try:
        first = collection.find_one(sort=[("date", ASCENDING)])
        if first is None:
            st.info("Importe les CSV avec `python -m backend.etl`, puis recharge cette page.")          
            return
        last = collection.find_one(sort=[("date", DESCENDING)])
        airlines = {row["_id"]: row["name"] for row in db.airlines.find()}
        airports = {row["_id"]: row["name"] for row in db.airports.find()}
        airline_codes = sorted(collection.distinct("airline"))
        origin_codes = sorted(collection.distinct("origin"))
        ensure_indexes(db)
    except PyMongoError:
        st.error("MongoDB est inaccessible. Vérifie que le serveur est démarré et que MONGODB_URI est correcte.")
        return

    st.sidebar.header("Filtres")
    full_period = (first["date"].date(), last["date"].date())
    dates = st.sidebar.date_input(
        "Période", value=full_period, key="period", format="DD/MM/YYYY",
    )
    carriers = st.sidebar.multiselect(
        "Compagnies", airline_codes, key="carrier_filter",
        placeholder="Toutes les compagnies", format_func=lambda code: f"{code} · {airlines.get(code, code)}"
    )
    origins = st.sidebar.multiselect(
        "Aéroports de départ", origin_codes, key="origin_filter",
        placeholder="Tous les aéroports", format_func=lambda code: f"{code} · {airports.get(code, code)}"
    )
    st.sidebar.button(
        "Réinitialiser les filtres",
        on_click=st.session_state.update,
        kwargs={"period": full_period, "carrier_filter": [], "origin_filter": []},
        width="stretch",
    )
    st.sidebar.divider()
    alert = st.sidebar.slider("Seuil d’alerte (%)", 0, 100, 30)
    dashboard, add, edit, delete = st.tabs(
        ["Tableau de bord", "Ajouter un vol", "Modifier un vol", "Supprimer un vol"]
    )
    with add:
        show_flight_form(collection, airlines, airports)
    with edit:
        show_edit_form(collection)
    with delete:
        show_delete_form(collection)
    with dashboard:
        if len(dates) == 1:
            st.info("Sélectionne une date de fin.")
            return
        filters = {}
        if len(dates) == 2:
            filters["date"] = {
                "$gte": datetime.combine(dates[0], time.min),
                "$lt": datetime.combine(dates[1] + timedelta(days=1), time.min),
            }
        if carriers:
            filters["airline"] = {"$in": carriers}
        if origins:
            filters["origin"] = {"$in": origins}
        try:
            show_analysis(collection, filters, airlines, airports, alert)
        except PyMongoError:
            st.error("La lecture des vols dans MongoDB a échoué.")


if __name__ == "__main__":
    main()
