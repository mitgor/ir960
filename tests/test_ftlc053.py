"""Small trace fixtures for the RTEMS startup comparison."""

import unittest
from experiments.ftlc053.rtems import cache


class CacheTrace(unittest.TestCase):
    def test_instruction_lru(self):
        # The three starting lines map to the same set. Touching the
        # first twice makes the second the next victim.
        ips = [0x10000, 0x12000, 0x10004, 0x14000, 0x10008, 0x12000]
        result = cache("\n".join(f"ip {ip:08x}" for ip in ips))
        self.assertEqual(result, dict(imiss=4, dmiss_rd=0, dmiss_wr=0))

    def test_no_write_allocation_and_word_validity(self):
        trace = """mem s 00000100 4
mem l 00000100 1
mem l 00000101 1
mem s 00000104 4
mem l 00000104 4
mem l 00001104 4
mem l 00000100 1"""
        self.assertEqual(cache(trace), dict(imiss=0, dmiss_rd=4, dmiss_wr=1))

    def test_multiregister_and_unaligned(self):
        trace = """mem l 0000000c 16
mem l 0000000e 4
mem s 00000020 16"""
        self.assertEqual(cache(trace), dict(imiss=0, dmiss_rd=4, dmiss_wr=4))
