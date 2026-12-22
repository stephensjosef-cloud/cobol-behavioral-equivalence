import copy
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from reconcile.__main__ import main
from reconcile.demo import CONTRACT, demo_files
from reconcile.engine import compare, fixed
from reconcile.layout import Invalid, contract
from reconcile.report import render


class Comparison(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        demo_files(self.root)
        self.raw = CONTRACT.read_bytes()
        self.left = self.root / "legacy.dat"
        self.right = self.root / "repaired.dat"
        self.before = self.root / "candidate.dat"

    def check(self, right=None, strict=False):
        self.events = io.BytesIO()
        result = compare(self.raw, self.left, right or self.right, self.events, strict)
        self.assertEqual(result["findings_sha256"], hashlib.sha256(self.events.getvalue()).hexdigest())
        return result

    def test_offsetting_errors(self):
        result = self.check(self.before)
        self.assertEqual(result["decision"], "REVIEW")
        self.assertEqual(result["numeric"]["amount"], dict(
            legacy="1200.00", candidate="1200.00", net="0.00", absolute="250.00"))
        self.assertEqual(result["changed_by_field"]["amount"], 2)
        self.assertEqual([e["legacy_record"] for e in result["examples"]], [2, 4])

    def test_fixed_point_and_signs(self):
        self.assertEqual(fixed(-1, 2), "-0.01")
        self.assertEqual(fixed(0, 0), "0")
        self.assertEqual(fixed(10**34 + 1, 5), "1" + "0"*29 + ".00001")
        field = contract(self.raw)[0]["amount"]
        for sign in "cfdb10":
            row = bytes(9) + bytes.fromhex("000000001" + sign)
            if sign in "cfd":
                self.assertEqual(field.read(row), -1 if sign == "d" else 1)
            else:
                with self.assertRaises(ValueError):
                    field.read(row)

    def test_binary_and_padding(self):
        field = contract(self.raw)[0]["days"]
        self.assertEqual(field.read(bytes(14) + b"\xff\xf6"), -10)
        spec = json.loads(self.raw)
        spec["legacy"]["fields"][3]["digits"] = 8
        amount = contract(json.dumps(spec).encode())[0]["amount"]
        with self.assertRaises(ValueError):
            amount.read(bytes(9) + bytes.fromhex("100000000c"))

    def test_match_and_strict_mode(self):
        result = self.check()
        self.assertEqual(result["decision"], "MATCH")
        self.assertFalse(result["same_bytes"])
        self.assertEqual(self.check(strict=True)["decision"], "REVIEW")
        spec = json.loads(self.raw)
        spec["candidate"] = spec["legacy"]
        self.raw = json.dumps(spec).encode()
        self.right.write_bytes(self.left.read_bytes())
        self.assertEqual(self.check(strict=True)["decision"], "MATCH")

    def test_order_is_independent_of_amounts(self):
        data = self.right.read_bytes()
        self.right.write_bytes(data[25:] + data[:25])
        result = self.check()
        self.assertEqual(result["counts"]["shifted"], 4)
        self.assertEqual(result["counts"]["changed"], 0)
        self.assertEqual(result["decision"], "REVIEW")

    def test_missing_and_extra_do_not_pollute_paired_deltas(self):
        data = self.right.read_bytes()
        self.right.write_bytes(b"999999" + data[6:])
        result = self.check()
        self.assertEqual(result["counts"], dict(paired=3, extra=1, missing=1, changed=0, shifted=0))
        self.assertEqual(result["numeric"]["amount"]["absolute"], "0.00")
        self.assertEqual(result["decision"], "REVIEW")

    def test_dropped_record(self):
        self.right.write_bytes(self.right.read_bytes()[25:])
        result = self.check()
        self.assertEqual(result["counts"]["missing"], 1)
        self.assertEqual(result["numeric"]["amount"]["candidate"], "350.00")
        self.assertEqual(result["numeric"]["amount"]["net"], "0.00")

    def test_non_numeric_change(self):
        self.right.write_bytes(self.right.read_bytes()[:-1] + b"I")
        self.assertEqual(self.check()["changed_by_field"]["status"], 1)

    def test_invalid_extracts_block_decision(self):
        for path in self.left, self.right:
            data = path.read_bytes()
            for bad in (b"", data[:-1], data + data):
                path.write_bytes(bad)
                with self.assertRaises(Invalid):
                    self.check()
            path.write_bytes(data)
        with self.assertRaises(Invalid):
            self.check(self.left)

    def test_invalid_decimals_encoding_and_key(self):
        data = self.right.read_bytes()
        for start, value in [(8, b"   1.0e+003"), (8, b"      12.34"[:-1] + b" "),
                             (19, b"-0010"), (0, b"      "), (24, b"\xff")]:
            self.right.write_bytes(data[:start] + value + data[start+len(value):])
            with self.assertRaises(Invalid):
                self.check()
        self.right.write_bytes(data)
        data = self.left.read_bytes()
        for position, byte in [(9, 0xab), (13, 0x01)]:
            self.left.write_bytes(data[:position] + bytes([byte]) + data[position+1:])
            with self.assertRaises(Invalid):
                self.check()

    def test_reject_ambiguous_layouts(self):
        good = json.loads(self.raw)
        for change in ({"key": []}, {"version": True}, {"key": ["absent"]},
                       {"key": ["branch", "branch"]}, {"typo": 1}):
            with self.assertRaises(Invalid):
                contract(json.dumps({**good, **change}).encode())
        for change in ({"scale": 3}, {"width": True}, {"name": "account"},
                       {"type": "money"}, {"offset": 2}, {"digits": 4}):
            bad = copy.deepcopy(good)
            bad["legacy"]["fields"][3].update(change)
            with self.assertRaises(Invalid):
                contract(json.dumps(bad).encode())
        for raw in (self.raw.replace(b'"version"', b'"version":1,"version"'), b"[]", b"\xff"):
            with self.assertRaises(Invalid):
                contract(raw)

    def test_reports_contain_no_raw_keys_paths_or_row_values(self):
        result = self.check(self.before)
        output = render(result) + json.dumps(result) + self.events.getvalue().decode()
        for token in ("000401", "000402", "175.50", "300.50", str(self.root), "<script", "https://"):
            self.assertNotIn(token, output)
        self.assertEqual(result, self.check(self.before))

    def test_examples_are_capped_but_findings_are_complete(self):
        old, new = self.left.read_bytes()[:16], self.right.read_bytes()[:25]
        self.left.write_bytes(b"".join(f"{i:02d}".encode("cp037") + old[2:] for i in range(15)))
        self.right.write_bytes(b"".join(new[:6] + f"{i:02d}".encode() + new[8:-1] + b"X"
                                        for i in range(15)))
        result = self.check()
        self.assertEqual(len(result["examples"]), 8)
        self.assertEqual(len(self.events.getvalue().splitlines()), 15)

    def test_cli_exit_codes_and_incomplete_run(self):
        def cli(extract, folder):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                return main(["compare", str(CONTRACT), str(self.left), str(extract),
                             "--out", str(self.root / folder)])
        self.assertEqual(cli(self.right, "ok"), 0)
        self.assertEqual(cli(self.before, "review"), 1)
        self.assertEqual(cli(self.before, "ok"), 2)
        self.assertEqual(json.loads((self.root / "ok/report.json").read_bytes())["decision"], "MATCH")
        self.right.write_bytes(b"")
        self.assertEqual(cli(self.right, "bad"), 2)
        self.assertTrue((self.root / "bad/INCOMPLETE").is_file())
        self.assertFalse((self.root / "bad/report.json").exists())

    def test_identical_omissions_need_external_count(self):
        self.left.write_bytes(self.left.read_bytes()[:-16])
        self.right.write_bytes(self.right.read_bytes()[:-25])
        self.assertEqual(self.check()["decision"], "MATCH")
        result = compare(self.raw, self.left, self.right, io.BytesIO(), expected=4)
        self.assertEqual(result["decision"], "REVIEW")
        self.assertEqual(result["reasons"], ["legacy_count", "candidate_count"])
        with self.assertRaises(Invalid):
            compare(self.raw, self.left, self.right, io.BytesIO(), expected=-1)

    def test_replay_detects_modified_evidence(self):
        def replay(folder, prior=None):
            args = ["compare", str(CONTRACT), str(self.left), str(self.before),
                    "--expect-rows", "4", "--out", str(self.root / folder)]
            if prior:
                args += ["--verify-against", str(self.root / prior)]
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                return main(args)
        self.assertEqual(replay("prior"), 1)
        self.assertEqual(replay("repeat", "prior"), 1)
        (self.root / "prior/findings.jsonl").write_text("changed")
        self.assertEqual(replay("different", "prior"), 2)
        self.assertTrue((self.root / "different/INCOMPLETE").exists())
