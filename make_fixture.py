"""Original artificial input for a parser and revision-selection baseline."""
from reportlab.pdfgen.canvas import Canvas

pages = (
    ("R1", "2026-01-01 through 2026-06-30", [("MOCK-A", "Shadow index", "2.00", "bar"), ("MOCK-B", "Shadow index", "8.00", "kPa")]),
    ("R2", "2026-07-01 onward", [("MOCK-A", "Shadow index", "3.00", "bar"), ("MOCK-B", "Shadow index", "8.00", "kPa")]),
    ("R2", "2026-07-01 onward", [("MOCK-A", "Shadow index", "4.00", "bar")]),
)
c = Canvas("process-fixture.pdf", pagesize=(560, 370), invariant=True)
c.setTitle("Fictional revision conflict fixture")
for number, (revision, active, rows) in enumerate(pages, 1):
    c.setFont("Helvetica-Bold", 20)
    c.drawString(34, 315, f"Fictional process reference / {revision}")
    c.setFont("Helvetica", 11)
    c.drawString(34, 289, f"Effective: {active}")
    c.drawString(34, 270, "Synthetic values. Not for operating equipment.")
    xs = (34, 149, 315, 405, 524)
    cells = [("Model", "Parameter", "Raw value", "Raw unit"), *rows]
    for i, row in enumerate(cells):
        top = 239 - 30 * i
        for j, cell in enumerate(row):
            left, right = xs[j:j+2]
            c.rect(left, top - 30, right - left, 30)
            c.setFont("Helvetica-Bold" if not i else "Helvetica", 12)
            c.drawString(left + 9, top - 19, cell)
    c.drawString(34, 52, f"Source page {number}")
    c.showPage()
c.save()
