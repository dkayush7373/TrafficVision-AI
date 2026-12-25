from io import BytesIO

from reportlab.pdfgen.canvas import Canvas


def report(rows, title="Review log"):
    out = BytesIO()
    page = Canvas(out)

    def heading():
        page.setFont("Helvetica-Bold", 17)
        page.drawString(40, 790, "TRAFFIC AI    /    " + title)
        page.setFont("Helvetica", 10)
        page.drawString(40, 765, "DEMO - NOT A LEGAL NOTICE")

    heading()
    y = 730
    for r in rows:
        if y < 65:
            page.showPage()
            heading()
            y = 730
        page.drawString(
            40,
            y,
            f"#{r['id']}   {r['ts'][:19]} UTC   {r['camera_id']}    {r['type']}    {r['vehicle_class']}    {r['status']}",
        )
        y -= 20
    page.save()
    return out.getvalue()


def challan(db, key):
    row = db.db.execute(
        "SELECT * FROM violations WHERE id=? AND status='approved'", (key,)
    ).fetchone()
    if not row:
        raise PermissionError("Review required")
    buf = BytesIO()
    page = Canvas(buf)
    page.setFillColorRGB(0.85, 0.86, 0.87)
    page.saveState()
    page.translate(70, 220)
    page.rotate(45)
    page.setFont("Helvetica-Bold", 36)
    page.drawString(0, 0, "DEMO - NOT A LEGAL NOTICE")
    page.restoreState()
    page.setFillColorRGB(0.07, 0.1, 0.15)
    page.setFont("Helvetica-Bold", 20)
    page.drawString(45, 760, "Traffic AI  /  Demo challan")
    page.setFont("Helvetica", 12)
    for i, k in enumerate(
        (
            "id",
            "ts",
            "camera_id",
            "type",
            "track_id",
            "vehicle_class",
            "colour",
            "plate",
            "speed_kmh",
            "status",
        )
    ):
        page.drawString(
            45,
            710 - 28 * i,
            f"{k.upper()}     {row[k] if row[k] is not None else 'Unavailable'}",
        )
    page.drawString(45, 100, "DEMO - NOT A LEGAL NOTICE")
    page.save()
    return buf.getvalue()
