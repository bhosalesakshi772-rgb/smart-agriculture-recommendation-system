from flask import Flask, render_template, request, redirect, session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import requests
import pickle
import numpy as np
from db import get_db_connection
import csv
from flask import Response


app = Flask(__name__,
    template_folder="../frontend/templates",
    static_folder="../frontend/static"
)

app.secret_key = "secret123"

# ---------------- DATABASE ----------------
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="smart_agri"
)
cursor = db.cursor()

# ---------------- ADMIN LOGIN DECORATOR ----------------
def admin_login_required(f):
    def wrap(*args, **kwargs):
        if 'admin_id' in session:
            return f(*args, **kwargs)
        else:
            return redirect('/admin/login')
    wrap.__name__ = f.__name__
    return wrap



# ---------------- LOAD ML MODEL ----------------
import sys

# BASE_PATH – app.py  directory
BASE_PATH = os.path.dirname(os.path.abspath(__file__))
print("BASE_PATH =", BASE_PATH)

def load_pickle(filename):
    path = os.path.join(BASE_PATH, filename)
    if not os.path.exists(path):
        print(f"[ERROR] {filename} not found in {BASE_PATH}")
        sys.exit(1)
    with open(path, "rb") as f:
        return pickle.load(f)

# ML models
# 🌾 Yield Model
yield_model = load_pickle("crop_model.pkl")
le_area = load_pickle("le_area.pkl")
le_item = load_pickle("le_item.pkl")
# 🌱 Crop Recommendation Model
crop_model = load_pickle("crop_model.pkl") 
fert_model, le_soil, le_crop, le_fert = pickle.load(open("fert_model.pkl", "rb"))

# 🌱 Load area & crop options
area_options = list(le_area.classes_)
crop_options = list(le_item.classes_)

@app.context_processor
def inject_options():
    return dict(area_options=area_options, crop_options=crop_options)

@app.context_processor
def inject_options():
    return dict(area_options=area_options, crop_options=crop_options)
# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("home.html")

# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "GET":
        return render_template("user/register.html")

    name = request.form["name"]
    email = request.form["email"]
    password = generate_password_hash(request.form["password"])

    photo = request.files["photo"]
    filename = secure_filename(photo.filename)

    profile_path = os.path.join(app.static_folder, "profiles")
    os.makedirs(profile_path, exist_ok=True)

    file_path = os.path.join(profile_path, filename)
    photo.save(file_path)

    cursor.execute(
        "INSERT INTO users (name,email,password,photo) VALUES (%s,%s,%s,%s)",
        (name, email, password, filename)
    )
    db.commit()

    return redirect("/login")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "GET":
        return render_template("user/login.html")

    email = request.form["email"]
    password = request.form["password"]

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if user:
        stored_password = user[3]

        if check_password_hash(stored_password, password):
            session["user"] = email
            session["user_id"]=user[0]
            session["photo"] = user[4]
            return redirect("/dashboard")

    return render_template("user/login.html", error="Invalid Email or Password")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/login")

    return render_template("user/dashboard.html")

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ---------------- ADMIN LOGIN ----------------
@app.route('/admin/login', methods=['GET','POST'])
def admin_login():
    if request.method == 'POST':
        # Debug: POST data print करा
        print(request.form)  

        username = request.form['username'].strip()
        password = request.form['password'].strip()

        cursor.execute("SELECT id, password FROM admins WHERE username=%s", (username,))
        admin = cursor.fetchone()

        if admin and password == admin[1]:  # production hashed password used
            session['admin_id'] = admin[0]
            session['role'] = 'admin'
            return redirect('/admin/dashboard')
        else:
            return "Invalid admin credentials"

    return render_template('admin/login.html')

# ---------------- ADMIN DASHBOARD ----------------

@app.route('/admin/dashboard')
@admin_login_required
def admin_dashboard():

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 👨‍🌾 Total Farmers
        cursor.execute("SELECT COUNT(*) FROM users")
        total_farmers = cursor.fetchone()[0]

        # 🌱 Crop Recommendations
        cursor.execute("SELECT COUNT(*) FROM crop_recommendation")
        total_recommendations = cursor.fetchone()[0]

        # 📈 Yield Predictions
        cursor.execute("SELECT COUNT(*) FROM yield_prediction")
        total_yield_predictions = cursor.fetchone()[0]

        # 💰 Market Checks (NEW)
        cursor.execute("SELECT COUNT(*) FROM market_checks")
        total_market = cursor.fetchone()[0]

        # ☁️ Weather Requests (NEW)
        cursor.execute("SELECT COUNT(*) FROM weather_logs")
        total_weather = cursor.fetchone()[0]

        # 🧪 Fertilizer Suggestions (NEW)
        cursor.execute("SELECT COUNT(*) FROM fertilizer_suggestions")
        total_fertilizer = cursor.fetchone()[0]

        # 📊 Popular Crops (Top 5)
        cursor.execute("""
            SELECT recommended_crop, COUNT(*) as count
            FROM crop_recommendation
            GROUP BY recommended_crop
            ORDER BY count DESC
            LIMIT 5
        """)
        popular_crops = cursor.fetchall()

        # 📊 Average Yield per Crop
        cursor.execute("""
            SELECT crop_name, AVG(predicted_yield)
            FROM yield_prediction
            GROUP BY crop_name
        """)
        yield_per_crop = cursor.fetchall()

    except Exception as e:
        print("Dashboard Error:", e)

        # fallback values
        total_farmers = 0
        total_recommendations = 0
        total_yield_predictions = 0
        total_market = 0
        total_weather = 0
        total_fertilizer = 0
        popular_crops = []
        yield_per_crop = []

    finally:
        cursor.close()
        conn.close()

    return render_template(
        'admin/admin_dashboard.html',
        total_farmers=total_farmers,
        total_recommendations=total_recommendations,
        total_yield_predictions=total_yield_predictions,
        total_market=total_market,
        total_weather=total_weather,
        total_fertilizer=total_fertilizer,
        popular_crops=popular_crops,
        yield_per_crop=yield_per_crop
    )


# ---------------- ADMIN LOGOUT ----------------
@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    return redirect('/admin/login')




   # ---------------- ADMIN FARMERS LIST ----------------
# ---------------- ADMIN FARMERS LIST ----------------
@app.route('/admin/farmers')
@admin_login_required
def admin_farmers():

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id, name, email, photo FROM users ORDER BY id DESC")
    farmers = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("admin/farmers.html", farmers=farmers)

# ---------------- VIEW FARMER ----------------
@app.route('/admin/farmer/<int:user_id>')
@admin_login_required
def view_farmer(user_id):

    conn = get_db_connection()
    cursor = conn.cursor()

    # Farmer details
    cursor.execute("SELECT id, name, email FROM users WHERE id=%s", (user_id,))
    farmer = cursor.fetchone()

    # Total recommendation
    cursor.execute("SELECT COUNT(*) FROM crop_recommendation WHERE user_id=%s", (user_id,))
    total_rec = cursor.fetchone()[0]

    # Total yield
    cursor.execute("SELECT COUNT(*) FROM yield_prediction WHERE user_id=%s", (user_id,))
    total_yield = cursor.fetchone()[0]

    # 🔥 FIXED ACTIVITY QUERY
     # ✅ ACTIVITY TIMELINE (INSIDE FUNCTION)
    cursor.execute("""
        SELECT 'Recommendation' AS type, recommended_crop AS crop, created_at
        FROM crop_recommendation 
        WHERE user_id = %s

        UNION ALL

        SELECT 'Yield' AS type, crop_name AS crop, created_at
        FROM yield_prediction 
        WHERE user_id = %s

        ORDER BY created_at DESC
        LIMIT 10
    """, (user_id, user_id))

    activities = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin/view_farmer.html",
        farmer=farmer,
        total_rec=total_rec,
        total_yield=total_yield,
        activities=activities
    )
 



# ---------------- EDIT FARMER ----------------
@app.route('/admin/edit_farmer/<int:id>', methods=["GET","POST"])
@admin_login_required
def edit_farmer(id):

    conn = get_db_connection()
    cursor = conn.cursor()

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]

        cursor.execute("UPDATE users SET name=%s, email=%s WHERE id=%s",
                       (name, email, id))
        conn.commit()

        return redirect("/admin/farmers")

    cursor.execute("SELECT id, name, email FROM users WHERE id=%s", (id,))
    farmer = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template("admin/edit_farmer.html", farmer=farmer)


# ---------------- EXPORT CSV ----------------

@app.route('/admin/export_farmers')
@admin_login_required
def export_farmers():

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id, name, email FROM users")
    data = cursor.fetchall()

    def generate():
        yield "ID,Name,Email\n"
        for row in data:
            yield f"{row[0]},{row[1]},{row[2]}\n"

    return Response(generate(), mimetype='text/csv',
                    headers={"Content-Disposition": "attachment;filename=farmers.csv"})


# ---------------- DELETE FARMER ----------------
@app.route('/admin/delete_farmer/<int:id>')
@admin_login_required
def delete_farmer(id):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM users WHERE id = %s", (id,))
    conn.commit()

    cursor.close()
    conn.close()

    return redirect('/admin/farmers')


# ---------------- CROP RECOMMENDATION DASHBOARD ----------------
# ---------------- CROP RECOMMENDATION DASHBOARD ----------------
@app.route('/admin/crop_dashboard')
@admin_login_required
def crop_dashboard():

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 1. Total Recommendations
        cursor.execute("SELECT COUNT(*) FROM crop_recommendation")
        total_recommendations = cursor.fetchone()[0]

        # 2. Popular Crops
        cursor.execute("""
            SELECT recommended_crop, COUNT(*) 
            FROM crop_recommendation
            GROUP BY recommended_crop
        """)
        popular_crops = cursor.fetchall()

        if not popular_crops:
            popular_crops = []

        # 3. Recent
        cursor.execute("""
            SELECT users.name, crop_recommendation.recommended_crop
            FROM crop_recommendation
            JOIN users ON users.id = crop_recommendation.user_id
            ORDER BY crop_recommendation.id DESC
            LIMIT 5
        """)
        recent = cursor.fetchall()

        # 4. Unique Crops
        cursor.execute("SELECT COUNT(DISTINCT recommended_crop) FROM crop_recommendation")
        unique_crops = cursor.fetchone()[0]

        # 5. Today
        cursor.execute("""
            SELECT COUNT(*) FROM crop_recommendation
        """)
        today_rec = cursor.fetchone()[0]

        # 6. Area wise
        cursor.execute("""
            SELECT users.email, crop_recommendation.recommended_crop
            FROM crop_recommendation
            JOIN users ON users.id = crop_recommendation.user_id
        """)
        area_data = cursor.fetchall()

        # ✅ FIXED LINE
        confidence = load_accuracy()

    except Exception as e:
        print("ERROR:", e)

        total_recommendations = 0
        popular_crops = []
        recent = []
        unique_crops = 0
        today_rec = 0
        area_data = []
        confidence = 0

    finally:
        cursor.close()
        conn.close()

    return render_template("admin/crop_dashboard.html",
                           total_recommendations=total_recommendations,
                           popular_crops=popular_crops,
                           recent=recent,
                           unique_crops=unique_crops,
                           today_rec=today_rec,
                           area_data=area_data,
                           confidence=confidence)



# ---------------- Yeild PREDICTION DASHBOARD ----------------
# ---------------- YIELD DASHBOARD ----------------
@app.route('/admin/yield_dashboard')
@admin_login_required
def yield_dashboard():

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 🔢 Total Predictions
        cursor.execute("SELECT COUNT(*) FROM yield_prediction")
        total_predictions = cursor.fetchone()[0]

        # 📅 Today Predictions
        cursor.execute("""
            SELECT COUNT(*) FROM yield_prediction 
            WHERE DATE(created_at) = CURDATE()
        """)
        today_predictions = cursor.fetchone()[0]

        # 📊 Average Yield
        cursor.execute("SELECT AVG(predicted_yield) FROM yield_prediction")
        avg_yield = cursor.fetchone()[0]
        avg_yield = round(avg_yield,2) if avg_yield else 0

        # 🌱 Crop-wise count (for chart)
        cursor.execute("""
            SELECT crop_name, COUNT(*) 
            FROM yield_prediction 
            GROUP BY crop_name 
            ORDER BY COUNT(*) DESC
        """)
        crop_data = cursor.fetchall()

        # 🧾 Recent Predictions (JOIN with users)
        cursor.execute("""
            SELECT users.name, yield_prediction.crop_name, yield_prediction.predicted_yield
            FROM yield_prediction
            JOIN users ON users.id = yield_prediction.user_id
            ORDER BY yield_prediction.id DESC
            LIMIT 10
        """)
        recent = cursor.fetchall()

    except Exception as e:
        print("ERROR:", e)

        total_predictions = 0
        today_predictions = 0
        avg_yield = 0
        crop_data = []
        recent = []

    finally:
        cursor.close()
        conn.close()

    return render_template(
        "admin/yield_dashboard.html",
        total_predictions=total_predictions,
        today_predictions=today_predictions,
        avg_yield=avg_yield,
        crop_data=crop_data,
        recent=recent
    )      


# ---------------- Market Price DASHBOARD ---

@app.route('/admin/market_dashboard')
@admin_login_required
def market_dashboard():

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Total
        cursor.execute("SELECT COUNT(*) FROM market_checks")
        total = cursor.fetchone()[0]

        # Today
        cursor.execute("""
            SELECT COUNT(*) FROM market_checks 
            WHERE DATE(created_at) = CURDATE()
        """)
        today = cursor.fetchone()[0]

        # Avg price
        cursor.execute("SELECT AVG(price) FROM market_checks")
        avg_price = cursor.fetchone()[0]
        avg_price = int(avg_price) if avg_price else 0

        # Crop wise
        cursor.execute("""
            SELECT crop_name, COUNT(*) 
            FROM market_checks 
            GROUP BY crop_name
        """)
        crop_data = cursor.fetchall()

        # Recent
        cursor.execute("""
            SELECT users.name, market_checks.crop_name, market_checks.price, market_checks.city
            FROM market_checks
            JOIN users ON users.id = market_checks.user_id
            ORDER BY market_checks.id DESC
            LIMIT 10
        """)
        recent = cursor.fetchall()

    except Exception as e:
        print(e)
        total = today = avg_price = 0
        crop_data = []
        recent = []

    finally:
        cursor.close()
        conn.close()

    return render_template(
        "admin/market_dashboard.html",
        total=total,
        today=today,
        avg_price=avg_price,
        crop_data=crop_data,
        recent=recent
    )

@app.route('/admin/weather')
@admin_login_required
def weather_analytics():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # 🔢 Total checks
        cursor.execute("SELECT COUNT(*) as total FROM weather_logs")
        total = cursor.fetchone()["total"]

        # 📅 Today checks
        cursor.execute("""
            SELECT COUNT(*) as today 
            FROM weather_logs 
            WHERE DATE(created_at) = CURDATE()
        """)
        today = cursor.fetchone()["today"]

        # 🌆 Top city
        cursor.execute("""
            SELECT city, COUNT(*) as count 
            FROM weather_logs 
            GROUP BY city 
            ORDER BY count DESC 
            LIMIT 1
        """)
        top_city = cursor.fetchone()

        # 🌡 Avg Temp
        cursor.execute("SELECT AVG(temperature) as avg_temp FROM weather_logs")
        avg_temp = cursor.fetchone()["avg_temp"] or 0
        avg_temp = round(avg_temp, 2)

        # 💧 Avg Humidity
        cursor.execute("SELECT AVG(humidity) as avg_humidity FROM weather_logs")
        avg_humidity = cursor.fetchone()["avg_humidity"] or 0
        avg_humidity = round(avg_humidity, 2)

        # 🌧 Avg Rain
        cursor.execute("SELECT AVG(precipitation) as avg_rain FROM weather_logs")
        avg_rain = cursor.fetchone()["avg_rain"] or 0
        avg_rain = round(avg_rain, 2)

        # 📊 Graph
        cursor.execute("""
            SELECT city, COUNT(*) as count 
            FROM weather_logs 
            GROUP BY city
        """)
        city_data = cursor.fetchall()

        # 🧾 Recent
        cursor.execute("""
            SELECT users.name, weather_logs.city, weather_logs.temperature, weather_logs.created_at
            FROM weather_logs
            JOIN users ON users.id = weather_logs.user_id
            ORDER BY weather_logs.id DESC
            LIMIT 10
        """)
        recent = cursor.fetchall()

        # 🔥 SMART ANALYSIS
        heat_status = "🔥 High" if avg_temp > 35 else "🌤 Moderate" if avg_temp > 25 else "❄ Low"
        irrigation = "💧 Needed" if avg_rain < 3 else "🌧 Not Needed"
        disease = "⚠️ High" if avg_humidity > 80 else "Medium" if avg_humidity > 60 else "Low"
        status = "⚠️ Alert" if avg_temp > 35 or avg_humidity > 80 else "✅ Good"

    except Exception as e:
        print(e)

        total = today = avg_temp = avg_humidity = avg_rain = 0
        top_city = None
        city_data = []
        recent = []
        heat_status = irrigation = disease = status = "-"

    finally:
        cursor.close()
        conn.close()

    # ✅ IMPORTANT CHANGE (🔥)
    return render_template(
        "admin/admin_weather.html",   # 👉 OLD FILE use
        total=total,
        today=today,
        top_city=top_city,
        avg_temp=avg_temp,
        avg_humidity=avg_humidity,
        avg_rain=avg_rain,
        city_data=city_data,
        recent=recent,
        heat_status=heat_status,
        irrigation=irrigation,
        disease=disease,
        status=status
    )

@app.route("/admin/fertilizer_dashboard")
@admin_login_required
def fertilizer_dashboard():

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # TOTAL
        cursor.execute("SELECT COUNT(*) FROM fertilizer_suggestions")
        total = cursor.fetchone()[0]

        # UNIQUE CROPS
        cursor.execute("SELECT COUNT(DISTINCT crop) FROM fertilizer_suggestions")
        unique_crops = cursor.fetchone()[0]

        # TODAY
        cursor.execute("""
            SELECT COUNT(*) FROM fertilizer_suggestions
            WHERE DATE(created_at)=CURDATE()
        """)
        today = cursor.fetchone()[0]

        # TOP FERTILIZER
        cursor.execute("""
            SELECT fertilizer, COUNT(*) 
            FROM fertilizer_suggestions
            GROUP BY fertilizer
            ORDER BY COUNT(*) DESC
        """)
        top_fertilizer = cursor.fetchall()

        # USERS
        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM fertilizer_suggestions")
        users = cursor.fetchone()[0]

        # RECENT
        cursor.execute("""
            SELECT user_id, crop, soil, fertilizer, created_at
            FROM fertilizer_suggestions
            ORDER BY id DESC
            LIMIT 10
        """)
        recent = cursor.fetchall()

        # CHART
        cursor.execute("""
            SELECT fertilizer, COUNT(*)
            FROM fertilizer_suggestions
            GROUP BY fertilizer
        """)
        chart_data = cursor.fetchall()

        fertilizer_names = [i[0] for i in chart_data]
        fertilizer_counts = [i[1] for i in chart_data]

    except Exception as e:
        print("ERROR:", e)
        total = unique_crops = today = users = 0
        top_fertilizer = []
        recent = []
        fertilizer_names = []
        fertilizer_counts = []

    finally:
        cursor.close()
        conn.close()

    return render_template(
        "admin/fertilizer_dashboard.html",
        total=total,
        unique_crops=unique_crops,
        today=today,
        top_fertilizer=top_fertilizer,
        users=users,
        recent=recent,
        fertilizer_names=fertilizer_names,
        fertilizer_counts=fertilizer_counts
    )



# ======================================================
# 🚀 NEW FEATURES START HERE
# ======================================================

# ---------------- YIELD PREDICTION ----------------
@app.route("/predict", methods=["GET","POST"])
def predict():

    if "user" not in session:
        return redirect("/login")

    if request.method == "GET":
        return render_template(
            "index.html",
            prediction=None,
            profit=None,
            weather_msg=None,
            suggestion=None,
            confidence=None,
            last_year_yield=None
        )

    try:
        # DEBUG (optional)
        print("FORM DATA:", request.form)

        # INPUT
        year = float(request.form["Year"])
        rainfall = float(request.form["average_rain_fall_mm_per_year"])
        pesticides = float(request.form["pesticides_tonnes"])
        temp = float(request.form["avg_temp"])

        area = request.form["Area"]
        crop = request.form["Item"]

        # ENCODING
        area_encoded = le_area.transform([area])[0]
        crop_encoded = le_item.transform([crop])[0]

        input_data = np.array([[
            area_encoded,
            crop_encoded,
            year,
            rainfall,
            pesticides,
            temp
        ]])

        # Prediction
        prediction = round(yield_model.predict(input_data)[0], 2)

        # ---------------- SAVE DATA (🔥 FIX) ----------------
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO yield_prediction 
            (user_id, area, crop_name, year, predicted_yield, avg_rainfall, pesticides_used, avg_temp)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            session["user_id"],
            area,
            crop,
            year,
            prediction,
            rainfall,
            pesticides,
            temp
        ))

        conn.commit()
        cursor.close()
        conn.close()
        # ---------------------------------------------------

        # Profit
        price_per_unit = 20
        profit = prediction * price_per_unit

        # Weather
        if rainfall < 500:
            weather_msg = "Low Rainfall ⚠️"
        elif rainfall > 1500:
            weather_msg = "Heavy Rain 🌧️"
        else:
            weather_msg = "Good Weather 🌤️"

        # Suggestion
        if prediction < 2000:
            suggestion = "Improve irrigation 💧"
        elif prediction < 4000:
            suggestion = "Maintain current farming 👍"
        else:
            suggestion = "Excellent production 🚜"

        confidence = 85

        return render_template(
            "index.html",
            prediction=prediction,
            profit=profit,
            weather_msg=weather_msg,
            suggestion=suggestion,
            confidence=confidence,
            last_year_yield=None
        )

    except Exception as e:
        print("ERROR:", e)
        return render_template(
            "index.html",
            prediction=None,
            profit=None,
            weather_msg=None,
            suggestion=None,
            confidence=None,
            last_year_yield=None
        )
# ---------------- CROP RECOMMENDATION ----------------
@app.route("/crop-recommend", methods=["GET", "POST"])
def crop_recommend():

    if request.method == "POST":
        try:
            # 🔥 Form inputs
            N = float(request.form["N"])
            P = float(request.form["P"])
            K = float(request.form["K"])
            temperature = float(request.form["temperature"])
            humidity = float(request.form["humidity"])
            ph = float(request.form["ph"])
            rainfall = float(request.form["rainfall"])

            # 🎯 Input array
            input_data = [[N, P, K, temperature, humidity, ph, rainfall]]

            # 🌱 Prediction
            result = crop_model.predict(input_data)[0]

            # ---------------- SAVE DATA (🔥 FIX) ----------------
            if "user_id" in session:
                conn = get_db_connection()
                cursor = conn.cursor()

                cursor.execute("""
                    INSERT INTO crop_recommendation 
                    (user_id, nitrogen, phosphorus, potassium, temperature, humidity, ph, rainfall, recommended_crop)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, (
                    session["user_id"],
                    N,
                    P,
                    K,
                    temperature,
                    humidity,
                    ph,
                    rainfall,
                    result
                ))

                conn.commit()
                cursor.close()
                conn.close()
            # ---------------------------------------------------

            return render_template("crop.html", result=result)

        except Exception as e:
            print(e)
            return render_template("crop.html", result="Error")

    return render_template("crop.html")




import json

def load_accuracy():
    try:
        with open(os.path.join(BASE_PATH, "accuracy.json"), "r") as f:
            data = json.load(f)
            return data.get("accuracy", 0)
    except:
        return 0    
    
# ---------------- WEATHER API ----------------
@app.route("/weather", methods=["GET", "POST"])
def weather():

    weather_data = None
    error = None
    city = None

    if request.method == "POST":
        city = request.form.get("city")

        try:
            API_KEY = "a784ac50e3e74dd48df75856261704"

            # ✅ FIX 1: HTTPS use kar
            url = "https://api.weatherapi.com/v1/current.json"

            params = {
                "key": API_KEY.strip(),
                "q": city.strip()
            }

            response = requests.get(url, params=params)

            print("STATUS:", response.status_code)   # DEBUG
            print("RESPONSE:", response.text)        # DEBUG

            data = response.json()

            # ✅ FIX 2: safe check
            if "current" in data and data["current"]:

                weather_data = {
                    "temperature": data["current"].get("temp_c", 0),
                    "humidity": data["current"].get("humidity", 0),
                    "windspeed": data["current"].get("wind_kph", 0),
                    "pressure": data["current"].get("pressure_mb", 0),
                    "precipitation": data["current"].get("precip_mm", 0),
                    "condition": data["current"]["condition"]["text"]
                }

                print("✅ WEATHER:", weather_data)

                # 🔥 SAVE DATA
                if "user_id" in session:
                    conn = get_db_connection()
                    cursor = conn.cursor()

                    cursor.execute("""
                        INSERT INTO weather_logs 
                        (user_id, city, temperature, humidity, precipitation)
                        VALUES (%s,%s,%s,%s,%s)
                    """, (
                        session["user_id"],
                        city,
                        weather_data["temperature"],
                        weather_data["humidity"],
                        weather_data["precipitation"]
                    ))

                    conn.commit()
                    cursor.close()
                    conn.close()

            else:
                print("❌ API ERROR:", data)
                error = data.get("error", {}).get("message", "City not found ❌")

        except Exception as e:
            print("❌ ERROR:", e)
            error = "Server Error ❌"

    return render_template("weather.html",
                           weather=weather_data,
                           city=city,
                           error=error)

# ---------------- MARKET PRICE ----------------
# 🌾 Crop Data (fallback)
market_data = {
    "Rice": [2000, 2100, 2300, 2500],
    "Wheat": [1800, 1700, 1900, 2100],
    "Maize": [1500, 1600, 1700, 1800],
    "Sugarcane": [3000, 3200, 3400, 3600],
    "Cotton": [5000, 5200, 5100, 5400]
}

# 🔁 City → State mapping
state_map = {
    "Pune": "Maharashtra",
    "Mumbai": "Maharashtra",
    "Nagpur": "Maharashtra",
    "Delhi": "Delhi",
    "Bangalore": "Karnataka"
}

# 🔁 Crop mapping (API names)
crop_map = {
    "Rice": "Paddy",
    "Wheat": "Wheat",
    "Cotton": "Cotton",
    "Maize": "Maize"
}


@app.route("/market", methods=["GET", "POST"])
def market():

    if request.method == "POST":
        crop = request.form["crop"]
        city = request.form["city"].title()

        # Convert city → state
        state = state_map.get(city, city)

        # Convert crop → API format
        api_crop = crop_map.get(crop, crop)

        # 🔥 API CALL
        url = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

        params = {
            "api-key": "579b464db66ec23bdd00000154bbdfedba5e45066fda994ad702b3fe",
            "format": "json",
            "filters[commodity]": api_crop,
            "filters[state]": state,
            "limit": 10
        }

        response = requests.get(url, params=params)

        prices = []

        try:
            if response.status_code == 200:
                data = response.json()

                if "records" in data:
                    for item in data["records"]:
                        if item.get("modal_price"):
                            price = int(item["modal_price"])
                            prices.append(price)

            if not prices:
                prices = market_data[crop]

        except Exception as e:
            print("API Error:", e)
            prices = market_data[crop]

        if len(prices) == 0:
            prices = market_data[crop]

        current = prices[-1]
        min_p = min(prices)
        max_p = max(prices)

        # 🤖 AI Logic
        if current >= max_p:
            suggestion = "Sell Now 💰"
            demand = "High Demand 🔥"
        elif current > (min_p + max_p)/2:
            suggestion = "Good Time 👍"
            demand = "Medium Demand ⚡"
        else:
            suggestion = "Wait ⏳"
            demand = "Low Demand ⚠️"

        # 💰 Profit
        profit = current * 10

        # 🔮 Future prediction
        future_price = int(current * 1.1)

        # 🚨 Alert
        if current > (min_p + max_p)/2:
            alert = "Price Rising 📈"
        else:
            alert = "Price Stable ⚖️"

        # ✅ ✅ FIX: SAVE DATA (INSIDE ROUTE)
        if "user_id" in session:
            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO market_checks 
                (user_id, crop_name, city, price, demand, suggestion)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (
                session["user_id"],
                crop,
                city,
                current,
                demand,
                suggestion
            ))

            conn.commit()
            cursor.close()
            conn.close()

        return render_template(
            "market.html",
            crops=market_data.keys(),
            crop=crop,
            location=city,
            prices=prices,
            current=current,
            min_p=min_p,
            max_p=max_p,
            suggestion=suggestion,
            demand=demand,
            profit=profit,
            future_price=future_price,
            alert=alert
        )

    return render_template("market.html", crops=market_data.keys())

# ---------------- FERTILIZER ----------------
# ---------------- FERTILIZER ----------------

def convert_level(value):
    mapping = {
        "low": 10,
        "medium": 50,
        "high": 90
    }
    return mapping.get(value, 0)

@app.route("/fertilizer", methods=["GET", "POST"])
def fertilizer():

    result = None
    error = None
    advice = None
    n = p = k = 0

    if request.method == "POST":
        try:
            temp = float(request.form.get("temp", 0))
            moisture = float(request.form.get("moisture", 0))

            soil_input = request.form.get("soil")
            crop_input = request.form.get("crop")

            n = convert_level(request.form.get("nitrogen"))
            p = convert_level(request.form.get("phosphorous"))
            k = convert_level(request.form.get("potassium"))

            if temp == 0 or moisture == 0:
                return render_template("fertilizer.html", error="⚠️ Fill all fields")

            # encoding
            soil = le_soil.transform([soil_input])[0]
            crop = le_crop.transform([crop_input])[0]

            # prediction
            pred = fert_model.predict([[temp, 50, moisture, soil, crop, n, k, p]])
            result = le_fert.inverse_transform(pred)[0]

            # ---------------- SAVE TO DB ----------------
            user_id = session.get("user_id")

            if user_id:
                conn = get_db_connection()
                cursor = conn.cursor()

                cursor.execute("""
                    INSERT INTO fertilizer_suggestions
                    (user_id, crop, soil, temperature, moisture, nitrogen, phosphorous, potassium, fertilizer)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, (
                    user_id,
                    crop_input,
                    soil_input,
                    temp,
                    moisture,
                    n,
                    p,
                    k,
                    result
                ))

                conn.commit()
                cursor.close()
                conn.close()

            # advice
            if n < 20:
                advice = "Low Nitrogen → Use Urea"
            elif p < 20:
                advice = "Low Phosphorous → Use DAP"
            elif k < 20:
                advice = "Low Potassium → Use Potash"
            else:
                advice = "Soil is balanced 👍"

        except Exception as e:
            print("ERROR:", e)
            error = "❌ Error occurred"

    return render_template(
        "fertilizer.html",
        result=result,
        error=error,
        advice=advice,
        n=n, p=p, k=k
    )

# ---------------- FARMING TIPS ----------------
# ---------------- WEATHER ----------------
def get_weather(city="Pune"):
    try:
        api_key = "YOUR_API_KEY"   # 
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
        res = requests.get(url).json()

        weather = {
            "temperature": res["main"]["temp"],
            "humidity": res["main"]["humidity"],
            "condition": res["weather"][0]["main"]
        }
        return weather
    except:
        return None


# ---------------- FARMING TIPS PAGE ----------------
@app.route("/tips")
def tips():
    weather = get_weather()

    tips = [
        "🌅 Water crops early morning",
        "🌱 Use organic fertilizers",
        "🌦 Check weather before sowing",
        "🚜 Maintain soil health regularly"
    ]

    return render_template("tips.html", weather=weather, tips=tips)


# ---------------- SIMPLE CHATBOT ----------------
@app.route("/ask_ai", methods=["POST"])
def ask_ai():
    data = request.get_json()
    q = data.get("question", "").lower()

    # 👉 simple farmer-friendly answers
    if "fertilizer" in q:
        ans = "👉 Use balanced fertilizer like NPK (17-17-17)"
    elif "water" in q or "irrigation" in q:
        ans = "👉 Water crops early morning or evening"
    elif "crop" in q:
        ans = "👉 Choose crop based on soil and season"
    elif "soil" in q:
        ans = "👉 Keep soil healthy by adding compost"
    elif "rain" in q:
        ans = "👉 Do not apply fertilizer before rain"
    elif "pest" in q:
        ans = "👉 Use organic pesticide like neem spray"
    else:
        ans = "👉 Please ask simple farming question (water, fertilizer, crop)"

    return jsonify({"answer": ans})


# ---------------- LOCATION ----------------
@app.route("/location", methods=["POST"])
def location():
    lat = request.form.get("lat")
    lon = request.form.get("lon")

    print("User Location:", lat, lon)

    return "Location Received"

# ======================================================

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=True, use_reloader=False)