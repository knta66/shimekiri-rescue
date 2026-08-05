import os
import tempfile
import unittest
from datetime import date, timedelta

from app import create_app


class RescueAppTests(unittest.TestCase):
    def setUp(self):
        self.db_file = tempfile.NamedTemporaryFile(delete=False)
        self.db_file.close()
        self.app = create_app({"TESTING": True, "DATABASE": self.db_file.name, "SECRET_KEY": "test"})
        self.client = self.app.test_client()

    def tearDown(self):
        os.unlink(self.db_file.name)

    def add_course(self):
        response = self.client.post("/courses", data={"name": "ソフトウェア工学", "weekday": "1", "period": "2"})
        self.assertEqual(response.status_code, 302)

    def test_dashboard_shows_schedule_and_priority_task(self):
        self.add_course()
        due = (date.today() + timedelta(days=1)).isoformat()
        response = self.client.post("/tasks/new", data={"title": "レポート提出", "due_date": due, "importance": "5", "estimated_hours": "6", "memo": "", "course_id": "1"})
        self.assertEqual(response.status_code, 302)
        page = self.client.get("/")
        self.assertIn("レポート提出".encode(), page.data)
        self.assertIn("ソフトウェア工学".encode(), page.data)
        self.assertIn(b"145 pt", page.data)

    def test_attendance_rate_excludes_excused_and_warns(self):
        self.add_course()
        for day, status in [("2026-04-01", "出席"), ("2026-04-08", "欠席"), ("2026-04-15", "公欠")]:
            self.client.post("/attendance", data={"course_id": "1", "attended_on": day, "status": status})
        page = self.client.get("/")
        self.assertIn(b"50.0%", page.data)
        self.assertIn("要注意".encode(), page.data)

    def test_duplicate_attendance_is_rejected(self):
        self.add_course()
        self.client.post("/attendance", data={"course_id": "1", "attended_on": "2026-04-01", "status": "出席"})
        response = self.client.post("/attendance", data={"course_id": "1", "attended_on": "2026-04-01", "status": "欠席"}, follow_redirects=True)
        self.assertIn("すでに存在します".encode(), response.data)

    def test_invalid_task_is_not_saved(self):
        response = self.client.post("/tasks/new", data={"title": "", "due_date": "bad", "importance": "9", "estimated_hours": "-2", "memo": "", "course_id": ""})
        self.assertEqual(response.status_code, 200)
        self.assertIn("入力してください".encode(), response.data)


if __name__ == "__main__":
    unittest.main()
