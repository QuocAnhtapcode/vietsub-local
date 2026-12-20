"""Which files the page may load."""

import re
import unittest

import helpers  # noqa: F401

import server


class ServerTests(unittest.TestCase):
    def test_everything_the_page_asks_for_is_served(self):
        page = server.STATIC["index.html"].read_text(encoding="utf-8")
        wanted = set(re.findall(r'(?:src|href)="([\w./-]+)"', page))
        for name in [n for n in wanted if n.endswith(".css")]:
            wanted |= set(re.findall(r"url\(([\w./-]+)\)", server.STATIC[name].read_text("utf-8")))
        self.assertIn("seat.svg", wanted)
        self.assertEqual(wanted - set(server.STATIC), set())

    def test_nothing_else_in_the_folder_is_served(self):
        self.assertNotIn("fonts/archivo-license.txt", server.STATIC)
        self.assertTrue(all(".." not in name for name in server.STATIC))


if __name__ == "__main__":
    unittest.main()
