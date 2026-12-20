
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
import sqlite3
import os
import joblib

# --------------------------------
# PROJECT SETTINGS
# --------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates")
)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "kisanmitra_project_secret_key"
)

DATABASE = os.path.join(BASE_DIR, "kisanmitra.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
MODEL_PATH = os.path.join(BASE_DIR, "ai_model", "crop_model.pkl")

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# --------------------------------
# LOAD SAVED MODEL
# --------------------------------

crop_model = None

try:
    if os.path.exists(MODEL_PATH):
        crop_model = joblib.load(MODEL_PATH)
        print("Crop model loaded successfully.")
    else:
        print("Crop model file not found.")

except Exception as e:
    print("MODEL LOADING ERROR:", e)


# --------------------------------
# FILE VALIDATION
# --------------------------------

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# --------------------------------
# CROP SUGGESTION SYSTEM
# --------------------------------

def get_crop_suggestions(farmer):

    soil = str(farmer["soil_type"] or "").strip()
    season = str(farmer["season"] or "").strip()
    water = str(farmer["water_availability"] or "").strip()

    soil_lower = soil.lower()
    season_lower = season.lower()
    water_lower = water.lower()

    crop_rules = {
        "काली": {
            "बरसात": ["सोयाबीन", "कपास", "अरहर"],
            "सर्दी": ["चना", "गेहूँ", "मसूर"],
            "गर्मी": ["मूंग", "तिल"]
        },
        "लाल": {
            "बरसात": ["अरहर", "बाजरा", "मूंगफली"],
            "सर्दी": ["चना", "मसूर", "सरसों"],
            "गर्मी": ["मूंग", "तिल"]
        },
        "रेतीली": {
            "बरसात": ["बाजरा", "तिल", "मूंगफली"],
            "सर्दी": ["चना", "सरसों"],
            "गर्मी": ["मूंग", "तिल"]
        },
        "चिकनी": {
            "बरसात": ["धान", "मक्का", "अरहर"],
            "सर्दी": ["गेहूँ", "चना", "मसूर"],
            "गर्मी": ["मूंग", "मक्का"]
        },
        "दोमट": {
            "बरसात": ["मक्का", "सोयाबीन", "धान"],
            "सर्दी": ["गेहूँ", "चना", "सरसों"],
            "गर्मी": ["मूंग", "मक्का"]
        }
    }

    soil_key = None

    for key in crop_rules:
        if key in soil_lower:
            soil_key = key
            break

    season_names = {
        "बरसात": ["बरसात", "बारिश", "rain", "kharif", "खरीफ"],
        "सर्दी": ["सर्दी", "शीत", "winter", "rabi", "रबी"],
        "गर्मी": ["गर्मी", "summer", "zaid", "जायद"]
    }

    season_key = None

    for key, values in season_names.items():
        if any(value in season_lower for value in values):
            season_key = key
            break

    if not soil_key or not season_key:
        return []

    selected_crops = crop_rules[soil_key][season_key]

    if "कम" in water_lower:
        water_note = (
            "आपने पानी की उपलब्धता कम बताई है। "
            "फसल की पानी की जरूरत और स्थानीय परिस्थितियों की जाँच करके ही चुनाव करें।"
        )

    elif "थोड़ा" in water_lower or "सीमित" in water_lower:
        water_note = (
            "आपने पानी की उपलब्धता सीमित बताई है। "
            "बुवाई से पहले सिंचाई की व्यवस्था जाँच लें।"
        )

    elif "बारिश" in water_lower:
        water_note = (
            "आपने बारिश के पानी पर निर्भरता बताई है। "
            "स्थानीय वर्षा और पानी की उपलब्धता को ध्यान में रखें।"
        )

    else:
        water_note = (
            "बुवाई से पहले फसल की पानी की जरूरत और सिंचाई की व्यवस्था जाँचें।"
        )

    recommendations = []

    for index, crop in enumerate(selected_crops):

        if crop in ["चना", "मसूर", "अरहर", "मूंग"]:
            crop_info = "यह दलहन फसल है."

        elif crop in ["सरसों", "तिल", "मूंगफली", "सोयाबीन"]:
            crop_info = "यह तिलहन फसल है।"

        elif crop == "कपास":
            crop_info = "यह एक व्यावसायिक फसल है।"

        else:
            crop_info = "यह अनाज वाली फसल है।"

        reason = (
            f"आपने {soil} मिट्टी और {season} का मौसम चुना है। "
            f"इन्हीं जानकारियों के आधार पर {crop} को एक संभावित विकल्प के रूप में दिखाया गया है।"
        )

        recommendations.append({
            "name": crop,
            "reason": reason,
            "crop_info": crop_info,
            "water_note": water_note,
            "rank": index + 1
        })

    return recommendations


# --------------------------------
# DATABASE CONNECTION
# --------------------------------

def get_database():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    return connection


# --------------------------------
# CREATE DATABASE TABLE
# --------------------------------

def init_database():

    connection = get_database()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS farmer_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                state TEXT NOT NULL,
                district TEXT NOT NULL,
                soil_type TEXT NOT NULL,
                land_area TEXT NOT NULL,
                water_availability TEXT NOT NULL,
                season TEXT NOT NULL,
                previous_crop TEXT,
                has_soil_report TEXT NOT NULL,
                soil_report TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()
        print("Database initialized successfully.")

    finally:
        connection.close()


# IMPORTANT: Initialize database when Gunicorn imports this file.
init_database()


# --------------------------------
# HOME PAGE
# --------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# --------------------------------
# FARMER INFORMATION FORM
# --------------------------------

@app.route("/form", methods=["GET", "POST"])
def farmer_form():

    if request.method == "POST":

        state = request.form.get("state", "").strip()
        district = request.form.get("district", "").strip()
        soil_type = request.form.get("soil_type", "").strip()
        land_area = request.form.get("land_area", "").strip()

        water_availability = request.form.get(
            "water_availability", ""
        ).strip()

        season = request.form.get("season", "").strip()

        previous_crop = request.form.get(
            "previous_crop", ""
        ).strip()

        has_soil_report = request.form.get(
            "has_soil_report", ""
        ).strip()

        if not all([
            state,
            district,
            soil_type,
            land_area,
            water_availability,
            season,
            has_soil_report
        ]):
            flash("कृपया सभी जरूरी जानकारी भरें।", "error")
            return redirect(url_for("farmer_form"))

        if has_soil_report not in ["yes", "no"]:
            flash("कृपया मिट्टी की रिपोर्ट का सही विकल्प चुनें।", "error")
            return redirect(url_for("farmer_form"))

        soil_report_name = None
        uploaded_file = request.files.get("soil_report")

        if has_soil_report == "yes":

            if not uploaded_file or not uploaded_file.filename:
                flash("कृपया मिट्टी की रिपोर्ट की फाइल चुनें।", "error")
                return redirect(url_for("farmer_form"))

            if not allowed_file(uploaded_file.filename):
                flash(
                    "केवल PDF, JPG, JPEG और PNG फाइल अपलोड करें।",
                    "error"
                )
                return redirect(url_for("farmer_form"))

            original_name = secure_filename(uploaded_file.filename)

            if not original_name:
                flash("फाइल का नाम सही नहीं है।", "error")
                return redirect(url_for("farmer_form"))

            name, extension = os.path.splitext(original_name)

            soil_report_name = original_name

            file_path = os.path.join(
                UPLOAD_FOLDER,
                soil_report_name
            )

            counter = 1

            while os.path.exists(file_path):

                soil_report_name = f"{name}_{counter}{extension}"

                file_path = os.path.join(
                    UPLOAD_FOLDER,
                    soil_report_name
                )

                counter += 1

            uploaded_file.save(file_path)

        connection = None
        farmer_id = None

        try:

            connection = get_database()

            cursor = connection.execute("""
                INSERT INTO farmer_data (
                    state,
                    district,
                    soil_type,
                    land_area,
                    water_availability,
                    season,
                    previous_crop,
                    has_soil_report,
                    soil_report
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                state,
                district,
                soil_type,
                land_area,
                water_availability,
                season,
                previous_crop,
                has_soil_report,
                soil_report_name
            ))

            farmer_id = cursor.lastrowid

            connection.commit()

        except sqlite3.Error as e:

            print("DATABASE ERROR:", e)

            if connection:
                connection.rollback()

            flash(
                "जानकारी सुरक्षित करने में समस्या आई। कृपया दोबारा कोशिश करें।",
                "error"
            )

            return redirect(url_for("farmer_form"))

        finally:

            if connection:
                connection.close()

        return redirect(url_for("result", farmer_id=farmer_id))

    return render_template("form.html")


# --------------------------------
# CROP SUGGESTION PAGE
# --------------------------------

@app.route("/result")
def result():

    farmer_id = request.args.get("farmer_id", type=int)

    if not farmer_id:
        return redirect(url_for("farmer_form"))

    connection = get_database()

    try:

        farmer = connection.execute(
            "SELECT * FROM farmer_data WHERE id = ?",
            (farmer_id,)
        ).fetchone()

    finally:

        connection.close()

    if farmer is None:

        flash("जानकारी नहीं मिली। कृपया फॉर्म दोबारा भरें।", "error")

        return redirect(url_for("farmer_form"))

    recommendations = get_crop_suggestions(farmer)

    return render_template(
        "result.html",
        farmer=farmer,
        recommendations=recommendations
    )


# --------------------------------
# FILE SIZE ERROR
# --------------------------------

@app.errorhandler(413)
def file_too_large(error):

    flash("फाइल का आकार 10 MB से कम रखें।", "error")

    return redirect(url_for("farmer_form"))


# --------------------------------
# START APPLICATION
# --------------------------------

if __name__ == "__main__":

    app.run(debug=False)
