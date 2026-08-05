import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for


WEEKDAYS = [(0, "月"), (1, "火"), (2, "水"), (3, "木"), (4, "金"), (5, "土")]
ATTENDANCE_STATUSES = ["出席", "遅刻", "早退", "欠席", "公欠"]


def create_app(test_config=None):
    app = Flask(__name__)
    default_db = os.environ.get("DATABASE_PATH", str(Path(app.instance_path) / "shimekiri_rescue.db"))
    app.config.from_mapping(SECRET_KEY=os.environ.get("SECRET_KEY", "development-key"), DATABASE=default_db)
    if test_config:
        app.config.update(test_config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def init_db():
        db = get_db()
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 5),
                period INTEGER NOT NULL CHECK (period BETWEEN 1 AND 8)
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                due_date TEXT NOT NULL,
                importance INTEGER NOT NULL CHECK (importance BETWEEN 1 AND 5),
                estimated_hours REAL NOT NULL CHECK (estimated_hours >= 0),
                memo TEXT NOT NULL DEFAULT '',
                course_id INTEGER,
                completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS attendance_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL,
                attended_on TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('出席', '遅刻', '早退', '欠席', '公欠')),
                UNIQUE(course_id, attended_on),
                FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
            );
            """
        )
        db.commit()

    with app.app_context():
        init_db()

    def priority_for(task):
        days = (datetime.strptime(task["due_date"], "%Y-%m-%d").date() - date.today()).days
        if days < 0:
            deadline_points, deadline_reason = 100, "期限切れ"
        elif days <= 1:
            deadline_points, deadline_reason = 80, "締切が目前"
        elif days <= 3:
            deadline_points, deadline_reason = 60, "締切まで3日以内"
        elif days <= 7:
            deadline_points, deadline_reason = 40, "締切まで1週間以内"
        elif days <= 14:
            deadline_points, deadline_reason = 20, "締切まで2週間以内"
        else:
            deadline_points, deadline_reason = 5, "締切まで余裕あり"
        hours = task["estimated_hours"]
        hour_points = 5 if hours <= 2 else 10 if hours <= 5 else 15
        reasons = [deadline_reason]
        if task["importance"] >= 4:
            reasons.append("重要度が高い")
        if hours >= 6:
            reasons.append("作業時間が長い")
        return {
            "score": deadline_points + task["importance"] * 10 + hour_points,
            "reasons": "・".join(reasons),
            "days_remaining": days,
        }

    def enrich_tasks(tasks):
        result = []
        for task in tasks:
            item = dict(task)
            item.update(priority_for(task))
            result.append(item)
        return sorted(result, key=lambda item: (-item["score"], item["due_date"], item["id"]))

    def get_courses():
        return get_db().execute("SELECT * FROM courses ORDER BY weekday, period, name").fetchall()

    def get_task_or_404(task_id):
        task = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if task is None:
            abort(404)
        return task

    def get_course_or_404(course_id):
        course = get_db().execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
        if course is None:
            abort(404)
        return course

    def task_values_from_form():
        values = {
            "title": request.form.get("title", "").strip(),
            "due_date": request.form.get("due_date", ""),
            "importance": request.form.get("importance", ""),
            "estimated_hours": request.form.get("estimated_hours", ""),
            "memo": request.form.get("memo", "").strip(),
            "course_id": request.form.get("course_id", "") or None,
        }
        errors = []
        if not values["title"]:
            errors.append("課題名を入力してください。")
        try:
            datetime.strptime(values["due_date"], "%Y-%m-%d")
        except ValueError:
            errors.append("締切日を正しく入力してください。")
        try:
            values["importance"] = int(values["importance"])
            if not 1 <= values["importance"] <= 5:
                raise ValueError
        except ValueError:
            errors.append("重要度は1から5で指定してください。")
        try:
            values["estimated_hours"] = float(values["estimated_hours"])
            if values["estimated_hours"] < 0:
                raise ValueError
        except ValueError:
            errors.append("見積時間は0以上の数値で指定してください。")
        if values["course_id"]:
            try:
                values["course_id"] = int(values["course_id"])
                get_course_or_404(values["course_id"])
            except ValueError:
                errors.append("関連授業を正しく選択してください。")
        return values, errors

    @app.route("/")
    def dashboard():
        db = get_db()
        open_tasks = enrich_tasks(db.execute("""
            SELECT tasks.*, courses.name AS course_name FROM tasks
            LEFT JOIN courses ON tasks.course_id = courses.id WHERE completed = 0
        """).fetchall())
        overdue = [task for task in open_tasks if task["days_remaining"] < 0]
        urgent = [task for task in open_tasks if 0 <= task["days_remaining"] <= 3]
        courses = get_courses()
        schedule = {(course["weekday"], course["period"]): course for course in courses}
        stats = []
        for course in courses:
            records = db.execute("SELECT status FROM attendance_records WHERE course_id = ?", (course["id"],)).fetchall()
            counts = {status: 0 for status in ATTENDANCE_STATUSES}
            for record in records:
                counts[record["status"]] += 1
            denominator = len(records) - counts["公欠"]
            numerator = counts["出席"] + 0.5 * (counts["遅刻"] + counts["早退"])
            rate = None if denominator == 0 else round(numerator / denominator * 100, 1)
            pending = db.execute("SELECT COUNT(*) FROM tasks WHERE course_id = ? AND completed = 0", (course["id"],)).fetchone()[0]
            stats.append({"course": course, "counts": counts, "rate": rate, "warning": rate is not None and rate < 70, "pending": pending})
        return render_template("dashboard.html", tasks=open_tasks, recommended=open_tasks[:3], overdue=overdue, urgent=urgent, schedule=schedule, stats=stats, weekdays=WEEKDAYS, periods=range(1, 7))

    @app.route("/tasks")
    def tasks():
        rows = get_db().execute("""SELECT tasks.*, courses.name AS course_name FROM tasks LEFT JOIN courses ON tasks.course_id = courses.id""").fetchall()
        open_tasks = enrich_tasks([row for row in rows if not row["completed"]])
        completed = sorted([dict(row) for row in rows if row["completed"]], key=lambda row: row["due_date"])
        return render_template("tasks.html", tasks=open_tasks, completed=completed)

    @app.route("/tasks/new", methods=["GET", "POST"])
    def task_new():
        if request.method == "POST":
            values, errors = task_values_from_form()
            if not errors:
                db = get_db()
                db.execute("INSERT INTO tasks (title, due_date, importance, estimated_hours, memo, course_id) VALUES (?, ?, ?, ?, ?, ?)", tuple(values.values()))
                db.commit()
                flash("課題を登録しました。", "success")
                return redirect(url_for("tasks"))
            for error in errors:
                flash(error, "error")
            return render_template("task_form.html", task=values, courses=get_courses(), page_title="課題を追加")
        return render_template("task_form.html", task={"importance": 3, "estimated_hours": 1, "due_date": date.today().isoformat()}, courses=get_courses(), page_title="課題を追加")

    @app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
    def task_edit(task_id):
        task = get_task_or_404(task_id)
        if request.method == "POST":
            values, errors = task_values_from_form()
            if not errors:
                get_db().execute("""UPDATE tasks SET title=?, due_date=?, importance=?, estimated_hours=?, memo=?, course_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?""", (*values.values(), task_id))
                get_db().commit()
                flash("課題を更新しました。", "success")
                return redirect(url_for("tasks"))
            for error in errors:
                flash(error, "error")
            values["id"] = task_id
            return render_template("task_form.html", task=values, courses=get_courses(), page_title="課題を編集")
        return render_template("task_form.html", task=task, courses=get_courses(), page_title="課題を編集")

    @app.post("/tasks/<int:task_id>/toggle")
    def task_toggle(task_id):
        task = get_task_or_404(task_id)
        get_db().execute("UPDATE tasks SET completed=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (0 if task["completed"] else 1, task_id))
        get_db().commit()
        flash("課題の状態を更新しました。", "success")
        return redirect(request.referrer or url_for("tasks"))

    @app.post("/tasks/<int:task_id>/delete")
    def task_delete(task_id):
        get_task_or_404(task_id)
        get_db().execute("DELETE FROM tasks WHERE id=?", (task_id,))
        get_db().commit()
        flash("課題を削除しました。", "success")
        return redirect(url_for("tasks"))

    @app.route("/courses", methods=["GET", "POST"])
    def courses():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            try:
                weekday, period = int(request.form.get("weekday", "")), int(request.form.get("period", ""))
                if weekday not in range(6) or period not in range(1, 9): raise ValueError
            except ValueError:
                flash("曜日と時限を正しく選択してください。", "error")
            else:
                if not name:
                    flash("授業名を入力してください。", "error")
                else:
                    get_db().execute("INSERT INTO courses (name, weekday, period) VALUES (?, ?, ?)", (name, weekday, period))
                    get_db().commit()
                    flash("授業を登録しました。", "success")
                    return redirect(url_for("courses"))
        return render_template("courses.html", courses=get_courses(), weekdays=WEEKDAYS)

    @app.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
    def course_edit(course_id):
        course = get_course_or_404(course_id)
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            try:
                weekday, period = int(request.form.get("weekday", "")), int(request.form.get("period", ""))
                if not name or weekday not in range(6) or period not in range(1, 9):
                    raise ValueError
            except ValueError:
                flash("授業名、曜日、時限を正しく入力してください。", "error")
            else:
                get_db().execute("UPDATE courses SET name=?, weekday=?, period=? WHERE id=?", (name, weekday, period, course_id))
                get_db().commit()
                flash("授業を更新しました。", "success")
                return redirect(url_for("courses"))
        return render_template("course_form.html", course=course, weekdays=WEEKDAYS)

    @app.post("/courses/<int:course_id>/delete")
    def course_delete(course_id):
        get_course_or_404(course_id)
        get_db().execute("DELETE FROM courses WHERE id=?", (course_id,))
        get_db().commit()
        flash("授業を削除しました。関連する出席記録も削除されました。", "success")
        return redirect(url_for("courses"))

    @app.route("/attendance", methods=["GET", "POST"])
    def attendance():
        if request.method == "POST":
            try:
                course_id = int(request.form.get("course_id", ""))
                get_course_or_404(course_id)
                attended_on = datetime.strptime(request.form.get("attended_on", ""), "%Y-%m-%d").date().isoformat()
                status = request.form.get("status", "")
                if status not in ATTENDANCE_STATUSES: raise ValueError
                get_db().execute("INSERT INTO attendance_records (course_id, attended_on, status) VALUES (?, ?, ?)", (course_id, attended_on, status))
                get_db().commit()
                flash("出席記録を登録しました。", "success")
                return redirect(url_for("attendance"))
            except sqlite3.IntegrityError:
                flash("同じ授業・日付の出席記録はすでに存在します。", "error")
            except ValueError:
                flash("授業、日付、出席状態を正しく入力してください。", "error")
        records = get_db().execute("""SELECT attendance_records.*, courses.name AS course_name FROM attendance_records JOIN courses ON courses.id=attendance_records.course_id ORDER BY attended_on DESC, course_name""").fetchall()
        return render_template("attendance.html", records=records, courses=get_courses(), statuses=ATTENDANCE_STATUSES, today=date.today().isoformat())

    @app.post("/attendance/<int:record_id>/delete")
    def attendance_delete(record_id):
        db = get_db()
        if db.execute("SELECT id FROM attendance_records WHERE id=?", (record_id,)).fetchone() is None: abort(404)
        db.execute("DELETE FROM attendance_records WHERE id=?", (record_id,))
        db.commit()
        flash("出席記録を削除しました。", "success")
        return redirect(url_for("attendance"))

    @app.route("/attendance/<int:record_id>/edit", methods=["GET", "POST"])
    def attendance_edit(record_id):
        db = get_db()
        record = db.execute("SELECT * FROM attendance_records WHERE id=?", (record_id,)).fetchone()
        if record is None:
            abort(404)
        if request.method == "POST":
            try:
                course_id = int(request.form.get("course_id", ""))
                get_course_or_404(course_id)
                attended_on = datetime.strptime(request.form.get("attended_on", ""), "%Y-%m-%d").date().isoformat()
                status = request.form.get("status", "")
                if status not in ATTENDANCE_STATUSES:
                    raise ValueError
                db.execute("UPDATE attendance_records SET course_id=?, attended_on=?, status=? WHERE id=?", (course_id, attended_on, status, record_id))
                db.commit()
                flash("出席記録を更新しました。", "success")
                return redirect(url_for("attendance"))
            except sqlite3.IntegrityError:
                flash("同じ授業・日付の出席記録はすでに存在します。", "error")
            except ValueError:
                flash("授業、日付、出席状態を正しく入力してください。", "error")
        return render_template("attendance_form.html", record=record, courses=get_courses(), statuses=ATTENDANCE_STATUSES)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
