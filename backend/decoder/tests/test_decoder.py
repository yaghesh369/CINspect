import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.decoder import decode_line, decode_lines


VALID_CIN = "U12345DL2024PLC123456"


class DecodeLineTests(unittest.TestCase):
    def test_decodes_cin_and_llpin_formats(self):
        cin = decode_line(VALID_CIN)
        llpin = decode_line("ABC-1234")

        self.assertEqual(cin["kind"], "cin")
        self.assertEqual(cin["status"], "valid")
        self.assertEqual(cin["errors"], [])
        self.assertEqual(llpin["kind"], "llpin")
        self.assertEqual(llpin["status"], "valid")
        self.assertEqual(llpin["errors"], [])
        self.assertIn("state", llpin["message"].lower())
        self.assertIn("year", llpin["message"].lower())

    def test_trims_and_uppercases_without_tidied_warning(self):
        result = decode_line("  u12345dl2024plc123456  ")

        self.assertEqual(result["normalized"], VALID_CIN)
        self.assertEqual(result["status"], "valid")
        self.assertNotIn("TIDIED", [item["code"] for item in result["warnings"]])

    def test_l_with_private_or_one_person_type_is_a_warning(self):
        for company_type in ("PTC", "OPC"):
            with self.subTest(company_type=company_type):
                result = decode_line(
                    "L12345DL2024" + company_type + "123456"
                )
                self.assertEqual(result["status"], "warning")
                self.assertEqual(result["errors"], [])
                self.assertIn(
                    "LISTED_WITH_PTC_OR_OPC",
                    [item["code"] for item in result["warnings"]],
                )

    def test_accepts_all_supplied_state_codes_and_company_types(self):
        state_codes = (
            "AN AP AR AS BR CH CT DL DN DD GA GJ HP HR JH JK KA KL LH MH "
            "ML MN MP MZ NL OD OR PB PY RJ SK TG TS TN TR UP UR UT WB PN "
            "TZ DC MR ME UW WR"
        ).split()
        company_types = (
            "PLC PTC OPC GOI SGC NPL FTC FLC ULL ULT GAP GAT"
        ).split()

        for state_code in state_codes:
            with self.subTest(state_code=state_code):
                cin = VALID_CIN[:6] + state_code + VALID_CIN[8:]
                result = decode_line(cin)
                self.assertNotIn(
                    "CIN_STATE_CODE", [item["code"] for item in result["errors"]]
                )

        for company_type in company_types:
            with self.subTest(company_type=company_type):
                cin = "U12345DL2024" + company_type + "123456"
                result = decode_line(cin)
                self.assertNotIn(
                    "CIN_COMPANY_TYPE",
                    [item["code"] for item in result["errors"]],
                )

    def test_reports_all_invalid_cin_segments_and_one_based_spans(self):
        result = decode_line("U12O45ZZ2027XXX12345I")

        self.assertEqual(
            [(item["code"], item["start"], item["end"]) for item in result["errors"]],
            [
                ("CIN_INDUSTRY_CODE", 2, 6),
                ("CIN_STATE_CODE", 7, 8),
                ("CIN_YEAR", 9, 12),
                ("CIN_COMPANY_TYPE", 13, 15),
                ("CIN_REGISTRATION_NUMBER", 16, 21),
            ],
        )
        self.assertIn("0", result["errors"][0]["suggestion"])
        self.assertIn("1", result["errors"][-1]["suggestion"])
        self.assertEqual(result["normalized"], "U12O45ZZ2027XXX12345I")

    def test_numeric_segments_require_ascii_digits(self):
        result = decode_line("U１２３４５DL２０２４PLC１２３４５６")

        self.assertEqual(
            [item["code"] for item in result["errors"]],
            [
                "CIN_INDUSTRY_CODE",
                "CIN_YEAR",
                "CIN_REGISTRATION_NUMBER",
            ],
        )

    def test_reports_cin_length_mismatch_positions(self):
        too_long = decode_line(VALID_CIN + "X")
        too_short = decode_line(VALID_CIN[:-1])

        self.assertEqual(
            (too_long["errors"][0]["code"], too_long["errors"][0]["start"],
             too_long["errors"][0]["end"]),
            ("CIN_LENGTH", 22, 22),
        )
        self.assertEqual(
            (too_short["errors"][0]["code"], too_short["errors"][0]["start"],
             too_short["errors"][0]["end"]),
            ("CIN_LENGTH", None, None),
        )

    def test_checks_year_bounds_in_asia_kolkata(self):
        current_year = datetime.now(ZoneInfo("Asia/Kolkata")).year

        lower = decode_line("U12345DL1850PLC123456")
        current = decode_line(
            "U12345DL" + str(current_year) + "PLC123456"
        )
        future = decode_line(
            "U12345DL" + str(current_year + 1) + "PLC123456"
        )

        self.assertEqual(lower["status"], "valid")
        self.assertEqual(current["status"], "valid")
        self.assertEqual(
            [item["code"] for item in future["errors"]], ["CIN_YEAR"]
        )

    def test_removes_internal_whitespace_and_preserves_original(self):
        original = "U12 345\tDL\u00a02024\u200bPLC123456"
        result = decode_line(original)

        self.assertEqual(result["normalized"], VALID_CIN)
        self.assertEqual(result["original"], original)
        self.assertIn("TIDIED", [item["code"] for item in result["warnings"]])
        self.assertEqual(result["status"], "warning")

    def test_normalizes_llpin_dash_and_adds_missing_hyphen(self):
        for original in ("ABC\u20131234", "ABC\u20141234", "ABC1234"):
            with self.subTest(original=original):
                result = decode_line(original)
                self.assertEqual(result["normalized"], "ABC-1234")
                self.assertEqual(result["original"], original)
                self.assertEqual(
                    [item["code"] for item in result["warnings"]], ["TIDIED"]
                )

    def test_removes_cin_hyphens_only_when_result_is_21_characters(self):
        tidied = decode_line("U-12345-DL-2024-PLC-123456")
        unchanged = decode_line("U12345DL2024PLC123456X-")

        self.assertEqual(tidied["normalized"], VALID_CIN)
        self.assertIn("TIDIED", [item["code"] for item in tidied["warnings"]])
        self.assertEqual(unchanged["normalized"], "U12345DL2024PLC123456X-")
        self.assertNotIn(
            "TIDIED", [item["code"] for item in unchanged["warnings"]]
        )
        self.assertIn("CIN_LENGTH", [item["code"] for item in unchanged["errors"]])

    def test_gstin_and_pan_are_detected_by_shape_even_when_lowercase(self):
        cases = (
            ("22aaaaa1234a1z5", "LOOKS_LIKE_GSTIN"),
            ("abcde1234f", "LOOKS_LIKE_PAN"),
        )

        for original, expected_code in cases:
            with self.subTest(original=original):
                result = decode_line(original)
                self.assertEqual(result["status"], "invalid")
                self.assertEqual(
                    [item["code"] for item in result["errors"]], [expected_code]
                )
                self.assertIsNone(result["errors"][0]["start"])
                self.assertIsNone(result["errors"][0]["end"])
                self.assertIn("not a CIN or LLPIN", result["errors"][0]["message"])

    def test_multiple_identifiers_are_not_merged(self):
        original = VALID_CIN + " ABC-1234"
        result = decode_line(original)

        self.assertEqual(result["status"], "invalid")
        self.assertEqual(
            [item["code"] for item in result["errors"]], ["MULTIPLE_IDENTIFIERS"]
        )
        self.assertEqual(result["normalized"], original)
        self.assertEqual(result["warnings"], [])


class DecodeLinesTests(unittest.TestCase):
    def test_marks_only_later_duplicate_occurrences(self):
        results = decode_lines(
            [VALID_CIN, VALID_CIN.lower(), "U-12345-DL-2024-PLC-123456"]
        )

        self.assertEqual(results[0]["warnings"], [])
        self.assertIn(
            "DUPLICATE", [item["code"] for item in results[1]["warnings"]]
        )
        self.assertIn(
            "DUPLICATE", [item["code"] for item in results[2]["warnings"]]
        )
        self.assertIn(
            "TIDIED", [item["code"] for item in results[2]["warnings"]]
        )


if __name__ == "__main__":
    unittest.main()
