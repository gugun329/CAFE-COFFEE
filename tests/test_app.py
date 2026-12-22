"""Pengujian keamanan dasar. Jalankan: python -m unittest discover -s tests -v"""
import os, re, sys, tempfile, unittest, pathlib

os.environ.update(SECRET_KEY="test-secret-key", ADMIN_PASSWORD="Adm!n-Test-1", USER_PASSWORD="Us3r-Test-1",
                  DATABASE_PATH=os.path.join(tempfile.mkdtemp(), "t.db"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app as cafe  # noqa: E402


def token(client, path="/login"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def login(client, u, p):
    return client.post("/login", data={"username": u, "password": p, "csrf_token": token(client)})


class T(unittest.TestCase):
    def setUp(self):
        cafe._failed.clear()
        self.c = cafe.app.test_client()

    def test1_login_ok(self):
        r = login(self.c, "admin", "Adm!n-Test-1")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.c.get("/dashboard").status_code, 200)

    def test2_wrong_password(self):
        r = login(self.c, "admin", "salah")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.c.get("/dashboard").status_code, 302)

    def test3_user_denied_admin(self):
        login(self.c, "user", "Us3r-Test-1")
        self.assertEqual(self.c.get("/admin").status_code, 403)
        self.assertIn("ACCESS DENIED", self.c.get("/admin").get_data(as_text=True))
        r = self.c.post("/admin/menu/1/delete", data={"csrf_token": token(self.c, "/dashboard")})
        self.assertEqual(r.status_code, 403)

    def test3b_anonymous_redirected(self):
        self.assertEqual(self.c.get("/admin").status_code, 302)

    def test4_no_hardcoded_secret(self):
        src = (pathlib.Path(cafe.BASE_DIR) / "app.py").read_text()
        for s in ("Adm!n-Test-1", "Us3r-Test-1", "admin123"):
            self.assertNotIn(s, src)
        self.assertIn('os.environ', src)

    def test5_dockerfile_non_root(self):
        df = (pathlib.Path(cafe.BASE_DIR) / "Dockerfile").read_text()
        self.assertRegex(df, r"(?m)^USER app$")

    def test6_admin_crud(self):
        login(self.c, "admin", "Adm!n-Test-1")
        t = token(self.c, "/admin/menu/new")
        r = self.c.post("/admin/menu/new", data=dict(name="Kopi Susu", category="Coffee", price="25000",
                                                     image="latte.svg", csrf_token=t))
        self.assertEqual(r.status_code, 302)
        self.assertIn("Kopi Susu", self.c.get("/admin").get_data(as_text=True))

    def test7_csrf_required(self):
        login(self.c, "admin", "Adm!n-Test-1")
        self.assertEqual(self.c.post("/admin/menu/1/delete").status_code, 400)

    def test8_rate_limit(self):
        for _ in range(5):
            login(self.c, "admin", "x")
        self.assertEqual(login(self.c, "admin", "Adm!n-Test-1").status_code, 429)

    def test9_public_catalog_and_headers(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Matcha Latte", r.get_data(as_text=True))
        self.assertIn("Content-Security-Policy", r.headers)


if __name__ == "__main__":
    unittest.main()
