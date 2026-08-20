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

# INITIALIZE DATABASE & SEED DEFAULT ADMIN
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

create_admin()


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
    "Intellectual Property Law": ["trademark", "patent", "copyright", "brand", "design", "piracy", "infringement"],
    "Tax Law": ["tax", "gst", "income tax", "audit", "notice", "penalty", "revenue"]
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

    if problem:
        detected_domain, lawyers = analyze_and_recommend(problem, float(max_fee) if max_fee else None)
        is_ai_recommendation = True
    else:
        connection = get_db_connection()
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

        if location:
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
        detected_domain=detected_domain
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