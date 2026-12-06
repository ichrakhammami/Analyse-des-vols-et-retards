from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
def build_report(frame, eligible, rate_text, mean_text, alert, triggered, limit, days):
    output = BytesIO()
    pdf = Canvas(output, pagesize=A4)
    pdf.setTitle("Rapport des vols et retards")
    pdf.setAuthor("G2-team3")
    width, height = A4
    margin = 42
    content_width = width - 2 * margin
    def label(text, x, y, size=11, bold=False, color="#172B3A"):
        pdf.setFillColor(colors.HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x, y, text)
    pdf.setFillColor(colors.HexColor("#0B706A"))
    pdf.rect(0, height - 118, width, 118, fill=1, stroke=0)
    label("Rapport des vols et retards", margin, height - 58, 26, True, "#FFFFFF")
    start = frame["date"].min().strftime("%d/%m/%Y")
    end = frame["date"].max().strftime("%d/%m/%Y")
    label(f"Période des vols retenus : du {start} au {end}", margin, height - 86, 12, color="#FFFFFF")
    cards = [
        ("Vols enregistrés", f"{len(frame):,}".replace(",", " ")),
        ("Vols en retard", rate_text),
        ("Retard moyen à l’arrivée", mean_text),
    ]
    card_width = (content_width - 24) / 3
    for index, (title, value) in enumerate(cards):
        x = margin + index * (card_width + 12)
        pdf.setFillColor(colors.HexColor("#EFF6F5"))
        pdf.roundRect(x, 618, card_width, 78, 8, fill=1, stroke=0)
        label(title, x + 11, 671, 10)
        label(value, x + 11, 638, 20, True, "#0B706A")
    label(f"{len(eligible):,} vols évaluables. Seuil de retard à l’arrivée : 15 min.".replace(",", " "), margin, 591)
    label("Le retard moyen porte sur les vols ayant atteint ce seuil.", margin, 574)
    status = "déclenchée" if triggered else "inactive" if len(eligible) else "non évaluée"
    label(f"Alerte {status} (seuil : {alert} %).", margin, 541, 12, True)
    label("Journées atypiques", margin, 490, 17, True)
    if limit is None:
        label("Données insuffisantes pour calculer un seuil fiable.", margin, 461)
    else:
        label(f"Seuil statistique : {limit:.1f} % (Q3 + 1,5 × écart interquartile).", margin, 461)
        if days.empty:
            label("Aucune journée au-dessus du seuil.", margin, 435)
        else:
            label(f"{len(days)} journée(s) au-dessus du seuil. Les 8 taux les plus élevés au maximum.", margin, 435)
            columns = [margin + 12, margin + 183, margin + 348]
            for index, row in enumerate(days.head(8).itertuples()):
                y = 378 - index * 27
                if index % 2 == 0:
                    pdf.setFillColor(colors.HexColor("#EFF6F5"))
                    pdf.rect(margin, y - 8, content_width, 27, fill=1, stroke=0)
                label(row.Index.strftime("%d/%m/%Y"), columns[0], y)
                label(str(row.vols), columns[1], y)
                label(f"{row.taux:.1f} %", columns[2], y)
            for x, title in zip(columns, ("Date", "Vols évaluables", "Taux de retard")):
                label(title, x, 409, 10, True)
    pdf.setStrokeColor(colors.HexColor("#D8E5E7"))
    pdf.line(margin, 62, width - margin, 62)
    label("G2-team3  |  Tableau de bord des vols", margin, 42, 9)
    pdf.save()
    return output.getvalue()
