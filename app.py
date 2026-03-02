from functools import wraps
import datetime

from flask import Flask, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SECRET_KEY"] = "secret123"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# ---------------- MODELS ---------------- #

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    subject = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(10), nullable=False)
    day = db.Column(db.String(20), nullable=False)


class Timetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    day = db.Column(db.String(20), nullable=False)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    subject = db.Column(db.String(100), nullable=False)


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    content = db.Column(db.String(200), nullable=False)
    important = db.Column(db.Boolean, nullable=False, default=False)
    due_date = db.Column(db.Date, nullable=True)


class Mark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    subject = db.Column(db.String(100), nullable=False)
    test_name = db.Column(db.String(100), nullable=True)
    max_marks = db.Column(db.Integer, nullable=True)
    score = db.Column(db.Integer, nullable=False)


class ImportantDate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    title = db.Column(db.String(150), nullable=False)
    event_date = db.Column(db.Date, nullable=False)


class StudentProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    college_name = db.Column(db.String(180), nullable=False)
    course_name = db.Column(db.String(120), nullable=False)
    current_sem = db.Column(db.String(20), nullable=False)
    tests_count = db.Column(db.Integer, nullable=False, default=0)


class SemesterSubject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_name = db.Column(db.String(120), nullable=False)


class SubjectTestPattern(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject_name = db.Column(db.String(120), nullable=False)
    test_name = db.Column(db.String(100), nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)


with app.app_context():
    db.create_all()

    def ensure_column(table_name: str, column_name: str, ddl: str):
        columns = {
            row[1] for row in db.session.execute(text(f"PRAGMA table_info({table_name})")).all()
        }
        if column_name not in columns:
            db.session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {ddl}"))

    # Backfill schema for existing SQLite DBs without migrations.
    note_columns = {
        row[1] for row in db.session.execute(text("PRAGMA table_info(note)")).all()
    }
    if "important" not in note_columns:
        db.session.execute(
            text("ALTER TABLE note ADD COLUMN important BOOLEAN NOT NULL DEFAULT 0")
        )
    if "due_date" not in note_columns:
        db.session.execute(text("ALTER TABLE note ADD COLUMN due_date DATE"))

    ensure_column("attendance", "user_id", "user_id INTEGER")
    ensure_column("timetable", "user_id", "user_id INTEGER")
    ensure_column("note", "user_id", "user_id INTEGER")
    ensure_column("mark", "user_id", "user_id INTEGER")
    ensure_column("mark", "test_name", "test_name VARCHAR(100)")
    ensure_column("mark", "max_marks", "max_marks INTEGER")
    ensure_column("important_date", "user_id", "user_id INTEGER")

    default_user_id = db.session.execute(text("SELECT id FROM user ORDER BY id LIMIT 1")).scalar()
    if default_user_id:
        db.session.execute(
            text("UPDATE attendance SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_user_id},
        )
        db.session.execute(
            text("UPDATE timetable SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_user_id},
        )
        db.session.execute(
            text("UPDATE note SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_user_id},
        )
        db.session.execute(
            text("UPDATE mark SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_user_id},
        )
        db.session.execute(
            text("UPDATE mark SET test_name = 'General' WHERE test_name IS NULL OR test_name = ''")
        )
        db.session.execute(
            text("UPDATE mark SET max_marks = 100 WHERE max_marks IS NULL OR max_marks <= 0")
        )
        db.session.execute(
            text("UPDATE important_date SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_user_id},
        )
    db.session.commit()


# ---------------- HELPERS ---------------- #

def get_today_name() -> str:
    return datetime.datetime.today().strftime("%A")


def parse_time_24(t: str):
    try:
        return datetime.datetime.strptime(t, "%H:%M")
    except ValueError:
        return datetime.datetime.strptime("00:00", "%H:%M")


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def get_profile(user_id: int):
    return StudentProfile.query.filter_by(user_id=user_id).first()


def is_setup_complete(user_id: int) -> bool:
    profile = get_profile(user_id)
    has_subjects = SemesterSubject.query.filter_by(user_id=user_id).count() > 0
    has_patterns = SubjectTestPattern.query.filter_by(user_id=user_id).count() > 0
    return bool(profile and has_subjects and has_patterns)


def get_subjects_for_user(user_id: int):
    return [
        row.subject_name
        for row in SemesterSubject.query.filter_by(user_id=user_id)
        .order_by(SemesterSubject.subject_name.asc())
        .all()
    ]


def get_test_patterns_for_user(user_id: int):
    rows = SubjectTestPattern.query.filter_by(user_id=user_id).all()
    pattern_map = {}
    for row in rows:
        pattern_map.setdefault(row.subject_name, []).append(
            {"test_name": row.test_name, "max_marks": row.max_marks}
        )
    for subject in pattern_map:
        pattern_map[subject].sort(key=lambda item: item["test_name"].lower())
    return pattern_map


def mark_percentage(mark: Mark) -> float:
    max_marks = mark.max_marks or 100
    return round((mark.score / max_marks) * 100, 2) if max_marks > 0 else 0.0


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not get_current_user():
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_user_context():
    user = get_current_user()
    return {
        "current_user": user,
        "is_authenticated": bool(user),
    }


@app.before_request
def enforce_start_setup():
    user = get_current_user()
    if not user:
        return None

    allowed_endpoints = {
        "start_setup",
        "logout",
        "static",
    }
    if request.endpoint in allowed_endpoints:
        return None

    if not is_setup_complete(user.id):
        return redirect(url_for("start_setup"))
    return None


def compute_attendance_summary(user_id: int):
    effective_statuses = ["Present", "Absent"]
    total = Attendance.query.filter(
        Attendance.user_id == user_id,
        Attendance.status.in_(effective_statuses),
    ).count()
    present = Attendance.query.filter_by(user_id=user_id, status="Present").count()
    attendance_percentage = round((present / total) * 100, 2) if total else 0

    distinct_subjects = (
        db.session.query(Attendance.subject)
        .filter(Attendance.user_id == user_id)
        .distinct()
        .all()
    )
    subject_stats = []

    for (subject_name,) in distinct_subjects:
        subject_total = Attendance.query.filter(
            Attendance.user_id == user_id,
            Attendance.subject == subject_name,
            Attendance.status.in_(effective_statuses),
        ).count()
        subject_present = Attendance.query.filter_by(
            user_id=user_id,
            subject=subject_name,
            status="Present",
        ).count()
        subject_percentage = round((subject_present / subject_total) * 100, 2) if subject_total else 0
        subject_stats.append(
            {
                "subject": subject_name,
                "total": subject_total,
                "present": subject_present,
                "percentage": subject_percentage,
                "status": "Needs Improvement" if subject_percentage < 75 else "On Track",
                "is_low": subject_percentage < 75,
            }
        )

    subject_stats.sort(key=lambda row: row["percentage"])

    return total, present, attendance_percentage, subject_stats


def build_attendance_weekly_chart(user_id: int):
    day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    day_points = []

    for day in day_order:
        day_total = Attendance.query.filter_by(user_id=user_id, day=day).count()
        day_present = Attendance.query.filter_by(user_id=user_id, day=day, status="Present").count()
        day_percentage = round((day_present / day_total) * 100, 2) if day_total else 0
        day_points.append({"label": day[:3], "value": day_percentage})

    return day_points


def build_marks_trend_chart(user_id: int, limit=8):
    recent_marks = Mark.query.filter_by(user_id=user_id).order_by(Mark.id.asc()).all()[-limit:]
    return [
        {
            "label": (m.test_name or "Test")[:7],
            "value": mark_percentage(m),
        }
        for m in recent_marks
    ]


def serialize_marks(marks):
    return [
        {
            "id": m.id,
            "subject": m.subject,
            "test_name": m.test_name or "General",
            "score": m.score,
            "max_marks": m.max_marks or 100,
            "percentage": mark_percentage(m),
        }
        for m in marks
    ]


def parse_date_str(raw_date: str):
    if not raw_date:
        return None
    try:
        return datetime.datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        return None


def redirect_back(default_endpoint="dashboard"):
    return redirect(request.referrer or url_for(default_endpoint))


# ---------------- ROUTES ---------------- #

@app.route("/")
def home():
    user = get_current_user()
    if user:
        if is_setup_complete(user.id):
            return redirect(url_for("dashboard"))
        return redirect(url_for("start_setup"))
    return redirect(url_for("login"))


# ---------------- LOGIN ---------------- #

@app.route("/login", methods=["GET", "POST"])
def login():
    user = get_current_user()
    if user:
        if is_setup_complete(user.id):
            return redirect(url_for("dashboard"))
        return redirect(url_for("start_setup"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        user = User.query.filter_by(username=username).first()

        if user and (check_password_hash(user.password, password) or user.password == password):
            session["user_id"] = user.id
            if is_setup_complete(user.id):
                return redirect(url_for("dashboard"))
            return redirect(url_for("start_setup"))

        return render_template("login.html", error="Invalid credentials. Try again.", success=None)

    return render_template("login.html", error=None, success=None)


@app.route("/register", methods=["POST"])
def register():
    if get_current_user():
        return redirect(url_for("dashboard"))

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()

    if not username or not password:
        return render_template("login.html", error="Username and password are required.", success=None)

    existing = User.query.filter_by(username=username).first()
    if existing:
        return render_template("login.html", error="That username already exists.", success=None)

    hashed_password = generate_password_hash(password)
    new_user = User(username=username, password=hashed_password)
    db.session.add(new_user)
    db.session.commit()

    return render_template("login.html", error=None, success="Registered successfully. You can now log in.")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/start-setup", methods=["GET", "POST"])
@login_required
def start_setup():
    current_user = get_current_user()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        college_name = request.form.get("college_name", "").strip()
        course_name = request.form.get("course_name", "").strip()
        current_sem = request.form.get("current_sem", "").strip()
        subjects = [
            item.strip()
            for item in request.form.getlist("subject[]")
            if item and item.strip()
        ]
        subjects = list(dict.fromkeys(subjects))

        pattern_subjects = request.form.getlist("pattern_subject[]")
        pattern_tests = request.form.getlist("pattern_test_name[]")
        pattern_max_marks = request.form.getlist("pattern_max_marks[]")

        patterns = []
        for idx in range(min(len(pattern_subjects), len(pattern_tests), len(pattern_max_marks))):
            subject = pattern_subjects[idx].strip()
            test_name = pattern_tests[idx].strip()
            try:
                max_marks = int(pattern_max_marks[idx].strip())
            except ValueError:
                max_marks = 0

            if subject and test_name and max_marks > 0:
                patterns.append((subject, test_name, max_marks))

        if full_name and college_name and course_name and current_sem and subjects and patterns:
            tests_count = len({test_name for _, test_name, _ in patterns})
            profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
            if not profile:
                profile = StudentProfile(user_id=current_user.id)
                db.session.add(profile)

            profile.full_name = full_name
            profile.college_name = college_name
            profile.course_name = course_name
            profile.current_sem = current_sem
            profile.tests_count = tests_count

            SemesterSubject.query.filter_by(user_id=current_user.id).delete()
            SubjectTestPattern.query.filter_by(user_id=current_user.id).delete()

            for subject in subjects:
                db.session.add(SemesterSubject(user_id=current_user.id, subject_name=subject))

            for subject, test_name, max_marks in patterns:
                db.session.add(
                    SubjectTestPattern(
                        user_id=current_user.id,
                        subject_name=subject,
                        test_name=test_name,
                        max_marks=max_marks,
                    )
                )

            db.session.commit()
            if request.form.get("next_step") == "timetable":
                return redirect(url_for("timetable"))
            return redirect(url_for("dashboard"))

    profile = get_profile(current_user.id)
    existing_subjects = get_subjects_for_user(current_user.id)
    pattern_map = get_test_patterns_for_user(current_user.id)
    setup_rows = []
    for subject, tests in pattern_map.items():
        for test in tests:
            setup_rows.append(
                {
                    "subject": subject,
                    "test_name": test["test_name"],
                    "max_marks": test["max_marks"],
                }
            )

    return render_template(
        "start_setup.html",
        profile=profile,
        existing_subjects=existing_subjects,
        setup_rows=setup_rows,
        pattern_map=pattern_map,
        active_page="setup",
        page_title="Start Setup",
    )


# ---------------- ATTENDANCE ---------------- #

@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    current_user = get_current_user()
    today = get_today_name()
    today_date = datetime.date.today().strftime("%d %b %Y")
    now_time = datetime.datetime.now().time()

    today_subjects = Timetable.query.filter_by(day=today, user_id=current_user.id).all()
    subject_slots = []
    for row in today_subjects:
        if row.subject.lower() == "break":
            continue
        if parse_time_24(row.end_time).time() > now_time:
            continue
        subject_slots.append(
            {
                "id": row.id,
                "subject": row.subject,
                "time": f"{row.start_time} - {row.end_time}",
            }
        )

    if request.method == "POST":
        for slot in subject_slots:
            status = request.form.get(f"att_{slot['id']}")
            if not status:
                continue

            existing = Attendance.query.filter_by(
                user_id=current_user.id,
                subject=slot["subject"],
                day=today,
            ).first()
            if existing:
                existing.status = status
            else:
                db.session.add(
                    Attendance(
                        user_id=current_user.id,
                        subject=slot["subject"],
                        status=status,
                        day=today,
                    )
                )

        db.session.commit()

        return redirect(url_for("attendance"))

    _, _, _, data = compute_attendance_summary(current_user.id)

    return render_template(
        "attendance.html",
        subject_slots=subject_slots,
        data=data,
        today=today,
        today_date=today_date,
        active_page="attendance",
        page_title="Attendance",
    )


# ---------------- TIMETABLE ---------------- #

@app.route("/timetable", methods=["GET", "POST"])
@login_required
def timetable():
    current_user = get_current_user()
    if request.method == "POST":
        day = request.form.get("day", "").strip()
        start_times = request.form.getlist("start_time[]")
        end_times = request.form.getlist("end_time[]")
        subjects = request.form.getlist("subject[]")

        if day and len(start_times) == len(end_times) == len(subjects):
            for i in range(len(subjects)):
                subject = subjects[i].strip()
                start_time = start_times[i].strip()
                end_time = end_times[i].strip()

                if not subject or not start_time or not end_time:
                    continue

                db.session.add(
                    Timetable(
                        user_id=current_user.id,
                        day=day,
                        start_time=start_time,
                        end_time=end_time,
                        subject=subject,
                    )
                )

            db.session.commit()

        return redirect(url_for("timetable"))

    timetable_data = (
        Timetable.query.filter_by(user_id=current_user.id)
        .order_by(Timetable.start_time.asc())
        .all()
    )
    day_order = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    grouped_by_day = {day: [] for day in day_order}

    for entry in timetable_data:
        grouped_by_day.setdefault(entry.day, []).append(entry)

    timetable_grouped = [
        {"day": day, "slots": grouped_by_day[day]}
        for day in day_order
        if grouped_by_day.get(day)
    ]
    semester_subjects = get_subjects_for_user(current_user.id)

    return render_template(
        "timetable.html",
        timetable=timetable_data,
        timetable_grouped=timetable_grouped,
        semester_subjects=semester_subjects,
        active_page="timetable",
        page_title="Timetable",
    )


# ---------------- DELETE ---------------- #

@app.route("/delete/<int:id>")
@login_required
def delete(id):
    entry = db.session.get(Timetable, id)
    current_user = get_current_user()
    if entry and entry.user_id == current_user.id:
        db.session.delete(entry)
        db.session.commit()

    return redirect(url_for("timetable"))


# ---------------- DASHBOARD ---------------- #

@app.route("/dashboard")
@login_required
def dashboard():
    current_user = get_current_user()
    total, present, attendance_percentage, subject_stats = compute_attendance_summary(current_user.id)

    today = get_today_name()
    today_subjects = Timetable.query.filter_by(day=today, user_id=current_user.id).all()
    today_subjects.sort(key=lambda row: parse_time_24(row.start_time))

    today_schedule = [
        {
            "subject": t.subject,
            "time": f"{t.start_time} - {t.end_time}",
            "is_break": t.subject.lower() == "break",
        }
        for t in today_subjects
    ]

    notes = Note.query.filter_by(user_id=current_user.id).order_by(Note.id.desc()).all()
    notes.sort(
        key=lambda n: (
            0 if n.important else 1,
            n.due_date if n.due_date else datetime.date.max,
            -n.id,
        )
    )
    marks = Mark.query.filter_by(user_id=current_user.id).order_by(Mark.id.desc()).all()
    marks_view = serialize_marks(marks)
    important_dates = (
        ImportantDate.query.filter_by(user_id=current_user.id)
        .order_by(ImportantDate.event_date.asc())
        .all()
    )

    avg = round(sum(item["percentage"] for item in marks_view) / len(marks_view), 2) if marks_view else 0
    best_score = max((item["percentage"] for item in marks_view), default=0)
    mark_count = len(marks)

    syllabus = min(100, round((attendance_percentage * 0.55) + (avg * 0.45), 2))
    streak = Attendance.query.filter_by(user_id=current_user.id, status="Present").count()

    top_risk_subjects = [row for row in subject_stats if row["percentage"] < 75][:3]

    attendance_weekly = build_attendance_weekly_chart(current_user.id)
    marks_trend = build_marks_trend_chart(current_user.id, limit=8)
    today_date = datetime.date.today()
    todays_important_dates = [
        event for event in important_dates if event.event_date == today_date
    ]
    important_dates_data = [
        {"id": event.id, "title": event.title, "date": event.event_date.isoformat()}
        for event in important_dates
    ]

    profile = get_profile(current_user.id)
    user_name = profile.full_name if profile and profile.full_name else current_user.username
    subject_test_map = get_test_patterns_for_user(current_user.id)

    subject_mark_map = {}
    for mark in marks:
        subject_mark_map.setdefault(mark.subject, []).append(mark_percentage(mark))
    subject_att_map = {row["subject"]: row["percentage"] for row in subject_stats}

    syllabus_subjects = sorted(set(subject_mark_map.keys()) | set(subject_att_map.keys()))
    syllabus_sections = []
    for subject in syllabus_subjects:
        avg_mark = (
            round(sum(subject_mark_map[subject]) / len(subject_mark_map[subject]), 2)
            if subject in subject_mark_map
            else 0
        )
        attendance_score = subject_att_map.get(subject, 0)
        progress = round((attendance_score * 0.6) + (avg_mark * 0.4), 2)
        syllabus_sections.append({"subject": subject, "progress": min(100, progress)})

    if not syllabus_sections:
        syllabus_sections = [{"subject": "Overall Plan", "progress": syllabus}]

    return render_template(
        "dashboard.html",
        user_name=user_name,
        attendance_percentage=attendance_percentage,
        attended=present,
        total=total,
        notes=notes,
        marks=marks_view,
        avg=avg,
        best_score=best_score,
        mark_count=mark_count,
        syllabus=syllabus,
        streak=streak,
        today=today,
        today_schedule=today_schedule,
        subject_stats=subject_stats,
        top_risk_subjects=top_risk_subjects,
        attendance_weekly=attendance_weekly,
        marks_trend=marks_trend,
        todays_important_dates=todays_important_dates,
        important_dates=important_dates,
        important_dates_data=important_dates_data,
        syllabus_sections=syllabus_sections,
        subject_test_map=subject_test_map,
        active_page="dashboard",
        page_title="Dashboard",
    )


@app.route("/notes")
@login_required
def notes_page():
    current_user = get_current_user()
    notes = Note.query.filter_by(user_id=current_user.id).order_by(Note.id.desc()).all()
    notes.sort(
        key=lambda n: (
            0 if n.important else 1,
            n.due_date if n.due_date else datetime.date.max,
            -n.id,
        )
    )
    return render_template(
        "notes.html",
        notes=notes,
        active_page="notes",
        page_title="Notes",
    )


@app.route("/important-dates")
@login_required
def important_dates_page():
    current_user = get_current_user()
    important_dates = (
        ImportantDate.query.filter_by(user_id=current_user.id)
        .order_by(ImportantDate.event_date.asc())
        .all()
    )
    important_dates_data = [
        {"id": event.id, "title": event.title, "date": event.event_date.isoformat()}
        for event in important_dates
    ]
    today_date = datetime.date.today()
    todays_important_dates = [
        event for event in important_dates if event.event_date == today_date
    ]
    return render_template(
        "important_dates.html",
        important_dates=important_dates,
        important_dates_data=important_dates_data,
        todays_important_dates=todays_important_dates,
        active_page="important_dates",
        page_title="Important Dates",
    )


@app.route("/marks")
@login_required
def marks_page():
    current_user = get_current_user()
    marks = Mark.query.filter_by(user_id=current_user.id).order_by(Mark.id.desc()).all()
    marks_view = serialize_marks(marks)
    avg = round(sum(item["percentage"] for item in marks_view) / len(marks_view), 2) if marks_view else 0
    best_score = max((item["percentage"] for item in marks_view), default=0)
    subject_test_map = get_test_patterns_for_user(current_user.id)
    return render_template(
        "marks.html",
        marks=marks_view,
        avg=avg,
        best_score=best_score,
        mark_count=len(marks),
        subject_test_map=subject_test_map,
        active_page="marks",
        page_title="Marks",
    )


@app.route("/cgpa-calculator")
@login_required
def cgpa_calculator_page():
    return render_template(
        "cgpa_calculator.html",
        active_page="cgpa_calculator",
        page_title="CGPA Calculator",
    )


@app.route("/syllabus-calculator")
@login_required
def syllabus_calculator_page():
    return render_template(
        "syllabus_calculator.html",
        active_page="syllabus_calculator",
        page_title="Syllabus Calculator",
    )


# ---------------- NOTES ---------------- #

@app.route("/add_note", methods=["POST"])
@login_required
def add_note():
    current_user = get_current_user()
    content = request.form.get("content", "").strip()
    due_date = parse_date_str(request.form.get("due_date", "").strip())
    important = request.form.get("important") == "on"

    if content:
        db.session.add(
            Note(
                user_id=current_user.id,
                content=content[:200],
                important=important,
                due_date=due_date,
            )
        )
        db.session.commit()

    return redirect_back()


@app.route("/delete_note/<int:id>")
@login_required
def delete_note(id):
    current_user = get_current_user()
    note = db.session.get(Note, id)
    if note and note.user_id == current_user.id:
        db.session.delete(note)
        db.session.commit()

    return redirect_back()


@app.route("/toggle_note_important/<int:id>")
@login_required
def toggle_note_important(id):
    current_user = get_current_user()
    note = db.session.get(Note, id)
    if note and note.user_id == current_user.id:
        note.important = not bool(note.important)
        db.session.commit()

    return redirect_back()


@app.route("/add_important_date", methods=["POST"])
@login_required
def add_important_date():
    current_user = get_current_user()
    title = request.form.get("title", "").strip()
    event_date = parse_date_str(request.form.get("event_date", "").strip())

    if title and event_date:
        db.session.add(
            ImportantDate(user_id=current_user.id, title=title[:150], event_date=event_date)
        )
        db.session.commit()

    return redirect_back()


@app.route("/delete_important_date/<int:id>")
@login_required
def delete_important_date(id):
    current_user = get_current_user()
    item = db.session.get(ImportantDate, id)
    if item and item.user_id == current_user.id:
        db.session.delete(item)
        db.session.commit()

    return redirect_back()


# ---------------- MARKS ---------------- #

@app.route("/add_mark", methods=["POST"])
@login_required
def add_mark():
    current_user = get_current_user()
    subject = request.form.get("subject", "").strip()
    test_name = request.form.get("test_name", "").strip()
    score_raw = request.form.get("score", "0").strip()

    try:
        score = int(score_raw)
    except ValueError:
        score = 0

    pattern = None
    if subject and test_name:
        pattern = SubjectTestPattern.query.filter_by(
            user_id=current_user.id,
            subject_name=subject,
            test_name=test_name,
        ).first()

    max_marks = pattern.max_marks if pattern else 100
    safe_test_name = test_name if test_name else "General"
    score = max(0, min(score, max_marks))

    if subject:
        db.session.add(
            Mark(
                user_id=current_user.id,
                subject=subject[:100],
                test_name=safe_test_name[:100],
                max_marks=max_marks,
                score=score,
            )
        )
        db.session.commit()

    return redirect_back()


@app.route("/delete_mark/<int:id>")
@login_required
def delete_mark(id):
    current_user = get_current_user()
    mark = db.session.get(Mark, id)
    if mark and mark.user_id == current_user.id:
        db.session.delete(mark)
        db.session.commit()

    return redirect_back()


# ---------------- RUN ---------------- #

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
