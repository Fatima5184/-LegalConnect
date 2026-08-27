import os
import re
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = "legalconnect_secret_key_super_secure"

# UPLOAD CONFIGURATION
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# INITIALIZE DATABASE & SEED DATA
init_db()

def create_admin():
    connection = get_db_connection()
    admin = connection.execute("SELECT * FROM users WHERE email = ?", ("admin@legalconnect.com",)).fetchone()
    if admin is None:
        password = generate_password_hash("admin123")
        connection.execute(
            "INSERT INTO users (name, email, password, phone, role) VALUES (?, ?, ?, ?, ?)",
            ("System Administrator", "admin@legalconnect.com", password, "9999999999", "admin")
        )
        connection.commit()
    connection.close()

def seed_sample_lawyers():
    connection = get_db_connection()
    count = connection.execute("SELECT COUNT(*) FROM lawyers").fetchone()[0]
    
    sample_lawyers = [
        # CIVIL LAW
        ("Adv. Rajesh Kumar", "rajesh.civil@legalconnect.com", "9876543210", generate_password_hash("lawyer123"), "Civil Law", 12, "Chennai", "TN/1482/2012", 1200, "B.A. LL.B (Hons), LL.M", "Senior Advocate with 12+ years experience in civil suits, land deed disputes, property recovery, and contractual matters.", 4.8),
        ("Adv. Arvind Swamy", "arvind.civil@legalconnect.com", "9876543211", generate_password_hash("lawyer123"), "Civil Law", 8, "Bangalore", "KAR/2819/2016", 1500, "LL.B", "Civil litigation expert specializing in debt recovery, injunctions, and breach of contract disputes.", 4.7),
        ("Adv. Sunita Rao", "sunita.civil@legalconnect.com", "9876543212", generate_password_hash("lawyer123"), "Civil Law", 15, "Mumbai", "MAH/9182/2009", 1800, "LL.M (Civil Law)", "High Court advocate dealing with complex civil claims, property settlements, and arbitration.", 4.9),

        # CRIMINAL LAW
        ("Adv. Ananya Roy", "ananya.crim@legalconnect.com", "9876543213", generate_password_hash("lawyer123"), "Criminal Law", 8, "Kolkata", "WB/9182/2016", 1000, "LL.B", "Aggressive criminal defense attorney specializing in bail applications, police FIR challenges, and white-collar defense.", 4.7),
        ("Adv. Sameer Khan", "sameer.crim@legalconnect.com", "9876543214", generate_password_hash("lawyer123"), "Criminal Law", 14, "Delhi", "D/4019/2010", 2000, "LL.B, LL.M", "Criminal trial lawyer with experience in criminal appeals, anticipatory bail, and financial fraud defense.", 4.9),
        ("Adv. Mahesh Joshi", "mahesh.crim@legalconnect.com", "9876543215", generate_password_hash("lawyer123"), "Criminal Law", 6, "Bangalore", "KAR/7182/2018", 1200, "B.A. LL.B", "Specializes in criminal defense, cybercrime FIRs, and magistrate court hearings.", 4.6),

        # FAMILY LAW
        ("Adv. Priya Sharma", "priya.fam@legalconnect.com", "9876543216", generate_password_hash("lawyer123"), "Family Law", 9, "Mumbai", "MAH/3821/2015", 1500, "LL.B, LL.M (Family Jurisprudence)", "Dedicated Family Law specialist resolving mutual divorce settlements, child custody, alimony, and domestic relations.", 4.9),
        ("Adv. Ritu Kapoor", "ritu.fam@legalconnect.com", "9876543217", generate_password_hash("lawyer123"), "Family Law", 11, "Delhi", "D/1092/2013", 1400, "B.A. LL.B", "Experienced family mediator and litigator handling divorce, adoption, wills, and estate division.", 4.8),
        ("Adv. Kavitha Nair", "kavitha.fam@legalconnect.com", "9876543218", generate_password_hash("lawyer123"), "Family Law", 7, "Bangalore", "KAR/3319/2017", 1100, "LL.B", "Family court advocate focusing on child custody, maintenance petitions, and pre-marital counselling.", 4.7),

        # CORPORATE LAW
        ("Adv. Vikram Seth", "vikram.corp@legalconnect.com", "9876543219", generate_password_hash("lawyer123"), "Corporate Law", 15, "Delhi", "D/2918/2009", 2500, "B.B.A. LL.B, CS", "Corporate counsel specializing in startup incorporation, cross-border mergers, commercial contracts, and compliance.", 5.0),
        ("Adv. Neha Agarwal", "neha.corp@legalconnect.com", "9876543220", generate_password_hash("lawyer123"), "Corporate Law", 10, "Bangalore", "KAR/8291/2014", 2000, "LL.M (Corporate Law)", "Advises tech startups and enterprises on legal compliance, vendor contracts, funding deals, and board governance.", 4.9),
        ("Adv. Rohan Mehta", "rohan.corp@legalconnect.com", "9876543221", generate_password_hash("lawyer123"), "Corporate Law", 7, "Mumbai", "MAH/4491/2017", 1600, "LL.B", "Corporate attorney handling M&A due diligence, shareholder agreements, and commercial disputes.", 4.8),

        # PROPERTY LAW
        ("Adv. Suresh Menon", "suresh.prop@legalconnect.com", "9876543222", generate_password_hash("lawyer123"), "Property Law", 10, "Bangalore", "KAR/4019/2014", 1800, "LL.B, Diploma in Land Laws", "Property advocate expert in title verification, builder-buyer disputes, partition deeds, and commercial real estate leasing.", 4.9),
        ("Adv. Deepak Verma", "deepak.prop@legalconnect.com", "9876543223", generate_password_hash("lawyer123"), "Property Law", 13, "Hyderabad", "TS/9102/2011", 1600, "B.A. LL.B", "Specializes in land title verification, RERA buyer protection cases, sale deeds, and tenancy litigation.", 4.8),
        ("Adv. Shalini Deshmukh", "shalini.prop@legalconnect.com", "9876543224", generate_password_hash("lawyer123"), "Property Law", 9, "Pune", "MAH/6619/2015", 1400, "LL.B", "Expert in agricultural land purchases, flat registration, housing society disputes, and boundary claims.", 4.7),

        # INTELLECTUAL PROPERTY LAW (IP LAW)
        ("Adv. Karthik Iyer", "karthik.ip@legalconnect.com", "9876543225", generate_password_hash("lawyer123"), "Intellectual Property Law", 11, "Bangalore", "KAR/1092/2013", 1800, "LL.M (IPR), Patent Agent", "Intellectual Property specialist handling trademark registration, patent prosecution, copyright protection, and brand infringement lawsuits.", 4.9),
        ("Adv. Meera Sen", "meera.ip@legalconnect.com", "9876543226", generate_password_hash("lawyer123"), "Intellectual Property Law", 8, "Mumbai", "MAH/7721/2016", 1600, "B.Tech, LL.B", "IP attorney focusing on software patents, trademark oppositions, brand licensing, and trade secret protection.", 4.8),
        ("Adv. Alok Gupta", "alok.ip@legalconnect.com", "9876543227", generate_password_hash("lawyer123"), "Intellectual Property Law", 14, "Delhi", "D/5521/2010", 2200, "LL.M", "Senior IP counsel representing brand owners in trademark infringement injunctions and patent disputes.", 5.0),

        # LABOR & EMPLOYMENT LAW
        ("Adv. Sanjay Hegde", "sanjay.labor@legalconnect.com", "9876543228", generate_password_hash("lawyer123"), "Labor & Employment Law", 12, "Bangalore", "KAR/5192/2012", 1500, "LL.B, PGDHRM", "Specialist in workplace employment contracts, wrongful termination claims, POSH compliance, and labor tribunal representation.", 4.8),
        ("Adv. Divya Nair", "divya.labor@legalconnect.com", "9876543229", generate_password_hash("lawyer123"), "Labor & Employment Law", 7, "Chennai", "TN/6612/2017", 1200, "B.A. LL.B", "Advises employees and HR departments on severance packages, non-compete clauses, and workplace harassment disputes.", 4.7),
        ("Adv. Amit Shah", "amit.labor@legalconnect.com", "9876543230", generate_password_hash("lawyer123"), "Labor & Employment Law", 10, "Mumbai", "MAH/8812/2014", 1700, "LL.M", "Employment advocate representing employees in illegal termination cases, ESOP disputes, and wage claims.", 4.9),

        # TAX LAW
        ("Adv. CA Harish Bajaj", "harish.tax@legalconnect.com", "9876543231", generate_password_hash("lawyer123"), "Tax Law", 16, "Bangalore", "KAR/9912/2008", 2000, "FCA, LL.B", "Tax advocate & CA specializing in Income Tax litigation, GST audit notices, tax tribunal appeals, and corporate tax structuring.", 5.0),
        ("Adv. Pooja Singhania", "pooja.tax@legalconnect.com", "9876543232", generate_password_hash("lawyer123"), "Tax Law", 9, "Delhi", "D/3382/2015", 1800, "LL.M (Taxation)", "Expert in direct and indirect tax disputes, GST raid defense, and tax assessment notice representation.", 4.8),
        ("Adv. Venkatesh Rao", "venkatesh.tax@legalconnect.com", "9876543233", generate_password_hash("lawyer123"), "Tax Law", 13, "Chennai", "TN/4412/2011", 1700, "B.Com, LL.B", "Represents individuals and businesses in high-value tax assessment appeals and penalty waiver petitions.", 4.9)
    ]

    for name, email, phone, password, spec, exp, loc, bar, fee, qual, bio, rating in sample_lawyers:
        existing = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not existing:
            cursor = connection.execute(
                "INSERT INTO users (name, email, phone, password, role) VALUES (?, ?, ?, ?, 'lawyer')",
                (name, email, phone, password)
            )
            user_id = cursor.lastrowid
            connection.execute(
                """
                INSERT INTO lawyers 
                (user_id, specialization, experience, location, bar_registration_no, consultation_fee, qualification, bio, verification_status, rating)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?)
                """,
                (user_id, spec, exp, loc, bar, fee, qual, bio, rating)
            )
    connection.commit()
    connection.close()

def seed_sample_reviews():
    connection = get_db_connection()
    rev_count = connection.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    if rev_count == 0:
        clients = [
            ("Rahul Verma", "rahul.client@legalconnect.com", "9123456780", generate_password_hash("user123")),
            ("Ananya Deshmukh", "ananya.client@legalconnect.com", "9123456781", generate_password_hash("user123")),
            ("Vikramaditya Rao", "vikram.client@legalconnect.com", "9123456782", generate_password_hash("user123"))
        ]
        client_ids = []
        for name, email, phone, pwd in clients:
            existing = connection.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if not existing:
                cursor = connection.execute("INSERT INTO users (name, email, phone, password, role) VALUES (?, ?, ?, ?, 'user')", (name, email, phone, pwd))
                client_ids.append(cursor.lastrowid)
            else:
                client_ids.append(existing['id'])

        lawyers = connection.execute("SELECT lawyers.id, lawyers.specialization, users.name FROM users JOIN lawyers ON users.id = lawyers.user_id").fetchall()
        
        sample_comments = {
            "Civil Law": ["Extremely knowledgeable advocate. Helped me resolve a complex property inheritance suit seamlessly.", "Prompt legal guidance and very clear explanation of civil court procedures."],
            "Criminal Law": ["Top tier legal representation! Handled our bail petition with utmost professionalism and speed.", "Very reassuring and sharp legal mind. Highly recommended."],
            "Family Law": ["Handled our family settlement with immense empathy and patience. Truly thankful.", "Excellent legal advice regarding custody and mutual agreement terms."],
            "Corporate Law": ["Helped our startup draft water-tight commercial contracts and funding terms.", "Brilliant corporate counsel. Very thorough with legal compliance."],
            "Property Law": ["Extremely detailed land title verification report. Saved us from a risky property deal!", "Very knowledgeable regarding builder-buyer disputes and sale deeds."],
            "Intellectual Property Law": ["Brilliant IP advocate! Handled our trademark registration and patent clearance smoothly.", "Extremely helpful guidance regarding software copyright and brand protection."],
            "Labor & Employment Law": ["Great advice on employment contracts and wrongful termination severance.", "Very articulate and well-versed in labor tribunal procedures."],
            "Tax Law": ["Saved our company from a huge GST penalty notice! Exceptional understanding of tax litigation.", "Highly recommended CA & Advocate for direct tax tribunal appeals and notices."]
        }

        for l in lawyers:
            lawyer_id = l['id']
            spec = l['specialization']
            comments = sample_comments.get(spec, ["Excellent legal consultation experience!", "Very professional and helpful legal counsel."])
            
            connection.execute(
                "INSERT INTO reviews (user_id, lawyer_id, rating, review) VALUES (?, ?, 5, ?)",
                (client_ids[0], lawyer_id, comments[0])
            )
            connection.execute(
                "INSERT INTO reviews (user_id, lawyer_id, rating, review) VALUES (?, ?, 5, ?)",
                (client_ids[1], lawyer_id, comments[1])
            )
            
        connection.commit()
    connection.close()

create_admin()
seed_sample_lawyers()
seed_sample_reviews()


# =========================================================
# AI RECOMMENDATION ENGINE (KEYWORD & FACTOR SCORING)
# =========================================================

DOMAIN_KEYWORDS = {
    "Civil Law": ["contract", "property", "dispute", "defamation", "compensation", "sue", "civil", "debt", "agreement", "breach", "damage", "landlord", "tenant", "rent"],
    "Criminal Law": ["police", "arrest", "bail", "theft", "assault", "murder", "crime", "criminal", "fraud", "cheat", "weapon", "fir", "police station", "threat"],
    "Family Law": ["divorce", "custody", "marriage", "alimony", "child", "spouse", "family", "adoption", "will", "inherit", "partition", "domestic", "maintenance"],
    "Corporate Law": ["business", "company", "startup", "merger", "trademark", "patent", "contract", "agreement", "tax", "corporate", "shares", "partner", "director"],
    "Property Law": ["land", "flat", "house", "property", "rent", "lease", "deed", "registration", "builder", "mortgage", "boundary", "estate", "possession"],
    "Labor & Employment Law": ["job", "employment", "termination", "salary", "employer", "employee", "workplace", "labor", "union", "severance"],
    "Intellectual Property Law": ["trademark", "patent", "copyright", "brand", "design", "piracy", "infringement", "ip", "intellectual"],
    "Tax Law": ["tax", "gst", "income tax", "audit", "notice", "penalty", "revenue", "ca", "assessment"]
}

def analyze_and_recommend(problem_text, max_fee=None, user_location=None):
    problem_text_lower = problem_text.lower()
    scores = {domain: 0 for domain in DOMAIN_KEYWORDS}
    
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for kw in keywords:
            if kw in problem_text_lower:
                scores[domain] += 1

    # Find highest matching domain
    detected_domain = max(scores, key=scores.get)
    if scores[detected_domain] == 0:
        detected_domain = "Civil Law"  # fallback

    connection = get_db_connection()
    query = """
        SELECT users.name, users.email, users.phone, lawyers.* 
        FROM users 
        JOIN lawyers ON users.id = lawyers.user_id 
        WHERE 1=1
    """
    params = []

    if detected_domain:
        query += " AND lawyers.specialization = ?"
        params.append(detected_domain)

    if max_fee:
        query += " AND lawyers.consultation_fee <= ?"
        params.append(max_fee)

    lawyers = connection.execute(query, params).fetchall()
    
    # Fallback if strict max_fee returned 0 lawyers
    if not lawyers:
        query_fallback = """
            SELECT users.name, users.email, users.phone, lawyers.* 
            FROM users JOIN lawyers ON users.id = lawyers.user_id 
            WHERE lawyers.specialization = ?
        """
        lawyers = connection.execute(query_fallback, (detected_domain,)).fetchall()

    connection.close()

    # Sort lawyers by rating and experience
    lawyers_list = [dict(l) for l in lawyers]
    lawyers_list.sort(key=lambda x: (x.get('rating', 5.0) or 5.0, x.get('experience', 0)), reverse=True)
    
    return detected_domain, lawyers_list


# =========================================================
# HOME & PUBLIC ROUTES
# =========================================================

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/lawyers", methods=["GET"])
def lawyers_directory():
    specialization = request.args.get("specialization", "").strip()
    location = request.args.get("location", "").strip()
    experience = request.args.get("experience", "").strip()
    max_fee = request.args.get("max_fee", "").strip()
    problem = request.args.get("problem", "").strip()

    is_ai_recommendation = False
    detected_domain = None
    fallback_applied = False

    if problem:
        detected_domain, lawyers = analyze_and_recommend(problem, float(max_fee) if max_fee else None)
        is_ai_recommendation = True
    else:
        connection = get_db_connection()
        
        # Build base query
        query = """
            SELECT users.name, users.email, users.phone, lawyers.* 
            FROM users 
            JOIN lawyers ON users.id = lawyers.user_id 
            WHERE 1=1
        """
        params = []

        if specialization:
            query += " AND lawyers.specialization = ?"
            params.append(specialization)

        # Normalize city spelling (e.g. banglore -> bangalore, blr)
        loc_normalized = location.lower()
        if "bang" in loc_normalized or "blr" in loc_normalized:
            query += " AND (lawyers.location LIKE '%Bangalore%' OR lawyers.location LIKE '%Banglore%')"
        elif location:
            query += " AND lawyers.location LIKE ?"
            params.append(f"%{location}%")

        if experience:
            query += " AND lawyers.experience >= ?"
            params.append(int(experience))

        if max_fee:
            query += " AND lawyers.consultation_fee <= ?"
            params.append(float(max_fee))

        query += " ORDER BY lawyers.rating DESC, lawyers.experience DESC"
        lawyers_rows = connection.execute(query, params).fetchall()
        lawyers = [dict(l) for l in lawyers_rows]

        # SMART FALLBACK: If strict combination returned 0 matches, perform smart relaxed query
        if not lawyers and (specialization or location or max_fee):
            fallback_applied = True
            fallback_query = """
                SELECT users.name, users.email, users.phone, lawyers.* 
                FROM users JOIN lawyers ON users.id = lawyers.user_id 
                WHERE 1=1
            """
            fb_params = []
            if specialization:
                fallback_query += " AND lawyers.specialization = ?"
                fb_params.append(specialization)
            
            fallback_query += " ORDER BY lawyers.rating DESC, lawyers.experience DESC"
            fallback_rows = connection.execute(fallback_query, fb_params).fetchall()
            lawyers = [dict(l) for l in fallback_rows]

            # If still empty, return top advocates across all domains
            if not lawyers:
                all_rows = connection.execute(
                    "SELECT users.name, users.email, users.phone, lawyers.* FROM users JOIN lawyers ON users.id = lawyers.user_id ORDER BY lawyers.rating DESC"
                ).fetchall()
                lawyers = [dict(l) for l in all_rows]

        connection.close()

    return render_template(
        "lawyers.html",
        lawyers=lawyers,
        selected_specialization=specialization,
        selected_location=location,
        selected_experience=experience,
        selected_max_fee=max_fee,
        is_ai_recommendation=is_ai_recommendation,
        user_problem=problem,
        detected_domain=detected_domain,
        fallback_applied=fallback_applied
    )


@app.route("/lawyer/<int:lawyer_id>")
def lawyer_profile(lawyer_id):
    connection = get_db_connection()
    lawyer = connection.execute(
        """
        SELECT users.name, users.email, users.phone, lawyers.* 
        FROM users 
        JOIN lawyers ON users.id = lawyers.user_id 
        WHERE lawyers.id = ?
        """,
        (lawyer_id,)
    ).fetchone()

    if not lawyer:
        connection.close()
        flash("Lawyer profile not found.", "danger")
        return redirect(url_for("lawyers_directory"))

    reviews = connection.execute(
        """
        SELECT reviews.*, users.name as user_name 
        FROM reviews 
        JOIN users ON reviews.user_id = users.id 
        WHERE reviews.lawyer_id = ? 
        ORDER BY reviews.created_at DESC
        """,
        (lawyer_id,)
    ).fetchall()

    connection.close()

    current_date = datetime.now().strftime("%Y-%m-%d")

    return render_template(
        "lawyer_profile.html",
        lawyer=dict(lawyer),
        reviews=[dict(r) for r in reviews],
        current_date=current_date
    )


# =========================================================
# AI RECOMMENDATION POST ROUTE
# =========================================================

@app.route("/recommend", methods=["POST"])
def recommend_post():
    problem = request.form.get("problem", "").strip()
    max_fee = request.form.get("max_fee", "").strip()

    if not problem:
        flash("Please enter a legal problem description for AI matching.", "info")
        return redirect(url_for("lawyers_directory"))

    return redirect(url_for("lawyers_directory", problem=problem, max_fee=max_fee))


# =========================================================
# USER AUTHENTICATION
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        phone = request.form["phone"].strip()
        password = request.form["password"]

        hashed_password = generate_password_hash(password)
        connection = get_db_connection()

        try:
            connection.execute(
                "INSERT INTO users (name, email, phone, password, role) VALUES (?, ?, ?, ?, 'user')",
                (name, email, phone, hashed_password)
            )
            connection.commit()
            connection.close()
            flash("Client registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except Exception:
            connection.close()
            flash("Email address already registered.", "danger")
            return redirect(url_for("register"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]

        connection = get_db_connection()
        user = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        connection.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]

            flash(f"Welcome back, {user['name']}!", "success")
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            elif user["role"] == "lawyer":
                return redirect(url_for("lawyer_dashboard"))
            else:
                return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


# =========================================================
# CLIENT DASHBOARD & APPOINTMENTS
# =========================================================

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session or session.get("role") != "user":
        flash("Please log in as a client to access your dashboard.", "info")
        return redirect(url_for("login"))

    user_id = session["user_id"]
    connection = get_db_connection()

    appointments = connection.execute(
        """
        SELECT appointments.*, users.name as lawyer_name, lawyers.specialization, lawyers.location, lawyers.consultation_fee
        FROM appointments
        JOIN lawyers ON appointments.lawyer_id = lawyers.id
        JOIN users ON lawyers.user_id = users.id
        WHERE appointments.user_id = ?
        ORDER BY appointments.created_at DESC
        """,
        (user_id,)
    ).fetchall()

    documents = connection.execute(
        "SELECT * FROM documents WHERE user_id = ? ORDER BY uploaded_at DESC",
        (user_id,)
    ).fetchall()

    connection.close()

    appointments_list = [dict(a) for a in appointments]
    total_appointments = len(appointments_list)
    pending_appointments = sum(1 for a in appointments_list if a['status'] == 'pending')
    completed_appointments = sum(1 for a in appointments_list if a['status'] == 'completed')
    total_documents = len(documents)

    return render_template(
        "dashboard.html",
        name=session["user_name"],
        role=session["role"],
        appointments=appointments_list,
        documents=[dict(d) for d in documents],
        total_appointments=total_appointments,
        pending_appointments=pending_appointments,
        completed_appointments=completed_appointments,
        total_documents=total_documents
    )


@app.route("/book_appointment/<int:lawyer_id>", methods=["POST"])
def book_appointment(lawyer_id):
    if "user_id" not in session or session.get("role") != "user":
        flash("You must be logged in as a client to book consultations.", "danger")
        return redirect(url_for("login"))

    date = request.form.get("date")
    time_slot = request.form.get("time")
    consultation_type = request.form.get("consultation_type", "video")
    description = request.form.get("description", "").strip()

    connection = get_db_connection()
    connection.execute(
        """
        INSERT INTO appointments (user_id, lawyer_id, date, time, consultation_type, status, description)
        VALUES (?, ?, ?, ?, ?, 'pending', ?)
        """,
        (session["user_id"], lawyer_id, date, time_slot, consultation_type, description)
    )
    connection.commit()
    connection.close()

    flash("Appointment request submitted successfully! The lawyer will review your request.", "success")
    return redirect(url_for("appointments"))


@app.route("/appointments")
def appointments():
    if "user_id" not in session or session.get("role") != "user":
        flash("Please log in to view your appointments.", "info")
        return redirect(url_for("login"))

    connection = get_db_connection()
    appointments = connection.execute(
        """
        SELECT appointments.*, users.name as lawyer_name, lawyers.specialization, lawyers.consultation_fee
        FROM appointments
        JOIN lawyers ON appointments.lawyer_id = lawyers.id
        JOIN users ON lawyers.user_id = users.id
        WHERE appointments.user_id = ?
        ORDER BY appointments.created_at DESC
        """,
        (session["user_id"],)
    ).fetchall()
    connection.close()

    return render_template("appointments.html", appointments=[dict(a) for a in appointments])


@app.route("/review/<int:appointment_id>", methods=["POST"])
def review_lawyer(appointment_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    rating = int(request.form.get("rating", 5))
    review_text = request.form.get("review", "").strip()

    connection = get_db_connection()
    appt = connection.execute("SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()

    if appt:
        connection.execute(
            "INSERT INTO reviews (user_id, lawyer_id, appointment_id, rating, review) VALUES (?, ?, ?, ?, ?)",
            (session["user_id"], appt["lawyer_id"], appointment_id, rating, review_text)
        )
        # Recalculate lawyer average rating
        avg_rating = connection.execute(
            "SELECT AVG(rating) FROM reviews WHERE lawyer_id = ?", (appt["lawyer_id"],)
        ).fetchone()[0]
        if avg_rating:
            connection.execute("UPDATE lawyers SET rating = ? WHERE id = ?", (round(avg_rating, 1), appt["lawyer_id"]))

        connection.commit()
        flash("Thank you for your rating and review!", "success")

    connection.close()
    return redirect(url_for("appointments"))


# =========================================================
# LAWYER PORTAL & MANAGEMENT
# =========================================================

@app.route("/lawyer/register", methods=["GET", "POST"])
def lawyer_register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        phone = request.form["phone"].strip()
        password = request.form["password"]
        specialization = request.form["specialization"]
        experience = request.form["experience"]
        location = request.form["location"].strip()
        bar_registration_no = request.form["bar_registration_no"].strip()
        consultation_fee = request.form["consultation_fee"]
        qualification = request.form.get("qualification", "").strip()
        bio = request.form.get("bio", "").strip()

        doc_filename = None
        if 'verification_document' in request.files:
            file = request.files['verification_document']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                doc_filename = f"bar_doc_{int(datetime.now().timestamp())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], doc_filename))

        hashed_password = generate_password_hash(password)
        connection = get_db_connection()

        try:
            cursor = connection.execute(
                "INSERT INTO users (name, email, phone, password, role) VALUES (?, ?, ?, ?, 'lawyer')",
                (name, email, phone, hashed_password)
            )
            user_id = cursor.lastrowid

            connection.execute(
                """
                INSERT INTO lawyers 
                (user_id, specialization, experience, location, bar_registration_no, consultation_fee, qualification, bio, verification_document, verification_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                """,
                (user_id, specialization, experience, location, bar_registration_no, consultation_fee, qualification, bio, doc_filename)
            )
            connection.commit()
            connection.close()
            flash("Lawyer registration successful! Profile submitted for admin verification.", "success")
            return redirect(url_for("login"))
        except Exception as e:
            connection.rollback()
            connection.close()
            flash(f"Registration failed. Email or Bar Reg may already exist.", "danger")
            return redirect(url_for("lawyer_register"))

    return render_template("lawyer/register.html")


@app.route("/lawyer/dashboard")
def lawyer_dashboard():
    if "user_id" not in session or session.get("role") != "lawyer":
        flash("Access denied. Lawyer account required.", "danger")
        return redirect(url_for("login"))

    connection = get_db_connection()
    lawyer = connection.execute(
        """
        SELECT users.name, users.email, users.phone, lawyers.* 
        FROM users JOIN lawyers ON users.id = lawyers.user_id 
        WHERE users.id = ?
        """,
        (session["user_id"],)
    ).fetchone()

    if not lawyer:
        connection.close()
        flash("Lawyer profile not found.", "danger")
        return redirect(url_for("login"))

    pending_appts = connection.execute(
        """
        SELECT appointments.*, users.name as user_name, users.phone 
        FROM appointments JOIN users ON appointments.user_id = users.id 
        WHERE appointments.lawyer_id = ? AND appointments.status = 'pending'
        ORDER BY appointments.created_at DESC
        """,
        (lawyer["id"],)
    ).fetchall()

    scheduled_appts = connection.execute(
        """
        SELECT appointments.*, users.name as user_name, lawyers.consultation_fee 
        FROM appointments 
        JOIN users ON appointments.user_id = users.id 
        JOIN lawyers ON appointments.lawyer_id = lawyers.id
        WHERE appointments.lawyer_id = ? AND appointments.status IN ('accepted', 'approved', 'completed')
        ORDER BY appointments.created_at DESC
        """,
        (lawyer["id"],)
    ).fetchall()

    connection.close()

    pending_list = [dict(a) for a in pending_appts]
    scheduled_list = [dict(a) for a in scheduled_appts]
    total_earnings = sum(a['consultation_fee'] for a in scheduled_list if a['status'] == 'completed')

    return render_template(
        "lawyer/dashboard.html",
        lawyer=dict(lawyer),
        pending_appointments=pending_list,
        scheduled_appointments=scheduled_list,
        pending_count=len(pending_list),
        scheduled_count=len([a for a in scheduled_list if a['status'] != 'completed']),
        total_earnings=total_earnings
    )


@app.route("/lawyer/profile", methods=["GET", "POST"])
def lawyer_profile_edit():
    if "user_id" not in session or session.get("role") != "lawyer":
        return redirect(url_for("login"))

    connection = get_db_connection()

    if request.method == "POST":
        specialization = request.form["specialization"]
        experience = request.form["experience"]
        location = request.form["location"].strip()
        consultation_fee = request.form["consultation_fee"]
        bar_registration_no = request.form["bar_registration_no"].strip()
        qualification = request.form["qualification"].strip()
        bio = request.form["bio"].strip()

        lawyer = connection.execute("SELECT * FROM lawyers WHERE user_id = ?", (session["user_id"],)).fetchone()
        doc_filename = lawyer["verification_document"] if lawyer else None

        if 'verification_document' in request.files:
            file = request.files['verification_document']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                doc_filename = f"bar_doc_{int(datetime.now().timestamp())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], doc_filename))

        connection.execute(
            """
            UPDATE lawyers SET 
            specialization = ?, experience = ?, location = ?, consultation_fee = ?, 
            bar_registration_no = ?, qualification = ?, bio = ?, verification_document = ?
            WHERE user_id = ?
            """,
            (specialization, experience, location, consultation_fee, bar_registration_no, qualification, bio, doc_filename, session["user_id"])
        )
        connection.commit()
        connection.close()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("lawyer_dashboard"))

    lawyer = connection.execute(
        "SELECT users.name, users.email, users.phone, lawyers.* FROM users JOIN lawyers ON users.id = lawyers.user_id WHERE users.id = ?",
        (session["user_id"],)
    ).fetchone()
    connection.close()

    return render_template("lawyer/profile.html", lawyer=dict(lawyer))


@app.route("/lawyer/earnings")
def lawyer_earnings():
    if "user_id" not in session or session.get("role") != "lawyer":
        return redirect(url_for("login"))

    connection = get_db_connection()
    lawyer = connection.execute("SELECT * FROM lawyers WHERE user_id = ?", (session["user_id"],)).fetchone()

    completed_appts = connection.execute(
        """
        SELECT appointments.*, users.name as user_name, lawyers.consultation_fee
        FROM appointments 
        JOIN users ON appointments.user_id = users.id 
        JOIN lawyers ON appointments.lawyer_id = lawyers.id
        WHERE appointments.lawyer_id = ? AND appointments.status = 'completed'
        ORDER BY appointments.created_at DESC
        """,
        (lawyer["id"],)
    ).fetchall()
    connection.close()

    completed_list = [dict(a) for a in completed_appts]
    total_earnings = sum(a["consultation_fee"] for a in completed_list)

    return render_template(
        "lawyer/earnings.html",
        lawyer=dict(lawyer),
        completed_appointments=completed_list,
        total_earnings=total_earnings,
        completed_count=len(completed_list),
        rating=lawyer["rating"]
    )


@app.route("/lawyer/appointment/<int:appointment_id>/<action>")
def handle_appointment_action(appointment_id, action):
    if "user_id" not in session or session.get("role") != "lawyer":
        return redirect(url_for("login"))

    connection = get_db_connection()
    new_status = 'accepted' if action == 'accept' else 'rejected'
    connection.execute("UPDATE appointments SET status = ? WHERE id = ?", (new_status, appointment_id))
    connection.commit()
    connection.close()

    flash(f"Appointment request {new_status}!", "success" if action == 'accept' else "info")
    return redirect(url_for("lawyer_dashboard"))


# =========================================================
# SIMULATED CONSULTATION ROOM & FILE SHARING
# =========================================================

@app.route("/appointment/<int:appointment_id>/consultation")
def consultation_room(appointment_id):
    if "user_id" not in session:
        flash("Please log in to join consultation.", "info")
        return redirect(url_for("login"))

    connection = get_db_connection()
    appt = connection.execute(
        """
        SELECT appointments.*, 
               client.name as user_name, 
               lawyer_user.name as lawyer_name, 
               lawyers.specialization
        FROM appointments
        JOIN users as client ON appointments.user_id = client.id
        JOIN lawyers ON appointments.lawyer_id = lawyers.id
        JOIN users as lawyer_user ON lawyers.user_id = lawyer_user.id
        WHERE appointments.id = ?
        """,
        (appointment_id,)
    ).fetchone()

    if not appt:
        connection.close()
        flash("Consultation session not found.", "danger")
        return redirect(url_for("home"))

    documents = connection.execute(
        "SELECT * FROM documents WHERE appointment_id = ? ORDER BY uploaded_at DESC",
        (appointment_id,)
    ).fetchall()

    consultation_summary = connection.execute(
        "SELECT * FROM consultations WHERE appointment_id = ?",
        (appointment_id,)
    ).fetchone()

    connection.close()

    return render_template(
        "consultation.html",
        appointment=dict(appt),
        documents=[dict(d) for d in documents],
        consultation_summary=dict(consultation_summary) if consultation_summary else None
    )


@app.route("/save_summary/<int:appointment_id>", methods=["POST"])
def save_summary(appointment_id):
    if "user_id" not in session or session.get("role") != "lawyer":
        flash("Only the assigned lawyer can submit consultation summaries.", "danger")
        return redirect(url_for("login"))

    summary = request.form.get("summary", "").strip()
    if summary:
        connection = get_db_connection()
        connection.execute(
            "INSERT OR REPLACE INTO consultations (appointment_id, summary) VALUES (?, ?)",
            (appointment_id, summary)
        )
        connection.execute(
            "UPDATE appointments SET status = 'completed' WHERE id = ?",
            (appointment_id,)
        )
        connection.commit()
        connection.close()
        flash("Consultation completed and legal summary saved successfully!", "success")

    return redirect(url_for("consultation_room", appointment_id=appointment_id))


@app.route("/upload_document", methods=["POST"])
def upload_document():
    if "user_id" not in session:
        return redirect(url_for("login"))

    appointment_id = request.form.get("appointment_id")
    if 'document' in request.files:
        file = request.files['document']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            saved_name = f"doc_{int(datetime.now().timestamp())}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], saved_name))

            connection = get_db_connection()
            connection.execute(
                "INSERT INTO documents (user_id, appointment_id, file_name, file_path) VALUES (?, ?, ?, ?)",
                (session["user_id"], appointment_id, filename, saved_name)
            )
            connection.commit()
            connection.close()
            flash("Case document uploaded successfully!", "success")

    return redirect(url_for("consultation_room", appointment_id=appointment_id))


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# =========================================================
# ADMIN MANAGEMENT ROUTES
# =========================================================

@app.route("/admin/dashboard")
def admin_dashboard():
    if "user_id" not in session or session.get("role") != "admin":
        flash("Access denied. Administrator account required.", "danger")
        return redirect(url_for("login"))

    connection = get_db_connection()
    total_users = connection.execute("SELECT COUNT(*) FROM users WHERE role = 'user'").fetchone()[0]
    total_lawyers = connection.execute("SELECT COUNT(*) FROM lawyers").fetchone()[0]
    pending_lawyers = connection.execute("SELECT COUNT(*) FROM lawyers WHERE verification_status = 'pending'").fetchone()[0]
    verified_lawyers = connection.execute("SELECT COUNT(*) FROM lawyers WHERE verification_status = 'approved'").fetchone()[0]
    connection.close()

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_lawyers=total_lawyers,
        pending_lawyers=pending_lawyers,
        verified_lawyers=verified_lawyers
    )


@app.route("/admin/lawyers")
def admin_lawyers():
    if "user_id" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    connection = get_db_connection()
    lawyers = connection.execute(
        """
        SELECT users.name, users.email, users.phone, lawyers.* 
        FROM users JOIN lawyers ON users.id = lawyers.user_id 
        ORDER BY lawyers.created_at DESC
        """
    ).fetchall()
    connection.close()

    return render_template("admin/lawyers.html", lawyers=[dict(l) for l in lawyers])


@app.route("/admin/lawyer/<int:lawyer_id>/<action>")
def admin_verify_lawyer(lawyer_id, action):
    if "user_id" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    status = 'approved' if action == 'approve' else 'rejected'
    connection = get_db_connection()
    connection.execute("UPDATE lawyers SET verification_status = ? WHERE id = ?", (status, lawyer_id))
    connection.commit()
    connection.close()

    flash(f"Lawyer verification status updated to '{status}'!", "success")
    return redirect(url_for("admin_lawyers"))


@app.route("/admin/users")
def admin_users():
    if "user_id" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    connection = get_db_connection()
    users = connection.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    connection.close()

    return render_template("admin/users.html", users=[dict(u) for u in users])


@app.route("/admin/user/<int:user_id>/delete")
def admin_delete_user(user_id):
    if "user_id" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    connection = get_db_connection()
    connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
    connection.commit()
    connection.close()

    flash("User account deleted.", "info")
    return redirect(url_for("admin_users"))


# START APPLICATION
if __name__ == "__main__":
    app.run(debug=True, port=5000)