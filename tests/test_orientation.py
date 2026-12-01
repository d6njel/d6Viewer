import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from PIL import Image, ImageChops

from d6viewer.orientation import combined_op, pil_transpose, jpegtran_args
from make_samples import test_pattern


def apply(im, op):
    t = pil_transpose(op)
    return im if t is None else im.transpose(t)


class OrientationTest(unittest.TestCase):
    def test_all_combinations(self):
        im = test_pattern(6, 4)
        for o in range(1, 9):
            for k in range(4):
                step = apply(im, o)
                for _ in range(k):
                    step = step.transpose(Image.Transpose.ROTATE_270)  # 90 Grad cw
                one = apply(im, combined_op(o, k))
                self.assertEqual(step.size, one.size, (o, k))
                self.assertIsNone(ImageChops.difference(step, one).getbbox(), (o, k))

    def test_invalid_is_identity(self):
        self.assertEqual(combined_op(0, 0), 1)
        self.assertEqual(combined_op(99, 1), 6)

    def test_jpegtran_args(self):
        self.assertEqual(jpegtran_args(6), ["-rotate", "90"])
        self.assertEqual(jpegtran_args(1), [])


if __name__ == "__main__":
    unittest.main()
