from flask import Flask, render_template, request, redirect, session, url_for, flash
import mysql.connector

app = Flask(__name__)
app.secret_key = "secret123"  # session key

# Database Connection
conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="admin123",
    database="college_attendance"
)
cursor = conn.cursor(dictionary=True)

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        # First check in Users (Admin/Teacher)
        cursor.execute("SELECT * FROM Users WHERE username=%s AND password=%s", (username, password))
        user = cursor.fetchone()

        if user:
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash("Login successful!", "success")
            return redirect("/dashboard")

        # Else check in Students
        cursor.execute("SELECT * FROM Students WHERE roll_no=%s AND password=%s", (username, password))
        student = cursor.fetchone()

        if student:
            session["user_id"] = student["student_id"]
            session["username"] = student["name"]
            session["role"] = "Student"
            session["roll_no"] = student["roll_no"]
            flash("Login successful!", "success")
            return redirect("/student_report")

        flash("Invalid credentials!", "danger")
        return redirect("/login")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect("/login")

# ---------------- DASHBOARD FOR ADMIN/TEACHER ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session or session["role"] == "Student":
        return redirect("/login")

    cursor.execute("SELECT * FROM Students")
    students = cursor.fetchall()

    cursor.execute("SELECT * FROM Subjects")
    subjects = cursor.fetchall()

    return render_template("index.html", students=students, subjects=subjects, username=session["username"])

@app.route("/mark_attendance", methods=["POST"])
def mark_attendance():
    if "user_id" not in session or session["role"] == "Student":
        return redirect("/login")

    student_id = request.form["student_id"]
    subject_id = request.form["subject_id"]
    status = request.form["status"]

    cursor.execute(
        "INSERT INTO AttendanceLogs (student_id, subject_id, date, status) VALUES (%s, %s, CURDATE(), %s)",
        (student_id, subject_id, status)
    )
    conn.commit()
    flash("Attendance marked successfully!", "success")
    return redirect("/dashboard")

@app.route("/report")
def report():
    if "user_id" not in session or session["role"] == "Student":
        return redirect("/login")

    cursor.execute("""
        SELECT S.roll_no, S.name, Sub.subject_name,
               SUM(CASE WHEN A.status='Present' THEN 1 ELSE 0 END) AS total_present,
               COUNT(*) AS total_classes,
               ROUND((SUM(CASE WHEN A.status='Present' THEN 1 ELSE 0 END) / COUNT(*)) * 100, 2) AS attendance_percentage
        FROM AttendanceLogs A
        JOIN Students S ON A.student_id = S.student_id
        JOIN Subjects Sub ON A.subject_id = Sub.subject_id
        WHERE MONTH(A.date) = MONTH(CURDATE())   -- ✅ filter for current month
        GROUP BY S.student_id, Sub.subject_id
    """)


    records = cursor.fetchall()
    return render_template("report.html", records=records, username=session["username"])

# ---------------- STUDENT REPORT ----------------
@app.route("/student_report")
def student_report():
    if "user_id" not in session or session["role"] != "Student":
        return redirect("/login")

    student_id = session["user_id"]

    cursor.execute("""
        SELECT Sub.subject_name,
               SUM(CASE WHEN A.status='Present' THEN 1 ELSE 0 END) AS total_present,
               COUNT(*) AS total_classes,
               ROUND((SUM(CASE WHEN A.status='Present' THEN 1 ELSE 0 END) / COUNT(*)) * 100, 2) AS attendance_percentage
        FROM AttendanceLogs A
        JOIN Subjects Sub ON A.subject_id = Sub.subject_id
        WHERE A.student_id = %s
        GROUP BY Sub.subject_name
    """, (student_id,))
    records = cursor.fetchall()

    return render_template("student_report.html", records=records, username=session["username"], roll_no=session["roll_no"])

@app.route("/")
def home():
    return render_template("home.html")   # ✅ Show landing page always


@app.route("/defaulters")
def defaulters():
    if "user_id" not in session or session["role"] == "Student":
        return redirect("/login")

    cursor.execute("""
        SELECT S.roll_no, S.name, Sub.subject_name,
               ROUND((SUM(CASE WHEN A.status='Present' THEN 1 ELSE 0 END) / COUNT(*)) * 100, 2) AS attendance_percentage
        FROM AttendanceLogs A
        JOIN Students S ON A.student_id = S.student_id
        JOIN Subjects Sub ON A.subject_id = Sub.subject_id
        WHERE MONTH(A.date) = MONTH(CURDATE())   -- ✅ only for current month
        GROUP BY S.student_id, Sub.subject_id
        HAVING attendance_percentage < 75
    """)
    records = cursor.fetchall()
    return render_template("defaulters.html", records=records, username=session["username"])


if __name__ == "__main__":
    app.run(debug=True)
