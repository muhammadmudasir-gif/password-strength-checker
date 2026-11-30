import contextlib, io, json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pwcheck as pc  # noqa: E402

ORDER = ["Empty", "Very weak", "Weak", "Fair", "Strong", "Very strong"]
def rank(pw): return ORDER.index(pc.check(pw)["label"])


class TestMustBeWeak(unittest.TestCase):
    """Passwords that real attackers crack instantly must never score above 'Weak'."""
    def test_top_common(self):
        for pw in ["password", "123456", "qwerty", "letmein", "iloveyou", "admin", "welcome", "monkey", "dragon"]:
            self.assertLessEqual(rank(pw), 1, pw)

    def test_decorated_common(self):
        for pw in ["Password1!", "P@ssw0rd", "P4ssw0rd!", "Passw0rd123", "Qwerty123!", "Admin@123", "Welcome1", "Sup3rm4n!"]:
            self.assertLessEqual(rank(pw), 1, pw)

    def test_keyboard_and_sequences(self):
        for pw in ["qwertyuiop", "1q2w3e4r", "asdfghjkl", "abcdefgh", "12345678", "zaq12wsx", "abcd1234XYZ", "abc123XYZ789"]:
            self.assertLessEqual(rank(pw), 2, pw)

    def test_repeats(self):
        for pw in ["aaaaaaaaaaaa", "111111111111", "abababababab"]:
            self.assertLessEqual(rank(pw), 2, pw)

    def test_word_plus_year(self):
        for pw in ["Summer2024!", "Mudasir@2004", "iloveyou2005", "Pakistan1947!", "Ali@2003"]:
            self.assertLessEqual(rank(pw), 3, pw)

    def test_leet_famous_example(self):
        self.assertLessEqual(rank("Tr0ub4dor&3"), 2)

    def test_too_short(self):
        for pw in ["a", "ab", "Xk9#", "Qm7$vL"]:
            self.assertLessEqual(rank(pw), 1, pw)


class TestMustBeStrong(unittest.TestCase):
    """Genuinely strong passwords must not be wrongly flagged as weak."""
    def test_random_long(self):
        for pw in ["Xk9#mQ2$vL7!pR4z", "Qm7$vL2#nR9@xK4!", "vN3!qZ8$rT5&wB2#"]:
            self.assertGreaterEqual(rank(pw), 4, pw)

    def test_passphrases(self):
        for pw in ["correct horse battery staple", "purple-elephant-dances-quietly", "horsebatterystaplecorrect"]:
            self.assertGreaterEqual(rank(pw), 4, pw)

    def test_random_words_with_digits_not_overflagged(self):
        r = pc.check("B1ueSk7!Tiger")
        self.assertGreaterEqual(r["score"], 40, r)

    def test_short_random_not_called_strong(self):
        # 8 random chars is decent but not 'Strong'
        self.assertLessEqual(rank("hF8!wQz2"), 3)


class TestMonotonic(unittest.TestCase):
    def test_length_helps(self):
        self.assertGreaterEqual(pc.check("Xk9#mQ2$vL7!pR4z")["score"], pc.check("Xk9#mQ2$")["score"])

    def test_score_bounds_and_types(self):
        for pw in ["", "a", "x" * 500, "é" * 20, "pässwörd", "密码密码密码密码", " " * 10, "\t\n", "a b c d e f g h"]:
            r = pc.check(pw)
            self.assertTrue(0 <= r["score"] <= 100, pw)
            self.assertIn(r["label"], ORDER)
            self.assertIsInstance(r["crack_time"], str)
            self.assertTrue(r["tips"])

    def test_huge_input_fast(self):
        import time
        t = time.time(); pc.check("aB3$" * 5000)
        self.assertLess(time.time() - t, 3)

    def test_non_string_rejected(self):
        for bad in [None, 123, b"x", ["a"]]:
            with self.assertRaises(TypeError):
                pc.check(bad)

    def test_empty(self):
        r = pc.check("")
        self.assertEqual((r["score"], r["label"]), (0, "Empty"))


class TestHelpers(unittest.TestCase):
    def test_pool(self):
        self.assertEqual(pc.pool_size("abc"), 26)
        self.assertEqual(pc.pool_size("aB"), 52)
        self.assertEqual(pc.pool_size("aB1"), 62)
        self.assertEqual(pc.pool_size("aB1!"), 95)

    def test_sequence_and_walk(self):
        self.assertEqual(pc.has_sequence("xxabcdxx"), "abcd")
        self.assertEqual(pc.has_sequence("xx4321xx"), "4321")
        self.assertIsNone(pc.has_sequence("a1c3e5"))
        self.assertEqual(pc.keyboard_walk("xxqwertxx"), "qwer")
        self.assertIsNone(pc.keyboard_walk("hello"))

    def test_format_time(self):
        self.assertEqual(pc.format_time(0.2), "instantly")
        self.assertEqual(pc.format_time(1), "1 second")
        self.assertEqual(pc.format_time(120), "2 minutes")
        self.assertEqual(pc.format_time(1e30), "millennia+")


class TestCLI(unittest.TestCase):
    def run_cli(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = pc.main(argv)
        return code, out.getvalue()

    def test_json(self):
        code, out = self.run_cli(["--password", "password", "--json"])
        d = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(d["label"], "Very weak")

    def test_text(self):
        _, out = self.run_cli(["--password", "Xk9#mQ2$vL7!pR4z"])
        self.assertIn("Very strong", out)


if __name__ == "__main__":
    unittest.main()


class TestDeterminism(unittest.TestCase):
    def test_same_result_across_hash_seeds(self):
        import subprocess
        code = ("import sys,json;sys.path.insert(0,%r);import pwcheck as pc;"
                "print(json.dumps([pc.check(p) for p in ['Password1!','P4ssw0rd!','Sup3rm4n!','B1ueSk7!Tiger']],sort_keys=True))"
                % os.path.join(os.path.dirname(__file__), ".."))
        outs = set()
        for seed in ("1", "2", "3", "4"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            outs.add(subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(len(outs), 1)

    def test_rounds_half_up(self):
        # effective 40.0 bits is exactly 50 points; ensure no banker's-rounding surprises at .5 boundaries
        for pw in ["J7$kd92Lm!x", "s8Wvgj+@uj)"]:
            self.assertEqual(pc.check(pw)["score"], 73)

    def test_overflow_safe_on_huge_input(self):
        r = pc.check("aB3$" * 5000)
        self.assertEqual(r["length"], 20000)
        self.assertEqual(r["crack_time"], "millennia+")
