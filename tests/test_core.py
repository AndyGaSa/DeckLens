import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

import vision as v
from benchmark import combined
from examples import examples
from sources import EXAMPLES, parse_meta, parse_url


class Tests(unittest.TestCase):
    def test_links(self):
        for url in EXAMPLES:
            self.assertEqual(
                parse_url("https://x.com/" + url + "?s=46")[1], url.split("/")[-1]
            )
        for url in [
            "https://x.com.bad.host/test/status/123456789123",
            "http://localhost",
            "https://x.com/../status/123456789123",
            "file:///etc/passwd",
        ]:
            with self.assertRaises(ValueError):
                parse_url(url)

    def test_merge(self):
        self.assertEqual(
            combined(
                [
                    {"id": "OP18-093", "qty": 2, "excluded": False},
                    {"id": "OP18-093", "qty": 4, "excluded": False},
                    {"id": "OP16-015", "qty": 1, "excluded": True},
                ]
            ),
            {"OP18-093": 6},
        )

    def test_examples(self):
        for d in examples():
            self.assertEqual(sum(d["deck"].values()), 51)
            self.assertEqual(d["deck"][d["leader"]], 1)

    def test_gumgum(self):
        html = '{"region":"West","set":"OP18","id":"12345678-1234-1234-1234-123456789012","leader_id":"OP18-060","decklist":"4xEB02-017;46xOP18-093"}'
        self.assertEqual(len(parse_meta(html + html)), 1)
        self.assertEqual(parse_meta(html.replace("46x", "45x")), [])

    def test_count(self):
        front = np.random.default_rng(42).integers(
            0, 255, (294, 210, 3), dtype=np.uint8
        )
        for n in range(1, 5):
            mat = np.zeros((420, 560, 3), np.uint8)
            for x in range(300 - (n - 1) * 42, 301, 42):
                mat[60:354, x : x + 210] = front
            self.assertEqual(
                v.copies(
                    mat,
                    np.float32([[300, 60], [510, 60], [510, 354], [300, 354]]),
                    "OP16-015",
                ),
                n,
            )

    def test_blank(self):
        with patch("geometry.locate", return_value=[]):
            self.assertEqual(v.analyze(np.zeros((500, 800, 3), "uint8"))["items"], [])

    def test_digit(self):
        for n in range(1, 5):
            a = np.zeros((52, 44), "uint8")
            cv.putText(a, str(n), (9, 40), cv.FONT_HERSHEY_SIMPLEX, 1.3, 255, 3)
            self.assertEqual(v.number(a), n)

    def test_posts_with_multiple_builds(self):
        from app import select_builds
        from sources import EXAMPLES

        data = list(examples())
        self.assertEqual(len({d["scan_key"] for d in data}), len(data))
        self.assertEqual(len({d["id"] for d in data}), len(EXAMPLES))
        a, b = [d for d in data if d["variant"]][:2]
        self.assertEqual(a["id"], b["id"])
        self.assertNotEqual(a["deck"], b["deck"])
        scans = [
            {
                "file": f"{d['id']}-{d['index']}.jpg",
                "items": [
                    {"id": k, "excluded": False, "qty": n} for k, n in d["deck"].items()
                ],
            }
            for d in (a, b)
        ]
        scans.append(
            {
                "file": "results.jpg",
                "items": [{"id": a["leader"], "excluded": False, "qty": 1}],
            }
        )
        result = select_builds({}, scans)
        self.assertEqual(len(result["alternatives"]), 1)
        self.assertCountEqual(
            [combined(r["items"]) for r in (result, *result["alternatives"])],
            [a["deck"], b["deck"]],
        )

    def test_digital_copies(self):
        rng = np.random.default_rng(42)
        image = np.zeros((225, 420, 3), "uint8")
        hits = []
        for i in range(5):
            art = rng.integers(0, 255, (100, 72, 3), dtype=np.uint8)
            x = i * 84
            image[:100, x : x + 72] = art
            if i < 4:
                image[110:210, x : x + 72] = art
            hits.append(
                (8, str(i), np.float32([[x, 0], [x + 72, 0], [x + 72, 100], [x, 100]]))
            )
        self.assertEqual(v.repeated_tiles(image, hits), {0: 2, 1: 2, 2: 2, 3: 2, 4: 1})
        self.assertEqual(v.repeated_tiles(image[:104], hits), {})

    def test_overlaid_columns(self):
        from strips import edge_groups

        rng = np.random.default_rng(7)
        data = np.zeros((220, 200, 3), "uint8")
        points = []
        for i in [3, 2, 4]:
            strip = rng.integers(0, 245, (18, 120, 3), dtype=np.uint8)
            for _ in range(i):
                y = 15 + 22 * len(points)
                data[y : y + 18, 25:145] = strip
                points.append((25, y))
        # One obscured cost symbol, with the rest of the same art still visible.
        points.pop(-2)
        self.assertEqual(list(map(len, edge_groups(data, points))), [3, 2, 4])

    def test_chroma_removes_achromatic_glare(self):
        from glare import chroma

        rng = np.random.default_rng(12)
        art = rng.integers(10, 145, (10, 16, 3))
        glare = rng.integers(0, 90, (10, 16, 1))
        original, washed, blank = chroma(
            np.stack((art, art + glare, glare.repeat(3, axis=2)))
        )
        self.assertGreater(float(original @ washed), 0.999)
        self.assertLess(abs(float(original @ blank)), 0.001)

    def test_displaced_badge(self):
        # A slightly offset art match should use the free-standing quantity
        # marker in its own cell. No additional copies or cells are inferred.
        shape = np.float32([[0, 0], [100, 0], [100, 140], [0, 140]])
        hits = [
            (8, str(i), shape + np.float32([(i % 3) * 110, (i // 3) * 150]))
            for i in range(9)
        ]
        hits[4] = (8, "4", hits[4][2] - np.float32([15, 0]))

        def badge(_im, q):
            return ("black", 3) if np.allclose(q[0], [110, 150]) else ("", 0)

        with (
            patch("vision.badge", side_effect=badge),
            patch("vision.large_badge", return_value=0),
        ):
            res = v.grid(None, hits)
            self.assertEqual(len(res), 9)
            self.assertEqual(res[4][1], "4")
            self.assertTrue(np.allclose(res[4][2][0], [110, 150]))

    def test_column_without_face_needs_a_run_of_icons(self):
        import strips

        rng = np.random.default_rng(72)
        im = np.zeros((300, 940, 3), "uint8")
        icon = rng.integers(0, 255, (16, 16), dtype="uint8")
        anchors = [(x, 165, 0, {}) for x in [100, 280, 640, 820]]
        with patch("strips.icons", return_value=[icon]):
            self.assertFalse(strips.columns(im, anchors, ()))
            for y in range(45, 225, 30):
                im[y : y + 16, 460:476] = icon[:, :, None]
            lines = strips.columns(im, anchors, ())
            self.assertEqual(len(lines), 1)
            self.assertEqual(len(lines[0][0]), 6)
            im[:110] = 0
            self.assertFalse(strips.columns(im, anchors, ()))

    def test_repeat_requires_matching_art_in_another_column(self):
        from strips import same_face

        rng = np.random.default_rng(26)
        im = rng.integers(0, 255, (250, 550, 3), dtype="uint8")
        other = {"key": "known", "matches": 12}
        anchors = [(300, 60, 0, other)]
        self.assertIsNone(same_face(im, (50, 60), anchors, {"known"}))
        im[60:170, 50:175] = im[60:170, 300:425]
        self.assertIsNone(same_face(im, (50, 60), anchors, {"other"}))
        self.assertIsNone(same_face(im, (300, 60), anchors, {"known"}))
        self.assertEqual(
            same_face(im, (50, 60), anchors, {"known"}), dict(other, matches=0)
        )

    def test_projected_row_rejects_single_prizes_and_wrong_colours(self):
        import glare

        image = np.zeros((500, 800, 3), dtype="uint8")

        def quad(x, y):
            return np.array(
                [
                    [x - 40, y - 56],
                    [x + 40, y - 56],
                    [x + 40, y + 56],
                    [x - 40, y + 56],
                ],
                dtype="f",
            )

        layout = [quad(x, y) for y in [100, 250] for x in [100, 230, 360, 490]]
        self.assertTrue(
            any(
                np.allclose(t, [620, 100])
                for t, _, _ in glare.row_ends(layout, 800, 500)
            )
        )
        leader = {"kind": "Leader", "color": "Black"}
        cards = {str(i): {"kind": "Character", "color": "Black"} for i in range(10)}
        cards["0"] = leader
        cards["9"]["color"] = "Yellow"
        active = [
            {
                "id": str(i),
                "qty": 4 if i else 1,
                "quad": (q / [800, 500]).tolist(),
                "die": False,
                "excluded": False,
            }
            for i, q in enumerate(layout)
        ]
        # ROI starts at (512, 0), and its detector sees a twofold zoom.
        target = np.array([620, 100])
        for key, qty, expected in [("8", 1, 0), ("9", 4, 0), ("8", 4, 1)]:
            items = [dict(c) for c in active]
            with (
                patch("glare.catalog", return_value=cards),
                patch("glare.row_ends", return_value=[(target, 80, np.array([80, 0]))]),
                patch("geometry.locate", return_value=[(6, key, quad(108, 100) * 2)]),
                patch(
                    "glare.copies",
                    side_effect=lambda im, q, code, qty=qty, **kw: kw.get(
                        "recheck", qty
                    ),
                ),
            ):
                glare.recover_ends(image, items)
                self.assertEqual(len(items), len(active) + expected)
                if expected:
                    self.assertTrue(items[-1]["review"])

    def test_unread_sheet_needs_an_independent_repeat(self):
        rng = np.random.default_rng(7)
        im = rng.integers(0, 255, (340, 560, 3), dtype="uint8")
        q = np.float32([[0, 0], [72, 0], [72, 100], [0, 100]])
        cells = [q + [15 + 90 * (i % 6), 10 + 110 * (i // 6)] for i in range(7)]
        items = [
            {
                "id": str(i),
                "key": str(i),
                "matches": 8,
                "quad": (a / [560, 340]).tolist(),
                "excluded": False,
            }
            for i, a in enumerate(cells[:5])
        ]
        cards = {
            str(i): {"kind": "Leader" if i == 0 else "Character", "color": "Green"}
            for i in range(6)
        }
        seen = {i: [np.array([50 + i * 90, 60])] * 4 for i in range(5)}
        p = cells[5].mean(0)
        for locations, expected in [
            ([p], 0),
            ([p, seen[1][0]], 0),
            ([p, cells[6].mean(0)], 1),
        ]:
            result = items.copy()
            with (
                patch("vision.catalog", return_value=cards),
                patch("vision.repeated_tiles", side_effect=[seen, {5: locations}]),
                patch("geometry.locate", return_value=[(6, "5", cells[5] * 2)]),
            ):
                v.recover_sheet(im, result)
            self.assertEqual(len(result), len(items) + expected)
            if expected:
                self.assertEqual(result[-1]["qty"], 2)
                self.assertTrue(result[-1]["review"])

    def test_ocr_retry_after_timeout(self):
        import subprocess

        im = np.zeros((180, 160, 3), dtype="uint8")
        q = np.float32([[0, 0], [100, 0], [100, 140], [0, 140]])
        token = b"header\n5\t1\t1\t1\t1\t1\t14\t8\t60\t20\t67\tOP01-001\n"
        failed = subprocess.TimeoutExpired("tesseract", 12)
        with (
            patch("subprocess.check_output", side_effect=[failed, token]) as ocr,
            patch("vision.catalog", return_value={"OP01-001": {}}),
        ):
            self.assertEqual(v.codes(im, [(0, "", q)]), ["OP01-001"])
            self.assertEqual(ocr.call_count, 2)
            self.assertEqual(ocr.call_args.kwargs["env"]["OMP_THREAD_LIMIT"], "1")
        with patch("subprocess.check_output", side_effect=FileNotFoundError):
            self.assertEqual(v.codes(im, [(0, "", q)]), [None])

    def test_empty_space_never_creates_cards(self):
        from glare import probe_gap

        quad = np.float32([[10, 10], [90, 10], [90, 122], [10, 122]])
        im = np.full((180, 420, 3), 160, dtype=np.uint8)
        with patch(
            "glare.art_library", return_value=(["A", "B"], np.ones((2, 480), "f"))
        ):
            self.assertIsNone(probe_gap(im, quad, quad + [245, 0], ("Red",)))

    def test_dice_require_consensus(self):
        with patch("vision.die", side_effect=[0, 3, 3, 0, 0, 0]):
            self.assertEqual(v.recover_die(None, None), 3)
        with patch("vision.die", side_effect=[0, 3, 3, 4, 4, 0]):
            self.assertEqual(v.recover_die(None, None), 0)
        with patch("vision.die", side_effect=[0, 0, 0, 4, 0, 0]):
            self.assertEqual(v.recover_die(None, None), 0)

    def test_recovery_needs_matching_location(self):
        q = np.float32([[0.1, 0.1], [0.2, 0.1], [0.2, 0.25], [0.1, 0.25]])
        dice = [{"die": True, "qty": 4, "excluded": False, "id": k} for k in "BCD"]
        face = {
            "id": "A",
            "quad": q.tolist(),
            "die": False,
            "excluded": False,
            "qty": 1,
            "matches": 10,
        }
        previous = {
            "rotation": 0,
            "items": [
                *dice,
                dict(face, excluded=True, reason="Posible solapamiento"),
                dict(face, qty=4, quad=(q + 0.1).tolist()),
            ],
        }
        for offset, expected in [(0, 4), (0.4, 1)]:
            dest = {
                "rotation": 0,
                "items": [*dice, dict(face, quad=(q + offset).tolist())],
            }
            v.recover_repeated_stack(previous, dest)
            self.assertEqual(dest["items"][-1]["qty"], expected)


if __name__ == "__main__":
    unittest.main()
