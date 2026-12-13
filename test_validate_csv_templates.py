import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from validate_csv_templates import validate_archive

REPOSITORY_ROOT = Path(__file__).resolve().parent


class ValidateArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.templates = self.root / "templates"
        self.archive = self.root / "export"
        self.templates.mkdir()
        self.archive.mkdir()
        (self.templates / "sessions.csv").write_text("date,project\n", encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_bundled_templates_and_dashboard_sample_pass(self):
        issues, template_count, file_count = validate_archive(
            REPOSITORY_ROOT / "templates", REPOSITORY_ROOT / "dashboard"
        )
        self.assertEqual([], issues)
        self.assertEqual(6, template_count)
        self.assertEqual(1, file_count)

    def test_matching_export_passes_and_quoted_commas_are_supported(self):
        (self.archive / "sessions.csv").write_text(
            'date,project\n2026-01-01,"research, notes"\n', encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertEqual([], issues)

    def test_uppercase_csv_extension_matches_template(self):
        (self.archive / "sessions.CSV").write_text(
            "date,project\n2026-01-01,example\n", encoding="utf-8"
        )
        issues, template_count, file_count = validate_archive(self.templates, self.archive)
        self.assertEqual([], issues)
        self.assertEqual(1, template_count)
        self.assertEqual(1, file_count)

    def test_export_basename_and_sample_prefix_match_case_insensitively(self):
        for filename in ("SESSIONS.CSV", "SAMPLE_SESSIONS.CSV"):
            with self.subTest(filename=filename):
                for path in self.archive.iterdir():
                    path.unlink()
                (self.archive / filename).write_text(
                    "date,project\n2026-01-01,example\n", encoding="utf-8"
                )
                issues, _, file_count = validate_archive(self.templates, self.archive)
                self.assertEqual([], issues)
                self.assertEqual(1, file_count)

    def test_sample_prefix_maps_to_template_name(self):
        (self.archive / "sample_sessions.csv").write_text(
            "date,project\n2026-01-01,example\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertEqual([], issues)

    def test_mismatched_header_is_reported_without_cell_values(self):
        (self.archive / "sessions.csv").write_text(
            "project,date\nfictional-value,2026-01-01\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertTrue(any("header does not match" in issue for issue in issues))
        self.assertNotIn("fictional-value", " ".join(issues))

    def test_row_with_wrong_column_count_reports_line_number(self):
        (self.archive / "sessions.csv").write_text(
            "date,project\n2026-01-01,example,extra\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertTrue(any("line 2 has 3 columns; expected 2" in issue for issue in issues))

    def test_empty_data_record_with_extra_columns_is_reported(self):
        (self.archive / "sessions.csv").write_text(
            "date,project\n,,\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertIn("sessions.csv: line 2 has 3 columns; expected 2", issues)

    def test_template_rejects_an_empty_csv_record_after_the_header(self):
        (self.templates / "sessions.csv").write_text(
            "date,project\n,,\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertIn("sessions.csv: template should contain a header only", issues)

    def test_duplicate_template_columns_are_reported(self):
        (self.templates / "sessions.csv").write_text("date,Date\n", encoding="utf-8")
        (self.archive / "sessions.csv").write_text("date,Date\n", encoding="utf-8")
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertTrue(any("duplicate column names" in issue for issue in issues))

    def test_unknown_csv_file_is_reported(self):
        (self.archive / "unmapped.csv").write_text("field\nvalue\n", encoding="utf-8")
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertTrue(any("no matching template found" in issue for issue in issues))

    def test_template_symlink_is_rejected_without_reading_target(self):
        external = self.root / "outside-template.csv"
        external.write_text(
            "date,project\nSYNTHETIC_SENTINEL,hidden\n", encoding="utf-8"
        )
        template = self.templates / "sessions.csv"
        template.unlink()
        template.symlink_to(external)

        issues, template_count, _ = validate_archive(self.templates, self.archive)

        self.assertIn("sessions.csv: symbolic links are not allowed", issues)
        self.assertNotIn("SYNTHETIC_SENTINEL", " ".join(issues))
        self.assertEqual(0, template_count)

    def test_archive_root_symlink_is_rejected_without_reading_target(self):
        target = self.root / "real-export"
        target.mkdir()
        (target / "sessions.csv").write_text(
            "date,project\nSYNTHETIC_SENTINEL,hidden\n", encoding="utf-8"
        )
        selected = self.root / "selected-export"
        selected.symlink_to(target, target_is_directory=True)

        issues, template_count, file_count = validate_archive(self.templates, selected)

        self.assertEqual(["archive directory must not be a symbolic link"], issues)
        self.assertEqual((0, 0), (template_count, file_count))
        self.assertNotIn("SYNTHETIC_SENTINEL", " ".join(issues))

    def test_archive_symlink_directory_is_reported_without_reading_target(self):
        (self.archive / "sessions.csv").write_text(
            "date,project\n2026-01-01,example\n", encoding="utf-8"
        )
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "sessions.csv").write_text(
            "wrong,header\nprivate-value,hidden\n", encoding="utf-8"
        )
        (self.archive / "linked").symlink_to(outside, target_is_directory=True)

        issues, _, file_count = validate_archive(self.templates, self.archive)
        self.assertEqual(1, file_count)
        self.assertTrue(any("linked: symbolic links are not allowed" in issue for issue in issues))
        self.assertNotIn("private-value", " ".join(issues))

    def test_archive_symlink_is_reported_without_reading_target(self):
        external = self.root / "outside.csv"
        external.write_text("date,project\nFICTIONAL_SENTINEL,hidden\n", encoding="utf-8")
        (self.archive / "sessions.csv").symlink_to(external)

        issues, _, file_count = validate_archive(self.templates, self.archive)

        self.assertTrue(any("sessions.csv: symbolic links are not allowed" in issue for issue in issues))
        self.assertNotIn("FICTIONAL_SENTINEL", " ".join(issues))
        self.assertEqual(0, file_count)

    def test_utf8_bom_is_accepted(self):
        (self.archive / "sessions.csv").write_text(
            "\ufeffdate,project\n2026-01-01,example\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertEqual([], issues)

    def test_cli_returns_nonzero_and_does_not_print_csv_values(self):
        (self.archive / "sessions.csv").write_text(
            "date,project\n2026-01-01,fictional-value,extra\n", encoding="utf-8"
        )
        result = subprocess.run(
            [
                sys.executable,
                str(REPOSITORY_ROOT / "validate_csv_templates.py"),
                "--templates-dir",
                str(self.templates),
                "--archive-dir",
                str(self.archive),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("line 2 has 3 columns; expected 2", result.stdout)
        self.assertNotIn("fictional-value", result.stdout)

    def test_header_mismatch_counts_unexpected_columns_without_echoing_names(self):
        untrusted_heading = "SYNTHETIC_PRIVATE_HEADING_PROBE"
        (self.archive / "sessions.csv").write_text(
            f"date,{untrusted_heading},notes\n", encoding="utf-8"
        )
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertEqual(1, len(issues))
        self.assertIn("missing 'project'", issues[0])
        self.assertIn("2 unexpected columns", issues[0])
        self.assertNotIn(untrusted_heading, issues[0])
        self.assertNotIn("notes", issues[0])

    def test_header_mismatch_reports_reordered_columns(self):
        (self.archive / "sessions.csv").write_text("project,date\n", encoding="utf-8")
        issues, _, _ = validate_archive(self.templates, self.archive)
        self.assertEqual(1, len(issues))
        self.assertIn("same columns in a different order", issues[0])

    def test_json_report_is_machine_readable_and_omits_cell_values(self):
        import contextlib
        import io
        import json
        from validate_csv_templates import main

        (self.archive / "sessions.csv").write_text(
            "date,project\n2026-01-01,fictional-value,extra\n", encoding="utf-8"
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([
                "--templates-dir", str(self.templates),
                "--archive-dir", str(self.archive),
                "--json",
            ])
        report = json.loads(out.getvalue())
        self.assertEqual(1, code)
        self.assertFalse(report["ok"])
        self.assertEqual(1, report["templates"])
        self.assertEqual(1, report["archive_files"])
        self.assertEqual(1, len(report["issues"]))
        self.assertNotIn("fictional-value", out.getvalue())

    def test_json_report_passes_for_bundled_sample(self):
        import contextlib
        import io
        import json
        from validate_csv_templates import main

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--json"])
        self.assertEqual(0, code)
        self.assertTrue(json.loads(out.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
