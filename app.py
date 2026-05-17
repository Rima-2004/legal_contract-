from flask import Flask, render_template, request, send_file
import os
import fitz  # PyMuPDF
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from groq import Groq
from dotenv import load_dotenv

# ---------------- BASIC APP SETUP ----------------

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
REPORT_FOLDER = "reports"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORT_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ---------------- LOAD ENV & GROQ ----------------

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ---------------- HELPER FUNCTIONS ----------------

def extract_text_from_pdf(path):
    text = ""
    doc = fitz.open(path)

    for page in doc:
        text += page.get_text()

    return text


def detect_risk(clause):
    clause = clause.lower()

    if "terminate" in clause or "penalty" in clause or "liable" in clause:
        return "High Risk"

    elif "payment" in clause or "fee" in clause:
        return "Medium Risk"

    else:
        return "Low Risk"


def compare_clause(clause):
    clause = clause.lower()

    if "terminate" in clause:
        return "Differs from standard termination clause"

    elif "payment" in clause:
        return "Mostly matches standard payment clause"

    else:
        return "Standard clause"


# SAFE AI FUNCTION
def explain_clause_ai(clause):

    try:
        prompt = (
            "Explain the following legal clause in very simple English "
            "for a beginner:\n\n" + clause
        )

        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )

        return completion.choices[0].message.content

    except Exception as e:
        return f"AI Error: {str(e)}"


def generate_report(results):

    path = os.path.join(REPORT_FOLDER, "contract_report.pdf")

    c = canvas.Canvas(path, pagesize=A4)

    text = c.beginText(40, 800)
    text.setFont("Helvetica", 10)

    for r in results:

        text.textLine("Clause:")
        text.textLine(r["clause"])

        text.textLine("Risk: " + r["risk"])

        text.textLine("Explanation:")
        text.textLine(r["explanation"])

        text.textLine("Comparison: " + r["comparison"])

        text.textLine("-" * 90)

    c.drawText(text)
    c.save()

    return path


# ---------------- MAIN ROUTES ----------------

@app.route("/", methods=["GET", "POST"])
def index():

    results = []
    report_ready = False

    if request.method == "POST":

        print("FORM SUBMITTED")

        text = ""

        # OPTION 1: FILE UPLOAD
        file = request.files.get("file")

        if file and file.filename != "":

            filename = file.filename

            filepath = os.path.join(UPLOAD_FOLDER, filename)

            file.save(filepath)

            if filename.endswith(".pdf"):
                text = extract_text_from_pdf(filepath)

            else:
                with open(filepath, "r", encoding="utf-8") as f:
                    text = f.read()

        # OPTION 2: MANUAL TEXT INPUT
        else:

            text = request.form.get("manual_text", "")

        print("TEXT RECEIVED:", text)

        # LIMIT CLAUSES
        clauses = text.split(".")[:3]

        for clause in clauses:

            clause = clause.strip()

            if len(clause) < 5:
                continue

            results.append({

                "clause": clause,

                "risk": detect_risk(clause),

                # SAFE AI CALL
                "explanation": explain_clause_ai(clause),

                "comparison": compare_clause(clause)

            })

        print("RESULTS:", results)

        if results:

            generate_report(results)

            report_ready = True

    return render_template(
        "index.html",
        results=results,
        report_ready=report_ready
    )


@app.route("/download_report")
def download_report():

    path = os.path.join(REPORT_FOLDER, "contract_report.pdf")

    return send_file(path, as_attachment=True)


@app.route("/chatbot", methods=["GET", "POST"])
def chatbot():

    answer = ""

    if request.method == "POST":

        question = request.form["question"]

        try:

            completion = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": question}],
                temperature=0.3
            )

            answer = completion.choices[0].message.content

        except Exception as e:

            answer = f"Error: {str(e)}"

    return render_template("chatbot.html", answer=answer)


# ---------------- RUN SERVER ----------------

if __name__ == "__main__":
    app.run(debug=True)