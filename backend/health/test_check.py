from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient


VALID_CIN = "U12345DL2024PLC123456"


class CheckEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("check")

    def post_text(self, text):
        return self.client.post(self.url, {"text": text}, format="json")

    def test_returns_decoded_results_and_summary_without_database_access(self):
        response = self.post_text(
            VALID_CIN
            + "\n"
            + "L12345DL2024PTC123456"
            + "\n"
            + "not-a-number"
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["line_count"], 3)
        self.assertEqual(
            body["summary"],
            {"total": 3, "valid": 2, "invalid": 1, "warnings": 1},
        )
        self.assertEqual(
            [result["line_number"] for result in body["results"]], [1, 2, 3]
        )
        self.assertEqual(
            [result["status"] for result in body["results"]],
            ["valid", "warning", "invalid"],
        )

    def test_ignores_blank_lines_but_preserves_original_line_numbers(self):
        response = self.post_text(
            "\r\n"
            + VALID_CIN
            + "\r\n \r"
            + "ABC-1234"
            + "\r\n\r\n"
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["line_count"], 4)
        self.assertEqual(
            [result["line_number"] for result in body["results"]], [2, 4]
        )
        self.assertEqual(body["summary"]["total"], 2)

    def test_duplicate_warnings_are_included_in_the_summary(self):
        response = self.post_text(VALID_CIN + "\n" + VALID_CIN)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            body["summary"],
            {"total": 2, "valid": 2, "invalid": 0, "warnings": 1},
        )
        self.assertEqual(
            [result["status"] for result in body["results"]],
            ["valid", "warning"],
        )
        self.assertIn(
            "DUPLICATE",
            [warning["code"] for warning in body["results"][1]["warnings"]],
        )

    def test_empty_or_all_blank_text_returns_zero_counts(self):
        for text in ("", " \t\r\n\n"):
            with self.subTest(text=repr(text)):
                response = self.post_text(text)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json(),
                    {
                        "results": [],
                        "line_count": 0,
                        "summary": {
                            "total": 0,
                            "valid": 0,
                            "invalid": 0,
                            "warnings": 0,
                        },
                    },
                )

    def test_accepts_exactly_5000_lines_and_counts_trailing_newlines_after_trim(self):
        text = "\n".join(["ABC-1234"] * 5000) + "\r\n\r\n"

        response = self.post_text(text)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["line_count"], 5000)
        self.assertEqual(body["summary"]["total"], 5000)
        self.assertEqual(len(body["results"]), 5000)
        self.assertEqual(body["results"][-1]["line_number"], 5000)

    def test_rejects_more_than_5000_lines_without_truncating(self):
        text = "\n".join(["ABC-1234"] * 5001)

        response = self.post_text(text)

        self.assertEqual(response.status_code, 413)
        self.assertEqual(
            response.json(),
            {
                "error": {
                    "code": "TOO_MANY_LINES",
                    "message": "Input exceeds the maximum of 5000 lines.",
                    "limit": 5000,
                    "received": 5001,
                }
            },
        )

    def test_rejects_text_over_one_mebibyte(self):
        text = "x" * (1024 * 1024 + 1)

        response = self.post_text(text)

        self.assertEqual(response.status_code, 413)
        self.assertEqual(
            response.json(),
            {
                "error": {
                    "code": "REQUEST_TOO_LARGE",
                    "message": "Input exceeds the maximum request size.",
                    "limit": 1024 * 1024,
                    "received": 1024 * 1024 + 1,
                }
            },
        )

    def test_missing_or_non_string_text_returns_invalid_request(self):
        invalid_payloads = ({}, {"text": None}, {"text": ["ABC-1234"]})

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(self.url, payload, format="json")

                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.json(),
                    {
                        "error": {
                            "code": "INVALID_REQUEST",
                            "message": "Request body must contain a string field named text.",
                        }
                    },
                )
