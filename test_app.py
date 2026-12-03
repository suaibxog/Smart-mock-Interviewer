import io, os, tempfile, unittest
from app import app


class FlowTest(unittest.TestCase):
    def test_full_interview(self):
        app.config["DATABASE"] = os.path.join(tempfile.mkdtemp(), "t.db")
        c = app.test_client()
        self.assertEqual(c.get("/").status_code, 200)
        self.assertEqual(c.get("/api/history").status_code, 401)
        self.assertEqual(c.post("/api/register", json={"name": "a", "password": "secret1"}).status_code, 200)
        d = c.post("/api/interview", data={"role": "Developer",
                   "resume": (io.BytesIO(b"Python, SQL and Flask"), "cv.txt")}).get_json()
        self.assertEqual(len(d["questions"]), 5)
        self.assertIn("python", d["skills"])
        for i in range(5):
            r = c.post(f"/api/interview/{d['id']}/answer",
                       json={"answer": "um I built a project in python", "seconds": 10}).get_json()
        self.assertTrue(r["done"])
        self.assertEqual(r["result"]["fillers"], 1)
        self.assertEqual(c.get("/api/history").get_json()[0]["answered"], 5)


if __name__ == "__main__":
    unittest.main()
