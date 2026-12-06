from datetime import date, datetime, time
import streamlit as st
from pymongo.errors import DuplicateKeyError, PyMongoError


def show_flight_form(collection, airlines, airports):
    st.subheader("Ajouter un vol")
    st.caption("Saisis le retard à l’arrivée en minutes. Une valeur négative indique une arrivée en avance.")

    with st.form("flight"):
        flight_date = st.date_input(
            "Date du vol",
            value=None,
            min_value=date(1900, 1, 1),
            max_value=date.today()
        )

        first, second = st.columns(2)

        airline = first.selectbox(
            "Compagnie", sorted(airlines), index=None,
            placeholder="Choisis une compagnie",
            format_func=lambda code: f"{code} · {airlines[code]}",
        )

        number = second.text_input("Numéro de vol", max_chars=4)

        origin = first.selectbox(
            "Aéroport de départ", sorted(airports), index=None,
            placeholder="Choisis un aéroport",
            format_func=lambda code: f"{code} · {airports[code]}",
        )

        destination = second.selectbox(
            "Aéroport d’arrivée", sorted(airports), index=None,
            placeholder="Choisis un aéroport",
            format_func=lambda code: f"{code} · {airports[code]}",
        )

        departure = first.time_input(
            "Heure de départ prévue", value=None, step=60
        )

        delay = second.number_input(
            "Retard à l’arrivée (min)",
            min_value=-180, max_value=3000,
            value=None, step=1,
        )

        submitted = st.form_submit_button(
            "Enregistrer le vol", type="primary"
        )

    if not submitted:
        return

    if any(value is None for value in (
        flight_date, airline, origin, destination, departure, delay
    )):
        st.error("Renseigne tous les champs, y compris le retard (0 si le vol est à l’heure).")
        return

    if not number.isascii() or not number.isdigit() or not 1 <= int(number) <= 9999:
        st.error("Le numéro de vol doit être un entier compris entre 1 et 9999.")
        return

    if origin == destination:
        st.error("Les aéroports de départ et d’arrivée doivent être différents.")
        return

    try:
        with st.spinner("Enregistrement du vol…"):
            collection.insert_one({
                "date": datetime.combine(flight_date, time.min),
                "airline": airline,
                "flight_number": str(int(number)),
                "origin": origin,
                "destination": destination,
                "scheduled_departure": departure.strftime("%H%M"),
                "departure_delay": None,
                "arrival_delay": int(delay),
                "cancelled": False,
                "diverted": False,
            })

    except DuplicateKeyError:
        st.error("Ce vol est déjà enregistré.")

    except PyMongoError:
        st.error("L’enregistrement dans MongoDB a échoué. Réessaie après avoir vérifié la connexion.")

    else:
        st.cache_data.clear()
        st.success("Vol enregistré. Les indicateurs en tiennent compte si les filtres incluent ce vol.")


def _choose_flight(collection, label):
    flights = list(collection.find().sort("date", -1).limit(50))
    if not flights:
        st.info("Aucun vol disponible.")
        return None
    by_id = {str(flight["_id"]): flight for flight in flights}

    def describe(flight_id):
        flight = by_id[flight_id]
        hour = flight["scheduled_departure"]
        return (f"{flight['date']:%d/%m/%Y} · {flight['airline']}{flight['flight_number']} · "
                f"{flight['origin']} → {flight['destination']} · {hour[:2]}:{hour[2:]}")

    choice = st.selectbox(
        label, list(by_id), index=None,
        placeholder="Choisis un vol", format_func=describe,
    )
    return by_id[choice] if choice else None


def show_edit_form(collection):
    st.subheader("Modifier un vol")
    st.caption("Choisis l’un des 50 derniers vols enregistrés, puis corrige son retard ou son statut.")
    flight = _choose_flight(collection, "Vol à modifier")
    if flight is None:
        return
    current_delay = flight.get("arrival_delay")

    with st.form(f"edit_{flight['_id']}"):
        first, second = st.columns(2)
        cancelled = first.checkbox("Annulé", value=bool(flight["cancelled"]))
        diverted = second.checkbox("Dérouté", value=bool(flight["diverted"]))
        delay = st.number_input(
            "Retard à l’arrivée (min)",
            min_value=-180, max_value=3000, step=1,
            value=int(current_delay) if current_delay is not None else None,
        )
        submitted = st.form_submit_button("Enregistrer les modifications", type="primary")

    if not submitted:
        return

    if cancelled and diverted:
        st.error("Un vol ne peut pas être à la fois annulé et dérouté.")
        return
    if not cancelled and not diverted and delay is None:
        st.error("Renseigne le retard à l’arrivée (0 si le vol est à l’heure).")
        return

    new_delay = None if cancelled or diverted else int(delay)
    try:
        with st.spinner("Modification du vol…"):
            collection.update_one(
                {"_id": flight["_id"]},
                {"$set": {"arrival_delay": new_delay, "cancelled": cancelled, "diverted": diverted}},
            )
    except PyMongoError:
        st.error("La modification dans MongoDB a échoué. Réessaie après avoir vérifié la connexion.")
    else:
        st.cache_data.clear()
        st.success("Vol modifié. Le tableau de bord tient compte de la modification.")


def show_delete_form(collection):
    st.subheader("Supprimer un vol")
    st.caption("Choisis l’un des 50 derniers vols enregistrés. La suppression est définitive.")
    flight = _choose_flight(collection, "Vol à supprimer")
    if flight is None:
        return

    with st.form(f"delete_{flight['_id']}"):
        confirmed = st.checkbox("Je confirme la suppression définitive de ce vol")
        submitted = st.form_submit_button("Supprimer le vol", type="primary")

    if not submitted:
        return

    if not confirmed:
        st.error("Coche la case de confirmation avant de supprimer.")
        return

    try:
        with st.spinner("Suppression du vol…"):
            result = collection.delete_one({"_id": flight["_id"]})
    except PyMongoError:
        st.error("La suppression dans MongoDB a échoué. Réessaie après avoir vérifié la connexion.")
    else:
        st.cache_data.clear()
        if result.deleted_count:
            st.success("Vol supprimé.")
        else:
            st.warning("Ce vol n’existe plus.")
