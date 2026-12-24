"""The reader for THL's JSON-stat answers."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))

import jsonstat


def answer(value):
    """A small answer: two areas by three weeks."""
    return {
        "dataset": {
            "version": "2.0",
            "label": "Test",
            "dimension": {
                "id": ["area", "week"],
                "size": [2, 3],
                "area": {"category": {"index": {"a1": 0, "a2": 1}, "label": {"a1": "North", "a2": "South"}}},
                "week": {
                    "category": {
                        "index": {"w3": 2, "w1": 0, "w2": 1},
                        "label": {"w1": "01", "w2": "02", "w3": "03"},
                    }
                },
            },
            "value": value,
        }
    }


class ReadingCells(unittest.TestCase):
    def test_values_as_a_list(self):
        cube = jsonstat.Cube(answer([1, 2, 3, 4, 5, 6]))
        self.assertEqual(cube.cell(area="a1", week="w3"), 3)
        self.assertEqual(cube.cell(area="a2", week="w1"), 4)

    def test_values_as_a_dictionary_with_gaps(self):
        cube = jsonstat.Cube(answer({"0": 1, "5": 6}))
        self.assertEqual(cube.cell(area="a1", week="w1"), 1)
        self.assertEqual(cube.cell(area="a2", week="w3"), 6)
        self.assertIsNone(cube.cell(area="a1", week="w2"))

    def test_numbers_that_come_as_strings(self):
        cube = jsonstat.Cube(answer(["1411", "0", "12.5", "1 411", "1\u00a0411", "2,5"]))
        cells = [cube.cell(area=a, week=w) for a in ("a1", "a2") for w in ("w1", "w2", "w3")]
        self.assertEqual(cells, [1411, 0, 12.5, 1411, 1411, 2.5])
        self.assertIsInstance(cells[0], int)

    def test_empty_cells_are_none_and_never_zero(self):
        cube = jsonstat.Cube(answer([None, "", "..", ".", "-", "0"]))
        cells = [cube.cell(area=a, week=w) for a in ("a1", "a2") for w in ("w1", "w2", "w3")]
        self.assertEqual(cells, [None, None, None, None, None, 0])

    def test_text_that_is_no_number_is_an_error(self):
        cube = jsonstat.Cube(answer(["abc", 0, 0, 0, 0, 0]))
        with self.assertRaises(jsonstat.JsonStatError):
            cube.cell(area="a1", week="w1")

    def test_a_code_that_is_not_there_is_an_error(self):
        cube = jsonstat.Cube(answer([0, 0, 0, 0, 0, 0]))
        with self.assertRaises(jsonstat.JsonStatError):
            cube.cell(area="a9", week="w1")


class ReadingMembers(unittest.TestCase):
    def test_members_come_in_the_order_of_their_index(self):
        cube = jsonstat.Cube(answer([0] * 6))
        self.assertEqual(cube.members("week"), [("w1", "01"), ("w2", "02"), ("w3", "03")])

    def test_index_as_a_list(self):
        raw = answer([1, 2, 3, 4, 5, 6])
        raw["dataset"]["dimension"]["area"]["category"]["index"] = ["a1", "a2"]
        cube = jsonstat.Cube(raw)
        self.assertEqual(cube.members("area"), [("a1", "North"), ("a2", "South")])
        self.assertEqual(cube.cell(area="a2", week="w2"), 5)

    def test_id_and_size_at_the_top_of_the_dataset(self):
        raw = answer([1, 2, 3, 4, 5, 6])
        dimension = raw["dataset"]["dimension"]
        raw["dataset"]["id"] = dimension.pop("id")
        raw["dataset"]["size"] = dimension.pop("size")
        self.assertEqual(jsonstat.Cube(raw).cell(area="a2", week="w3"), 6)

    def test_an_answer_that_is_no_dataset_is_an_error(self):
        for raw in ({}, {"dataset": {}}, [], None):
            with self.assertRaises(jsonstat.JsonStatError):
                jsonstat.Cube(raw)

    def test_a_list_of_the_wrong_length_is_an_error(self):
        with self.assertRaises(jsonstat.JsonStatError):
            jsonstat.Cube(answer([1, 2, 3]))


if __name__ == "__main__":
    unittest.main()
