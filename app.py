from flask import Flask, render_template, request, redirect, url_for, session, make_response, flash, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date
from functools import wraps
from database import get_db_connection, init_db
from utils import extract_skills, score_resume
from dotenv import load_dotenv
from collections import Counter
import os
import openai
import math
import asyncio
import aiohttp
import re
import json
import requests
import docx
import PyPDF2
from io import BytesIO
from pathlib import Path

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False


load_dotenv(dotenv_path=Path(__file__).parent / ".env")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
print("OPENROUTER_API_KEY loaded:", OPENROUTER_API_KEY)

import requests

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"


app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'

# Initialize DB
init_db()

# ---------------------- NO-CACHE DECORATOR ----------------------
def nocache(view):
    @wraps(view)
    def no_cache(*args, **kwargs):
        response = make_response(view(*args, **kwargs))
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    return no_cache

# ---------------------- HOME ----------------------
@app.route("/")
def index():
    return render_template("index.html")

# ---------------------- SIGNUP ----------------------
@app.route("/signup", methods=["GET", "POST"])
@nocache
def signup():
    if request.method == "POST":
        role = request.form.get("role", "applicant")
        conn = get_db_connection()
        cursor = conn.cursor()

        if role == "company":
            company_name = request.form.get("company_name")
            cin = request.form.get("cin")
            email = request.form.get("email")
            password = request.form.get("password")
            password2 = request.form.get("password2")
            if password != password2:
                flash("Passwords do not match", "error")
                return redirect(url_for("signup"))
            password_hashed = generate_password_hash(password)
            cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
            if cursor.fetchone():
                flash("Email already registered", "error")
                return redirect(url_for("signup"))
            cursor.execute("""
                INSERT INTO users (username, email, password, role, extra1, extra2)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (company_name, email, password_hashed, "company", cin, None))
        else:
            name = request.form.get("name")
            username = request.form.get("username")
            dob = request.form.get("dob")
            email = request.form.get("email")
            password = request.form.get("password")
            password2 = request.form.get("password2")
            if password != password2:
                flash("Passwords do not match", "error")
                return redirect(url_for("signup"))
            password_hashed = generate_password_hash(password)
            cursor.execute("SELECT * FROM users WHERE email = ? OR username = ?", (email, username))
            if cursor.fetchone():
                flash("Email or username already exists", "error")
                return redirect(url_for("signup"))
            cursor.execute("""
                INSERT INTO users (username, email, password, role, extra1, extra2)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (username, email, password_hashed, "applicant", name, dob))

        conn.commit()
        conn.close()
        flash("Signup successful! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")

# ---------------------- LOGIN ----------------------
@app.route("/login", methods=["GET", "POST"])
@nocache
def login():
    if request.method == "POST":
        login_input = request.form.get("login_input")
        password = request.form.get("password")
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ? OR email = ?", (login_input, login_input))
        user = cursor.fetchone()
        conn.close()
        if not user:
            flash("Account does not exist", "error")
            return redirect(url_for("login"))
        if not check_password_hash(user["password"], password):
            flash("Incorrect password", "error")
            return redirect(url_for("login"))
        session['user_id'] = user["id"]
        session['role'] = user["role"]
        if user["role"] == 'company':
            return redirect(url_for("company_dashboard"))
        else:
            return redirect(url_for("individual_dashboard"))
    return render_template("login.html")

# ---------------------- LOGOUT ----------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------------------- COMPANY DASHBOARD ----------------------
@app.route("/company")
@nocache
def company_dashboard():
    if 'user_id' not in session or session.get('role') != 'company':
        return redirect(url_for("login"))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs WHERE company_id = ?", (session['user_id'],))
    jobs = cursor.fetchall()
    conn.close()
    return render_template("company_dashboard.html", jobs=jobs)

# ---------------------- POST JOB ----------------------
@app.route("/post_job", methods=["POST"])
def post_job():
    if 'user_id' not in session or session.get('role') != 'company':
        return redirect(url_for("login"))
    title = request.form.get("title")
    description = request.form.get("description")
    requirements = request.form.get("requirements")
    deadline = request.form.get("deadline")
    fields = request.form.get("fields", "")
    fields_clean = ",".join([f.strip().lower() for f in fields.split(",") if f.strip()])
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO jobs (company_id, title, description, requirements, deadline, fields) VALUES (?, ?, ?, ?, ?, ?)",
        (session['user_id'], title, description, requirements, deadline, fields_clean)
    )
    conn.commit()
    conn.close()
    flash("Job posted successfully!", "success")
    return redirect(url_for("company_dashboard"))

# ---------------------- INDIVIDUAL DASHBOARD ----------------------
@app.route("/individual", methods=["GET"])
@nocache
def individual_dashboard():
    if 'user_id' not in session or session.get('role') != 'applicant':
        return redirect(url_for("login"))

    user_id = session["user_id"]
    search_query = request.args.get("query", "").strip().lower()
    today_str = date.today().isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT job_id FROM applications WHERE user_id = ?", (user_id,))
    applied_job_ids = {row["job_id"] for row in cursor.fetchall()}

    cursor.execute("""
        SELECT jobs.*, users.username AS company_name
        FROM jobs
        JOIN users ON users.id = jobs.company_id
        WHERE deadline >= ?
    """, (today_str,))
    all_jobs = cursor.fetchall()

    available_jobs = []
    for job in all_jobs:
        job_fields = [f.strip() for f in job["fields"].lower().split(",")]
        matches_search = search_query in job_fields if search_query else True
        job_dict = dict(job)
        job_dict["already_applied"] = job["id"] in applied_job_ids
        if matches_search:
            available_jobs.append(job_dict)

    conn.close()
    return render_template("individual_dashboard.html",
        applied_job_ids=applied_job_ids,
        search_results=available_jobs,
        search_query=search_query
    )

# ---------------------- APPLY TO JOB ----------------------
@app.route("/apply/<int:job_id>", methods=["POST"])
def apply(job_id):
    if 'user_id' not in session or session.get('role') != 'applicant':
        return redirect(url_for("login"))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM applications WHERE user_id = ? AND job_id = ?", (user_id, job_id))
    if cursor.fetchone():
        conn.close()
        flash("You have already applied for this job.", "error")
        return redirect(url_for("individual_dashboard"))

    resume_file = request.files.get("resume")
    if not resume_file:
        flash("No resume uploaded", "error")
        return redirect(url_for("individual_dashboard"))

    filename = resume_file.filename.lower()
    resume_text = ""

    try:
        if filename.endswith(".txt"):
            resume_text = resume_file.read().decode('utf-8')
        elif filename.endswith(".pdf"):
            pdf_reader = PyPDF2.PdfReader(resume_file)
            resume_text = "\n".join(page.extract_text() for page in pdf_reader.pages if page.extract_text())
        elif filename.endswith(".docx"):
            doc = docx.Document(resume_file)
            resume_text = "\n".join(paragraph.text for paragraph in doc.paragraphs)
        else:
            flash("Unsupported file type. Please upload .txt, .pdf, or .docx", "error")
            return redirect(url_for("individual_dashboard"))
    except Exception as e:
        flash(f"Could not parse resume: {e}", "error")
        return redirect(url_for("individual_dashboard"))

    cursor.execute("SELECT requirements FROM jobs WHERE id = ?", (job_id,))
    job = cursor.fetchone()
    jd_text = job["requirements"]

    score = score_resume(resume_text, jd_text)
    res_skills = extract_skills(resume_text)
    jd_skills = extract_skills(jd_text)
    missing = jd_skills - res_skills

    cursor.execute("""
        INSERT INTO applications (user_id, job_id, resume_text, score, missing_skills)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, job_id, resume_text, score, ', '.join(missing)))

    conn.commit()
    conn.close()
    flash("Application submitted successfully!", "success")
    return redirect(url_for("individual_dashboard"))

@app.route("/view_profile/<int:user_id>")
def view_profile(user_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()

    conn.close()

    if user is None:
        return "User not found", 404

    return render_template("view_profile.html", user=user)

# ---------------------- PROFILE PAGE ----------------------
@app.route("/profile", methods=["GET"])
@nocache
def profile():
    if 'user_id' not in session or session.get('role') != 'applicant':
        return redirect(url_for("login"))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()

    user = dict(row) if row else {}
    description = user.get("description") or ""
    skills_raw = user.get("skills") or ""
    skills = skills_raw.split(",") if skills_raw else []

    return render_template("profile.html",
        user=user,
        description=description,
        skills=skills,
        name=user.get("extra1", ""),
        username=user.get("username", ""),
        dob=user.get("extra2", ""),
        email=user.get("email", "")
    )

# ---------------------- UPDATE PROFILE ----------------------
@app.route('/update_profile', methods=['POST'])
def update_profile():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()

    username = data.get("username")
    description = data.get("description")
    skills = data.get("skills", [])
    linkedinLk = data.get("linkedinLk")  # <-- NEW

    # FIXED: use get_db_connection instead of get_db()
    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("""
        UPDATE users
        SET username=?, description=?, skills=?, linkedinLk=?
        WHERE id=?
    """, (username, description, ",".join(skills), linkedinLk, session["user_id"]))

    db.commit()
    db.close()

    return jsonify({"status": "success"})

# ---------------------Resume PDF generation ----------------------
def generate_pdf_reportlab(resume: dict, template: str = "minimal"):
    """
    Create a PDF bytes object from resume dict using reportlab.
    Template can be 'minimal', 'corporate', or 'modern'.
    Returns BytesIO.
    """
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab package not installed. Install with: pip install reportlab")

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    margin = 50

    # pick colors/styles based on template
    if template == "minimal":
        primary = (0, 0, 0) 
        header_y = height - margin
        # Header
        name = f"{resume['personal'].get('firstName','')} {resume['personal'].get('lastName','')}".strip()
        title = resume['personal'].get('title','')
        c.setFont("Helvetica-Bold", 18)
        c.drawString(margin, header_y, name)
        c.setFont("Helvetica", 12)
        c.drawString(margin, header_y - 20, title)
        y = header_y - 40
        # contact
        contact = f"{resume['contact'].get('email','')} {(' | ' + resume['contact'].get('phone','')) if resume['contact'].get('phone') else ''}"
        c.setFont("Helvetica", 10)
        c.drawString(margin, y, contact)
        y -= 18
        # sections
        def section(title_text):
            nonlocal y
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, title_text)
            y -= 14
            c.setFont("Helvetica", 10)
        # Education
        if resume.get("education"):
            section("Education")
            for ed in resume["education"]:
                c.setFont("Helvetica-Bold", 10)
                c.drawString(margin, y, ed.get("degree",""))
                c.setFont("Helvetica", 10)
                c.drawString(margin+180, y, ed.get("school",""))
                c.drawRightString(width - margin, y, f"{ed.get('from','')} - {ed.get('to','')}")
                y -= 14
            y -= 6
        # Experience
        if resume.get("experience"):
            section("Experience")
            for ex in resume["experience"]:
                c.setFont("Helvetica-Bold", 10)
                c.drawString(margin, y, f"{ex.get('role','')} @ {ex.get('company','')}")
                c.setFont("Helvetica", 10)
                c.drawRightString(width - margin, y, f"{ex.get('from','')} - {ex.get('to','')}")
                y -= 12
                # details (wrap)
                details = ex.get("details","")
                for line in split_text(details, 90):
                    c.drawString(margin+8, y, line)
                    y -= 12
                y -= 6
            y -= 4
        # Skills
        if resume.get("skills"):
            section("Skills")
            skills_line = ", ".join(resume["skills"])
            for line in split_text(skills_line, 100):
                c.drawString(margin, y, line)
                y -= 12
            y -= 6
        # Projects
        if resume.get("projects"):
            section("Projects")
            for p in resume["projects"]:
                c.setFont("Helvetica-Bold", 10)
                c.drawString(margin, y, p.get("title",""))
                c.setFont("Helvetica", 10)
                y -= 12
                for line in split_text(p.get("desc",""), 100):
                    c.drawString(margin+6, y, line)
                    y -= 12
                y -= 6

    elif template == "corporate":
        # corporate: use a colored header bar
        header_y = height - margin + 6
        c.setFillColorRGB(0.09, 0.45, 0.89)  # blue
        c.rect(0, header_y-48, width, 56, fill=1, stroke=0)
        c.setFillColorRGB(1,1,1)
        name = f"{resume['personal'].get('firstName','')} {resume['personal'].get('lastName','')}".strip()
        c.setFont("Helvetica-Bold", 18)
        c.drawString(margin, header_y-18, name)
        c.setFont("Helvetica", 11)
        c.drawString(margin, header_y-36, resume['personal'].get('title',''))
        y = header_y - 64
        c.setFillColorRGB(0,0,0)
        c.setFont("Helvetica-Bold", 12)
        if resume.get("experience"):
            c.drawString(margin, y, "Experience")
            y -= 16
            for ex in resume["experience"]:
                c.setFont("Helvetica-Bold", 11)
                c.drawString(margin, y, f"{ex.get('role','')} — {ex.get('company','')}")
                c.setFont("Helvetica", 10)
                c.drawRightString(width - margin, y, f"{ex.get('from','')} - {ex.get('to','')}")
                y -= 12
                for line in split_text(ex.get("details",""), 90):
                    c.drawString(margin+6, y, line)
                    y -= 12
                y -= 6
        # skills & education in side area (bottom)
        y -= 6
        if resume.get("skills"):
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, "Skills")
            y -= 14
            c.setFont("Helvetica", 10)
            for line in split_text(", ".join(resume.get("skills", [])), 100):
                c.drawString(margin, y, line)
                y -= 12
    else:
        # modern: left column for contact, right for content, blue accents
        y = height - margin
        name = f"{resume['personal'].get('firstName','')} {resume['personal'].get('lastName','')}".strip()
        c.setFont("Helvetica-Bold", 20)
        c.setFillColorRGB(0.06, 0.38, 0.78)
        c.drawString(margin, y, name)
        c.setFillColorRGB(0,0,0)
        c.setFont("Helvetica", 12)
        c.drawString(margin, y-20, resume['personal'].get('title',''))
        # small contact block on right
        contact_block_x = width - margin - 160
        c.setFont("Helvetica", 9)
        cb = resume.get("contact", {})
        c.drawRightString(contact_block_x + 150, y, cb.get("email",""))
        c.drawRightString(contact_block_x + 150, y-12, cb.get("phone",""))
        y -= 36
        if resume.get("experience"):
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, "Experience")
            y -= 14
            for ex in resume["experience"]:
                c.setFont("Helvetica-Bold", 10)
                c.drawString(margin, y, f"{ex.get('role','')} — {ex.get('company','')}")
                c.setFont("Helvetica", 9)
                c.drawRightString(width - margin, y, f"{ex.get('from','')} - {ex.get('to','')}")
                y -= 12
                for line in split_text(ex.get("details",""), 80):
                    c.drawString(margin+6, y, line)
                    y -= 11
                y -= 6
        if resume.get("skills"):
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, "Skills")
            y -= 14
            c.setFont("Helvetica", 9)
            for line in split_text(", ".join(resume.get("skills",[])), 100):
                c.drawString(margin, y, line)
                y -= 11

    c.showPage()
    c.save()
    buf.seek(0)
    return buf

def split_text(text, max_chars):
    """
    Utility to break a long text into lines of approx max_chars.
    """
    if not text:
        return []
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_chars:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

@app.route('/build_resume', methods=['POST'])
def build_resume():
    """
    Accepts JSON: { template: 'minimal'|'corporate'|'modern', resume: { ... } }
    Returns PDF file as attachment.
    """
    if not REPORTLAB_AVAILABLE:
        return jsonify({"error": "reportlab not installed on server. Install with pip install reportlab"}), 500

    try:
        payload = request.get_json()
        template = payload.get("template", "minimal")
        resume = payload.get("resume", {})
        # ensure required keys exist
        resume.setdefault("personal", {})
        resume.setdefault("contact", {})
        resume.setdefault("education", [])
        resume.setdefault("experience", [])
        resume.setdefault("skills", [])
        resume.setdefault("projects", [])

        pdf_buf = generate_pdf_reportlab(resume, template=template)
        pdf_buf.seek(0)
        return send_file(
            pdf_buf,
            mimetype="application/pdf",
            as_attachment=True,
            download_name="resume.pdf"
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

# ---------------------- VIEW APPLICANTS ----------------------
@app.route("/view_applicants/<int:job_id>")
@nocache
def view_applicants(job_id):
    if 'user_id' not in session or session.get('role') != 'company':
        return redirect(url_for("login"))

    # Read filter option from query parameter
    filter_option = request.args.get("filter", "all")  # default: show all

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT applications.*, users.username AS applicant_name
        FROM applications
        JOIN users ON users.id = applications.user_id
        WHERE applications.job_id = ?
        ORDER BY score DESC
    """, (job_id,))
    all_applicants = cursor.fetchall()
    conn.close()

    # --------------------------
    # TOP 20% LOGIC
    # --------------------------
    if filter_option == "top20":
        total = len(all_applicants)
        top_count = max(1, math.ceil(total * 0.20))
        applications = all_applicants[:top_count]
    else:
        applications = all_applicants  # show all applicants

    # --------------------------
    # SCORE BUCKETING FOR BAR CHART
    # --------------------------
    from collections import Counter

    def bucket(score):
        if score <= 0.2: return "0–0.2"
        if score <= 0.4: return "0.2–0.4"
        if score <= 0.6: return "0.4–0.6"
        if score <= 0.8: return "0.6–0.8"
        return "0.8–1.0"

    all_scores = [app["score"] for app in all_applicants]
    score_buckets = Counter(bucket(s) for s in all_scores)

    # ensure all ranges exist even if count is 0
    for r in ["0–0.2", "0.2–0.4", "0.4–0.6", "0.6–0.8", "0.8–1.0"]:
        score_buckets.setdefault(r, 0)

    return render_template(
        "applicants.html",
        applications=applications,
        filter_option=filter_option,
        job_id=job_id,
        score_buckets=score_buckets
    )

# ---------------------- UPSKILL PAGE ----------------------
@app.route('/upskill')
@nocache
def upskill():
    if 'user_id' not in session or session.get('role') != 'applicant':
        return redirect(url_for("login"))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM upskill_history WHERE user_id = ?", (user_id,))
    upskill_history = cursor.fetchall()
    conn.close()

    return render_template('upskill.html',
                           upskill_history=upskill_history,
                           dream_job=None,
                           skillset_status=None,
                           courses_recommended=None)


# ---------------------- AI-POWERED ANALYZE UPSKILL ----------------------
def get_skills_and_courses(job_title):
    prompt = f"""
    For the job '{job_title}', list the top skills required.
    For each skill, suggest an online course link to learn it.
    Return as a JSON object in this exact format:
    {{
        "Skill Name": "Course Link",
        ...
    }}
    """

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "meta-llama/llama-3-8b-instruct",
        "messages": [
            {"role": "system", "content": "You return only JSON."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0
    }

    try:
        response = requests.post(OPENROUTER_API_URL, headers=headers, json=payload)
        data = response.json()
        ai_text = data["choices"][0]["message"]["content"].strip()

        try:
            return json.loads(ai_text)
        except:
            courses_dict = {}
            for line in ai_text.splitlines():
                if ":" in line:
                    skill, link = line.split(":", 1)
                    courses_dict[skill.strip()] = link.strip()
            return courses_dict

    except Exception as e:
        print("OpenRouter API error:", e)
        return {}

import validators  # make sure to pip install validators
COURSERA_HOME = "https://www.coursera.org/"

@app.route('/analyze_upskill', methods=['POST'])
def analyze_upskill():
    if 'user_id' not in session or session.get('role') != 'applicant':
        return redirect(url_for("login"))

    dream_job = request.form.get('dream_job', '').strip()
    if not dream_job:
        flash("Please enter a dream job!", "error")
        return redirect(url_for('upskill'))

    user_id = session['user_id']

    # 1. Get AI-generated skills & courses
    courses_suggested = get_skills_and_courses(dream_job) or {}
    required_skills = list(courses_suggested.keys())

    # 2. Fetch user's existing skills
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT skills FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    if row and row['skills']:
        user_skills = set(s.strip().lower() for s in row['skills'].split(',') if s.strip())
    else:
        user_skills = set()
    conn.close()

    # 3. Skill check helper
    def has_user_skill(required_skill, user_skills_set):
        req = required_skill.strip().lower()
        if req in user_skills_set:
            return True
        for us in user_skills_set:
            if us and (us in req or req in us):
                return True
        return False

    # 4. Determine skillset status
    skillset_status = {skill: has_user_skill(skill, user_skills) for skill in required_skills}

    # 5. Filter missing skills & recommended courses
    courses_recommended = {
        skill: link for skill, link in courses_suggested.items()
        if not has_user_skill(skill, user_skills)
    }

    # 6. Clean URLs and redirect dead links to Coursera
    def clean_link(link):
        """Return a safe URL. If invalid or dead, return Coursera homepage."""
        if not link or not isinstance(link, str):
            return COURSERA_HOME
        link = link.strip().replace('"', '').replace("'", "").replace("%22", "")
        if link.startswith("https//"):
            link = link.replace("https//", "https://")
        if not link.startswith("http"):
            link = "https://" + link
        # Only try requests if the URL seems valid
        if validators.url(link):
            try:
                resp = requests.head(link, allow_redirects=True, timeout=5)
                if resp.status_code < 400:
                    return link
                resp = requests.get(link, allow_redirects=True, timeout=5)
                if resp.status_code < 400:
                    return link
            except requests.RequestException:
                pass
        # If it fails validation or request, redirect to Coursera
        print(f'Dead link detected: {link}, redirecting to Coursera homepage')
        return COURSERA_HOME

    courses_recommended = {skill: clean_link(link) for skill, link in courses_recommended.items()}

    # 7. Fetch user's upskill history
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM upskill_history WHERE user_id = ?", (user_id,))
    upskill_history = cursor.fetchall()
    conn.close()

    # 8. Render template
    return render_template(
        'upskill.html',
        upskill_history=upskill_history,
        dream_job=dream_job,
        skillset_status=skillset_status,
        courses_recommended=courses_recommended
    )


# ---------------------- SAVE UPSKILL ----------------------
@app.route('/save_upskill', methods=['POST'])
def save_upskill():
    if 'user_id' not in session or session.get('role') != 'applicant':
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    dream_job = data.get('dream_job', '')
    skills_required = data.get('skills_required', [])
    courses = data.get('courses_recommended', {})

    if not dream_job:
        return jsonify({"error": "No dream job provided"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO upskill_history (user_id, job_title, skills_required, courses_recommended)
        VALUES (?, ?, ?, ?)
    """, (session['user_id'], dream_job, ', '.join(skills_required),
          ', '.join([f"{k}:{v}" for k, v in courses.items()])))
    conn.commit()
    conn.close()

    return jsonify({"success": True})

# ---------------------- DELETE UPSKILL ----------------------
@app.route('/delete_upskill/<int:id>', methods=['POST'])
def delete_upskill(id):
    if 'user_id' not in session or session.get('role') != 'applicant':
        return jsonify({"error": "Unauthorized"}), 403

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM upskill_history WHERE id = ? AND user_id = ?", (id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

# ---------------------- RUN APP ----------------------
if __name__ == "__main__":
    app.run(debug=True)
