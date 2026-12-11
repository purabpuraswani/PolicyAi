from pathlib import Path
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas


def main():
    directory = Path(__file__).resolve().parents[1] / "data/demo_documents"
    directory.mkdir(exist_ok=True, parents=True)
    for subject, phrase, audience in [
        (
            "Rural Digital Skills",
            "Village keyboard studio",
            "Rural learners seeking digital skills training.",
        ),
        (
            "Student Technology",
            "Campus device library",
            "Students seeking access to learning technology.",
        ),
    ]:
        title = f"Sample {subject} Assistance Policy"
        pdf = Canvas(str(directory / (title + ".pdf")), pagesize=(595, 842))
        pdf.setTitle(title)
        pdf.setFillColor(HexColor("#102A43"))
        pdf.rect(0, 710, 595, 132, fill=1, stroke=0)
        pdf.setFillColorRGB(1, 1, 1)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(36, 794, "SYNTHETIC EDUCATIONAL DEMONSTRATION DOCUMENT")
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(36, 747, title)
        for i, (heading, body) in enumerate(
            [
                (
                    "Overview",
                    phrase
                    + " provides a fictional setting for a software demonstration.",
                ),
                ("Beneficiaries", audience),
                ("Benefits", "Supervised access to a shared learning workstation."),
                (
                    "Eligibility",
                    "Participation is limited to the fictional classroom exercise.",
                ),
                (
                    "Application process",
                    "Contact the facilitator during the classroom demonstration.",
                ),
            ]
        ):
            y = 654 - 97 * i
            pdf.setFillColor(HexColor("#087F8C"))
            pdf.setFont("Helvetica-Bold", 15)
            pdf.drawString(36, y, heading)
            pdf.setFillColor(HexColor("#102A43"))
            pdf.setFont("Helvetica", 11)
            pdf.drawString(36, y - 25, body)
        pdf.drawString(36, 42, "Fictional policy | Classroom use only")
        pdf.drawRightString(555, 42, "1")
        pdf.save()


if __name__ == "__main__":
    main()
