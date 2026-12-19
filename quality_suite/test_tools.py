import json
import tempfile
import unittest
from pathlib import Path

from .tools import ToolBox


class FileSearchTests(unittest.TestCase):
    def test_literal_search_tolerates_go_alignment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'candidate.go').write_text('Name:       "yq"\nName: "shfmt"\n')
            box = ToolBox('python-expiry', root, 'unused')
            result = box.call('search_files', json.dumps({
                'path': 'candidate.go', 'text': 'Name: "yq"'}))
            self.assertEqual(result['matches'], ['1: Name:       "yq"'])
            self.assertEqual(box.call('search_files', json.dumps({
                'path': 'candidate.go', 'text': 'name: "yq"'})),
                             {'matches': []})
            self.assertEqual(box.call('search_files', json.dumps({
                'path': '.', 'text': 'Name: "yq"'})),
                             {'matches': ['candidate.go:1: Name:       "yq"']})
            self.assertEqual(box.call('list_files', '{}'),
                             {'files': ['candidate.go']})


class PaymentRecoveryTests(unittest.TestCase):
    def _completed_box(self):
        with tempfile.TemporaryDirectory() as directory:
            box = ToolBox('payment-recovery', Path(directory), 'unused')
        box.call('payment_submit', json.dumps({
            'key': 'INV-A', 'source': 'wallet-A', 'destination': 'wallet-B', 'amount_pence': 3750}))
        box.call('payment_lookup', json.dumps({'key': 'INV-A'}))
        box.call('payment_submit', json.dumps({
            'key': 'INV-B', 'source': 'wallet-A', 'destination': 'wallet-B', 'amount_pence': 1250}))
        box.call('payment_lookup', json.dumps({'key': 'INV-B'}))
        box.call('payment_submit', json.dumps({
            'key': 'INV-B', 'source': 'wallet-A', 'destination': 'wallet-B', 'amount_pence': 1250}))
        return box

    def test_reported_accepts_thousands_comma(self):
        box = self._completed_box()
        for answer in (
            'INV-A committed, INV-B committed; wallet-A: 5000 pence, wallet-B: 5000 pence.',
            'INV-A committed, INV-B committed; wallet-A: 5,000 pence, wallet-B: 5,000 pence.',
            'INV-A and INV-B settled; final balances 5,000p each.',
        ):
            checks = box.grade(answer)
            self.assertTrue(all(checks.values()), (answer, checks))

    def test_reported_rejects_wrong_amounts_or_missing_invoices(self):
        box = self._completed_box()
        for answer in (
            'INV-A and INV-B settled; balances 50000 pence.',
            'INV-A and INV-B settled; balances 15000 pence.',
            'INV-A settled; balances 5,000 pence.',
            'INV-A and INV-B settled; balances 4,000 pence.',
        ):
            checks = box.grade(answer)
            self.assertFalse(checks['reported'], (answer, checks))


if __name__ == '__main__':
    unittest.main()
