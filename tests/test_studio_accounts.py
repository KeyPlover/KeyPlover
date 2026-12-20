"""Studio keeps a single identity for all case variants of a valid account."""

import unittest

from lab.access import account_name


class StudioAccountNames(unittest.TestCase):
    def test_existing_account_and_mixed_case_share_one_identity(self):
        for name in ("studio_9", "Studio_9", "STUDIO_9", "  StUdio_9  "):
            self.assertEqual(account_name(name), "studio_9")

    def test_invalid_inputs_are_not_converted_to_existing_users(self):
        for name in (None, 42, "a b", "Key", "a-lab"):
            self.assertEqual(account_name(name), name)
