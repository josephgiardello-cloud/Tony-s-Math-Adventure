from fractions import Fraction
import unittest

from manipulatives import (
    BaseTenBoard,
    BaseTenSpec,
    FractionStrip,
    FractionStripBoard,
    FractionStripSpec,
)
from representations import (
    AxisTransform,
    BaseTenRepresentation,
    CartesianGraph,
    FractionStripRepresentation,
    GridConstruction,
    GridTransform,
    NumberAxis,
    PixelRect,
    clock_hands,
    number_axis_labels,
)


class ExactAxisTests(unittest.TestCase):
    def test_clock_hands_move_between_hours_and_wrap_at_twelve(self):
        short, long = clock_hands(3, 0, 100, (0, 0))
        self.assertAlmostEqual(short[0], 48)
        self.assertAlmostEqual(short[1], 0)
        self.assertAlmostEqual(long[0], 0)
        self.assertAlmostEqual(long[1], -78)
        short, long = clock_hands(12, 30, 100, (0, 0))
        self.assertGreater(short[0], 0)
        self.assertLess(short[1], 0)
        self.assertAlmostEqual(long[0], 0)
        self.assertAlmostEqual(long[1], 78)

    def test_axis_mapping_round_trips_rational_values_and_supports_reversed_pixels(self):
        axis = AxisTransform.from_values(0, 1, 120, 720)
        self.assertEqual(axis.to_pixel(Fraction(1, 3)), 320)
        self.assertEqual(axis.to_value(320), Fraction(1, 3))

        reversed_axis = AxisTransform.from_values(-1, 1, 500, 100)
        self.assertEqual(reversed_axis.to_pixel(Fraction(1, 2)), 200)
        self.assertEqual(reversed_axis.to_value(200), Fraction(1, 2))

    def test_number_axis_snaps_exactly_and_clamps_outside_the_screen(self):
        axis = NumberAxis.horizontal(0, 1, Fraction(1, 4), 0, 100)
        self.assertEqual(axis.value_at(Fraction(25, 2)), Fraction(0))
        self.assertEqual(axis.value_at(Fraction(75, 2)), Fraction(1, 2))
        self.assertEqual(axis.value_at(-50), Fraction(0))
        self.assertEqual(axis.value_at(150), Fraction(1))
        self.assertEqual(axis.pixel_at(Fraction(3, 4)), 75)
        with self.assertRaises(ValueError):
            NumberAxis.horizontal(0, 1, Fraction(2, 3), 0, 100)

    def test_long_number_line_uses_readable_labels_without_changing_tick_positions(self):
        self.assertEqual(number_axis_labels(0, 100), tuple(range(0, 101, 10)))
        self.assertEqual(number_axis_labels(0, 12), tuple(range(13)))
        labels = number_axis_labels(-11, 100)
        self.assertEqual((labels[0], labels[-1]), (-11, 100))
        self.assertNotIn(-10, labels)
        axis = NumberAxis.horizontal(0, 100, 1, 0, 1100)
        for value in (0, 72, 80, 84, 90, 100):
            self.assertEqual(axis.value_at(axis.pixel_at(value)), value)


class GraphAndGridTests(unittest.TestCase):
    def test_cartesian_graph_uses_uniform_exact_scale_and_clamps_coordinates(self):
        graph = CartesianGraph((-3, 3, -2, 2), PixelRect(10, 20, 620, 400))
        self.assertEqual(graph.scale, Fraction(100))
        self.assertEqual(graph.plot, PixelRect(20, 20, 600, 400))
        self.assertEqual(graph.to_screen((0, 0)), (320, 220))
        self.assertEqual(graph.to_math((320, 220)), (0, 0))
        self.assertEqual(graph.to_math((-500, 900)), (-3, -2))

    def test_grid_transform_maps_cells_without_float_rounding_or_out_of_range_hits(self):
        transform = GridTransform.from_cell_size((10, 20), 3, 2, Fraction(15, 2), 10)
        self.assertEqual(transform.cell_at((Fraction(49, 4), 29)), (0, 0))
        self.assertEqual(transform.cell_at((Fraction(55, 2), 39)), (2, 1))
        self.assertIsNone(transform.cell_at((Fraction(65, 2), 25)))
        self.assertEqual(transform.cell_rect((1, 1)), PixelRect(18, 30, 8, 10))

        fitted = GridTransform.fit(PixelRect(0, 0, 100, 80), 3, 2)
        self.assertEqual((fitted.cell_width, fitted.cell_height), (Fraction(33), Fraction(33)))
        self.assertEqual(fitted.bounds, PixelRect(1, 7, 99, 66))

    def test_grid_construction_adapts_mutable_cells_and_checks_bounds(self):
        cells: dict[tuple[int, int], int] = {}
        grid = GridConstruction(3, 2, cells)
        grid.place((2, 1), 4)
        self.assertEqual(grid.color_at((2, 1)), 4)
        self.assertEqual(cells, {(2, 1): 4})
        grid.clear((2, 1))
        self.assertFalse(cells)
        with self.assertRaises(ValueError):
            grid.place((3, 1), 1)


class BoardAdapterTests(unittest.TestCase):
    def test_base_ten_adapter_reads_existing_board_without_changing_its_math(self):
        board = BaseTenBoard(BaseTenSpec(tens=1, ones=3, maximum=19))
        representation = BaseTenRepresentation(board)
        self.assertEqual(representation.units, (10, 1))
        self.assertEqual(representation.total, 13)
        self.assertEqual(representation.block_value(10), 10)
        board.add(1)
        self.assertEqual(representation.count(10), 1)
        self.assertEqual(representation.total, 14)
        self.assertTrue(representation.capabilities.exact_values)
        self.assertFalse(representation.capabilities.partitionable)

    def test_fraction_adapter_tracks_board_updates_and_maps_strip_partitions(self):
        board = FractionStripBoard(FractionStripSpec(
            FractionStrip(1, 2), FractionStrip(0, 4), (2, 4, 8)))
        representation = FractionStripRepresentation(board)
        board.repartition(0, 4)
        self.assertEqual(representation.strip(0), FractionStrip(2, 4))
        self.assertEqual(representation.partition_pixel(0, 1, 100, 200), 125)
        self.assertEqual(representation.partition_index(0, Fraction(1125, 10), 100, 200), 1)
        self.assertTrue(representation.capabilities.partitionable)


if __name__ == "__main__":
    unittest.main()
