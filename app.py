from datetime import date
from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import os

app = Flask(__name__)

DATABASE = os.path.join(
    app.instance_path, "students.db"
)

os.makedirs(app.instance_path, exist_ok=True)


# Database connection
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    conn = get_db()

    # Attendance table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            attendance_date TEXT NOT NULL,
            status TEXT NOT NULL,
            UNIQUE(student_id, attendance_date),
            FOREIGN KEY(student_id) REFERENCES students(id)
        )
    """)

    # Marks table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            marks INTEGER NOT NULL,
            total INTEGER NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(id)
        )
    """)

    conn.commit()
    conn.close()



# Home page / Dashboard


# Home page / Dashboard with Student Search

@app.route('/')
def index():
    conn = get_db()

    search = request.args.get('search', '').strip()

    if search:
        students = conn.execute("""
            SELECT * FROM students
            WHERE name LIKE ? OR usn LIKE ?
            ORDER BY id DESC
        """, (f'%{search}%', f'%{search}%')).fetchall()
    else:
        students = conn.execute(
            "SELECT * FROM students ORDER BY id DESC"
        ).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    attendance_total = conn.execute(
        "SELECT COUNT(*) FROM attendance"
    ).fetchone()[0]

    average_marks = conn.execute("""
        SELECT ROUND(
            100.0 * SUM(marks) / NULLIF(SUM(total), 0), 1
        )
        FROM marks
    """).fetchone()[0]

    if average_marks is None:
        average_marks = 0

    conn.close()

    return render_template(
        'index.html',
        students=students,
        total=total,
        attendance_total=attendance_total,
        average_marks=average_marks,
        search=search
    )


# Add student
@app.route('/add', methods=['GET', 'POST'])
def add_student():

    if request.method == 'POST':

        name = request.form['name']
        usn = request.form['usn']
        department = request.form['department']
        email = request.form['email']
        year = request.form['year']

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO students
                (name, usn, department, email, year)
                VALUES (?, ?, ?, ?, ?)
            """, (name, usn, department, email, year))

            conn.commit()

        except sqlite3.IntegrityError:
            conn.close()
            return "USN already exists. Please use a unique USN.", 400

        conn.close()

        return redirect(url_for('index'))

    return render_template('add_student.html')


# Edit student
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_student(id):

    conn = get_db()

    student = conn.execute(
        "SELECT * FROM students WHERE id = ?", (id,)
    ).fetchone()

    if student is None:
        conn.close()
        return "Student not found", 404

    if request.method == 'POST':

        conn.execute("""
            UPDATE students
            SET name=?, usn=?, department=?, email=?, year=?
            WHERE id=?
        """, (
            request.form['name'],
            request.form['usn'],
            request.form['department'],
            request.form['email'],
            request.form['year'],
            id
        ))

        conn.commit()
        conn.close()

        return redirect(url_for('index'))

    conn.close()

    return render_template(
        'edit_student.html',
        student=student
    )


# Delete student
@app.route('/delete/<int:id>', methods=['POST'])
def delete_student(id):

    conn = get_db()

    conn.execute(
        "DELETE FROM students WHERE id = ?", (id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for('index'))


# Attendance Management
@app.route('/attendance', methods=['GET', 'POST'])
def attendance():

    conn = get_db()

    if request.method == 'POST':

        student_id = request.form['student_id']
        attendance_date = request.form['attendance_date']
        status = request.form['status']

        if status not in ['Present', 'Absent']:
            conn.close()
            return "Invalid attendance status", 400

        conn.execute("""
            INSERT INTO attendance
            (student_id, attendance_date, status)
            VALUES (?, ?, ?)
            ON CONFLICT(student_id, attendance_date)
            DO UPDATE SET status = excluded.status
        """, (student_id, attendance_date, status))

        conn.commit()
        conn.close()

        return redirect(url_for('attendance'))

    # Get all registered students
    students = conn.execute("""
        SELECT * FROM students ORDER BY name
    """).fetchall()

    # Get attendance history
    records = conn.execute("""
        SELECT attendance.id,
            students.name,
        students.usn,
        attendance.attendance_date,
            attendance.status
        FROM attendance
        JOIN students
        ON students.id = attendance.student_id
        ORDER BY attendance.attendance_date DESC,
                attendance.id DESC
    """).fetchall()

    # Calculate attendance percentage
    summary = conn.execute("""
        SELECT students.name,
            students.usn,
        COUNT(attendance.id) AS total_days,
        SUM(
                CASE WHEN attendance.status = 'Present'
                THEN 1 ELSE 0 END
            ) AS present_days,
            ROUND(
                   100.0 * SUM(
                    CASE WHEN attendance.status = 'Present'
                    THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(attendance.id), 0),
                1
            ) AS percentage
        FROM students
        LEFT JOIN attendance
        ON students.id = attendance.student_id
        GROUP BY students.id
        ORDER BY students.name
    """).fetchall()
        
    conn.close()

    return render_template(
        'attendance.html',
        students=students,
        records=records,
        summary=summary,
        today=date.today().isoformat()
    )

# Marks Management

# Marks Management
@app.route('/marks', methods=['GET', 'POST'])
def marks():

    conn = get_db()

    if request.method == 'POST':

        student_id = request.form['student_id']
        subject = request.form['subject']
        marks_obtained = int(request.form['marks'])
        total = int(request.form['total'])

        if total <= 0 or marks_obtained < 0 or marks_obtained > total:
            conn.close()
            return "Invalid marks entered", 400

        conn.execute("""
            INSERT INTO marks (student_id, subject, marks, total)
            VALUES (?, ?, ?, ?)
        """, (student_id, subject, marks_obtained, total))

        conn.commit()
        conn.close()

        return redirect(url_for('marks'))

    # Get all students for dropdown
    students = conn.execute("""
        SELECT id, name, usn
        FROM students
        ORDER BY name
    """).fetchall()

    # Get marks records
    records = conn.execute("""
        SELECT student_id, subject, marks, total
        FROM marks
        ORDER BY student_id, subject
    """).fetchall()

    # Calculate individual student average
    averages = conn.execute("""
        SELECT students.id,
               students.name,
               students.usn,
               ROUND(
                   100.0 * SUM(marks.marks) /
                   NULLIF(SUM(marks.total), 0), 2
               ) AS average_percentage
        FROM students
        JOIN marks
        ON (
            CAST(students.id AS TEXT) = CAST(marks.student_id AS TEXT)
            OR students.usn = CAST(marks.student_id AS TEXT)
        )
        GROUP BY students.id
        ORDER BY students.name
    """).fetchall()

    conn.close()

    return render_template(
        'marks.html',
        marks=records,
        averages=averages,
        students=students
    )

if __name__ == '__main__':
    create_table()
    app.run(debug=True)
