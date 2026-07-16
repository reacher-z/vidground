"""Tests for deterministic text-only-probe curation."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from vidground.filter import CurationError, Example, TextOnlyProbe, curate_dataset, is_visually_grounded


def example(identifier: str, answer: str = "B") -> Example:
    return Example(id=identifier, question="Which option is correct?", options=("A", "B"), answer=answer)


class FilterTests(unittest.TestCase):
    def test_correct_text_only_answer_is_removed(self) -> None:
        self.assertFalse(is_visually_grounded(example("one"), TextOnlyProbe("one", (" b ",))))

    def test_all_incorrect_text_only_answers_are_retained(self) -> None:
        self.assertTrue(is_visually_grounded(example("one"), TextOnlyProbe("one", ("A", "C"))))

    def test_any_correct_prediction_is_text_only_answerable(self) -> None:
        retained, summary = curate_dataset(
            [example("one"), example("two")],
            [TextOnlyProbe("one", ("A", "B")), TextOnlyProbe("two", ("A",))],
        )
        self.assertEqual([item.id for item in retained], ["two"])
        self.assertEqual(summary.as_dict(), {
            "schema_version": 1,
            "total_examples": 2,
            "retained_visually_grounded": 1,
            "removed_text_only_answerable": 1,
            "total_probe_predictions": 3,
        })

    def test_probe_coverage_must_match_inputs(self) -> None:
        with self.assertRaisesRegex(CurationError, "missing text-only probes"):
            curate_dataset([example("one")], [])
        with self.assertRaisesRegex(CurationError, "no input example"):
            curate_dataset(
                [example("one")],
                [TextOnlyProbe("one", ("A",)), TextOnlyProbe("two", ("A",))],
            )

    def test_duplicate_ids_are_rejected(self) -> None:
        with self.assertRaisesRegex(CurationError, "duplicate probe id"):
            curate_dataset(
                [example("one")],
                [TextOnlyProbe("one", ("A",)), TextOnlyProbe("one", ("B",))],
            )

    def test_cli_writes_filtered_rows_and_audit(self) -> None:
        repository = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            source = temporary / "input.jsonl"
            probes = temporary / "probes.jsonl"
            output = temporary / "filtered.jsonl"
            audit = temporary / "audit.json"
            source.write_text(
                "\n".join(
                    [
                        json.dumps({"id": "one", "question": "q1", "options": ["A", "B"], "answer": "B"}),
                        json.dumps({"id": "two", "question": "q2", "options": ["A", "B"], "answer": "B"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            probes.write_text(
                "\n".join(
                    [
                        json.dumps({"id": "one", "predictions": ["B"]}),
                        json.dumps({"id": "two", "predictions": ["A"]}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            environment = {**os.environ, "PYTHONPATH": str(repository / "src")}
            result = subprocess.run(
                [
                    sys.executable,
                    str(repository / "scripts" / "filter_visually_grounded.py"),
                    "--input",
                    str(source),
                    "--text-only-probes",
                    str(probes),
                    "--output",
                    str(output),
                    "--audit-output",
                    str(audit),
                ],
                check=True,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertIn("retained 1/2", result.stdout)
            self.assertEqual([json.loads(line)["id"] for line in output.read_text().splitlines()], ["two"])
            self.assertEqual(json.loads(audit.read_text())["removed_text_only_answerable"], 1)


if __name__ == "__main__":
    unittest.main()
