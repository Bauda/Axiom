import unittest

from eval.capacity import upper


class Bounds(unittest.TestCase):
    def test_examples_are_not_independent(self):
        old = [1, 1]
        variants = [[1, 1], [2, 3]]
        self.assertEqual(
            upper(old, variants, [1, 3]), dict(whole=0, agreement=0, directed=0, pointwise=1)
        )
        self.assertEqual(
            upper(old, [[1, 1], [2, 0]], [1, 0]),
            dict(whole=0, agreement=0, directed=1, pointwise=1),
        )
        self.assertEqual(
            upper(old, [[1, 2], [0, 1]], [0, 2]),
            dict(whole=0, agreement=1, directed=1, pointwise=1),
        )
        self.assertEqual(
            upper(old, variants, [2, 3]), dict(whole=1, agreement=1, directed=1, pointwise=1)
        )

    def test_no_proposals_or_shared_wrong(self):
        none = dict(whole=0, agreement=0, directed=0, pointwise=0)
        self.assertEqual(upper([1], [], [2]), none)
        self.assertEqual(upper([1], [[2], [2]], [1]), none)
        self.assertEqual(upper([1], [[1], [2]], [3]), none)
        with self.assertRaises(ValueError):
            upper([1], [[1, 2]], [1])
