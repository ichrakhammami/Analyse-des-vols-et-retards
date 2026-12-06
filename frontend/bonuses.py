import smtplib

import pandas as pd
import streamlit as st
from pymongo.errors import PyMongoError

from backend.anomaly_ai import detect_unusual_days
from backend.email_alert import send_alert_once, smtp_config
from backend.prediction import forecast_delay_rate


@st.cache_data(ttl=600, show_spinner=False)
def calculate_bonuses(eligible):
    return forecast_delay_rate(eligible), detect_unusual_days(eligible)


def show_email_alert(collection, filters, threshold, rate, triggered):
    config = smtp_config()
    enabled = st.checkbox("Activer les alertes e-mail pour cette session", disabled=config is None)
    if config is None:
        st.caption("Configure les variables SMTP indiquées dans le README pour activer l’envoi.")
    if not enabled or not triggered:
        return
    try:
        status = send_alert_once(collection.database.email_alerts, config, filters, threshold, rate)
    except (OSError, ValueError, smtplib.SMTPException, PyMongoError):
        st.error("Envoi non confirmé. Vérifie la configuration SMTP et le journal email_alerts.")
        return
    if status == "sent":
        st.success("Alerte e-mail enregistrée comme envoyée pour cette sélection et ce seuil.")
    else:
        st.warning("Une tentative existe déjà pour cette alerte. Vérifie le journal email_alerts.")


def show_analytics_bonuses(eligible):
    forecast, unusual = calculate_bonuses(eligible)
    with st.expander("Prévision du taux de retard à 7 jours"):
        if forecast is None:
            st.info("Sélectionne au moins 35 jours avec suffisamment de données et 7 derniers jours consécutifs.")
        else:
            daily, projection, errors, test_count = forecast
            observed = daily.tail(28).rename("Observations (%)")
            st.line_chart(pd.concat([observed, projection], axis=1))
            st.dataframe(projection.rename_axis("Date").round(2).to_frame())
            st.caption(
                f"Projection après le {daily.index[-1]:%d/%m/%Y}. "
                f"Test à un jour sur {test_count} jours. Erreur moyenne de la moyenne mobile : "
                f"{errors['model']:.2f} points, contre {errors['reference']:.2f} pour la valeur de la veille."
            )
    with st.expander("Journées atypiques détectées par Isolation Forest"):
        if unusual is None:
            st.info("Il faut au moins 20 journées avec 20 vols évaluables chacune.")
        elif unusual.empty:
            st.info("Le modèle n’a signalé aucune journée sur cette sélection.")
        else:
            display = unusual.reset_index().rename(columns={
                "date": "Date", "vols": "Vols évaluables", "taux": "Taux de retard (%)",
                "retard_moyen": "Écart moyen à l’arrivée (min)", "score": "Score d’atypicité",
            })
            display["Date"] = display["Date"].dt.date
            st.dataframe(display.round(3), hide_index=True)
            st.caption("Le score classe les journées à examiner selon le volume, le taux et l’écart moyen à l’arrivée.")
