"""Regression tests for the FTLC 0.5.8 compiler port."""

import hashlib
import unittest

from experiments.ftlc058.review import numbered, reviewed_digest


class PortTests(unittest.TestCase):
    def test_ssa_renaming(self):
        left = "%12:i32 = Add %90, %90"
        self.assertEqual(numbered(left), numbered("%2:i32 = Add %7, %7"))
        self.assertNotEqual(numbered(left), numbered("%2:i32 = Add %7, %8"))
        self.assertNotEqual(numbered(left), numbered("%2:i32 = Sub %7, %7"))
        digest = hashlib.sha256(left.encode()).hexdigest()
        self.assertEqual(reviewed_digest("R_RenderSegLoop", left, digest), digest)
        with self.assertRaises(ValueError):
            reviewed_digest("R_RenderSegLoop", "%2:i32 = Add %7, %7", digest)
