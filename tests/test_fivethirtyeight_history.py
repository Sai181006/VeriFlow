"""Independent public before/after schema history and persisted migration checks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluation.migration_study import compare_actual_after
from evaluation.real_history.fivethirtyeight_index.verify_history import verify
from veriflow.evolution import compile_evolution
from veriflow.evolution_parser import parse_evolution
from veriflow.migration import replay_migration, run_migration
from veriflow.parser import parse
from veriflow.semantics import analyze


ROOT = Path(__file__).resolve().parents[1] / "evaluation" / "real_history" / "fivethirtyeight_index"


def _program(variant: str):
    checked = analyze(parse((ROOT / f"{variant}.vfl").read_text(encoding="utf-8")))
    evolution = compile_evolution(parse_evolution(
        (ROOT / "evolution.vfl").read_text(encoding="utf-8")))
    return checked, evolution


class FiveThirtyEightHistoryTests(unittest.TestCase):
    def test_pinned_publisher_blobs_and_exact_row_mapping(self):
        self.assertEqual(verify(), {"paired_rows": 203,
                                    "nonempty_dropped_values": 16,
                                    "empty_dropped_values": 187})

    def test_all_strategies_against_actual_after_and_source_free_replay(self):
        expected = {
            ("preserved", "sparse"): (203, 0, 0, 0),
            ("preserved", "guard-only"): (203, 0, 0, 0),
            ("preserved", "full-row"): (0, 203, 0, 609),
            ("recovered", "sparse"): (0, 203, 0, 203),
            ("recovered", "guard-only"): (0, 0, 203, 0),
            ("recovered", "full-row"): (0, 203, 0, 609),
        }
        for (variant, strategy), counts in expected.items():
            with self.subTest(variant=variant, strategy=strategy):
                checked, evolution = _program(variant)
                with TemporaryDirectory() as folder:
                    bundle = Path(folder) / "bundle"
                    result = run_migration(checked, evolution, ROOT / f"{variant}.vfl",
                                           bundle, input_path=ROOT / "before.csv",
                                           strategy=strategy)
                    self.assertEqual((result.admitted, result.recovered,
                                      result.rejected, result.retained_cells), counts)
                    self.assertEqual(result.observation_mismatches, 0)
                    actual = compare_actual_after(bundle, ROOT / "after.csv",
                                                  ("dataset_url", "article_url"))
                    self.assertEqual(actual["actual_after_mismatches"], 0)
                    self.assertEqual(actual["actual_after_rows_checked"],
                                     203 - result.rejected)
                    # The original CSV path is not passed to replay.
                    self.assertEqual(len(replay_migration(bundle)), 203 - result.rejected)

    def test_replay_refuses_a_modified_retained_value(self):
        checked, evolution = _program("recovered")
        with TemporaryDirectory() as folder:
            bundle = Path(folder) / "bundle"
            run_migration(checked, evolution, ROOT / "recovered.vfl", bundle,
                          input_path=ROOT / "before.csv", strategy="sparse")
            path = bundle / "sidecar.jsonl"
            lines = path.read_text(encoding="utf-8").splitlines()
            first = json.loads(lines[0])
            first["fields"]["live"] = "tampered"
            lines[0] = json.dumps(first)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                replay_migration(bundle)


if __name__ == "__main__":
    unittest.main()
