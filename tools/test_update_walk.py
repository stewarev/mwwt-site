import json
import pathlib
import shutil
import tempfile
import unittest

import update_walk as u

WALK = {"date": "2026-12-13", "time": "13:00", "trail": "Mill Run Trail",
        "address": "200 Sheffield St, Cambridge, ON", "meet": "Meet in the parking lot",
        "directions": "https://maps.google.com/?q=Mill+Run+Trail", "afterName": "", "afterAddress": ""}


class UpdateWalk(unittest.TestCase):
    def with_(self, **kw):
        return dict(WALK, **kw)

    def test_dates_and_times(self):
        for date, want in (("2027-01-01", "Friday<br />January 1st, 2027"), ("2027-01-02", "January 2nd"),
                           ("2027-01-03", "January 3rd"), ("2027-01-11", "January 11th"),
                           ("2027-01-12", "January 12th"), ("2027-01-23", "January 23rd")):
            self.assertIn(want, u.render(u.clean(self.with_(date=date)))["details"])
        for time, want in (("00:05", "12:05 AM"), ("12:00", "12:00 PM"), ("09:30", "9:30 AM"), ("19:00", "7:00 PM")):
            self.assertIn(">%s<" % want, u.render(u.clean(self.with_(time=time)))["details"])

    def test_rejects_bad_input(self):
        for bad in ({"date": "2026-02-30"}, {"date": "Dec 13"}, {"time": "1pm"}, {"time": "25:00"},
                    {"trail": " "}, {"trail": "x" * 61}, {"trail": 5}, {"afterAddress": "1 King St"},
                    {"directions": "javascript:alert(1)"}, {"directions": "https://evil.example/maps"},
                    {"directions": "https://maps.google.com.evil.example/"},
                    {"directions": 'https://maps.google.com/"onclick="x'}):
            with self.assertRaises(ValueError, msg=str(bad)):
                u.clean(self.with_(**bad))

    def test_escapes_markup(self):
        out = u.render(u.clean(self.with_(trail="<script>x</script>", afterName='"A" & <b>')))
        joined = "".join(out.values())
        self.assertNotIn("<script>", joined)
        self.assertNotIn("<b>", joined)

    def test_directions_fallback(self):
        out = u.render(u.clean(self.with_(directions="")))["directions"]
        self.assertIn("https://maps.google.com/?q=Mill+Run+Trail+200+Sheffield+St", out)

    def test_round_trip_touches_only_the_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            shutil.copy(u.ROOT / "index.html", root)
            src = root / "in.json"

            def run(walk):
                src.write_text(json.dumps(walk))
                u.main(src, root)
                return (root / "index.html").read_text(encoding="utf-8")

            first = run(WALK)
            second = run(self.with_(trail="Iron Horse Trail", afterName="Rural Roots Brewery"))
            self.assertIn("Join us at <strong>Rural Roots Brewery</strong>", second)
            self.assertEqual(run(WALK), first)
            hand = first.replace("1:00 PM", "2:00 PM")
            (root / "index.html").write_text(hand, encoding="utf-8")
            self.assertEqual(run(WALK), hand)


if __name__ == "__main__":
    unittest.main()
