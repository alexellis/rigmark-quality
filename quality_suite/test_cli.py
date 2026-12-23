import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from . import cli


def tool_response(name, arguments, usage):
    return {'model': 'test', 'usage': usage, 'choices': [{
        'finish_reason': 'tool_calls',
        'message': {'role': 'assistant', 'content': None, 'tool_calls': [
            {'id': 'call', 'type': 'function',
             'function': {'name': name, 'arguments': json.dumps(arguments)}}]}}]}


class OutputCapTests(unittest.TestCase):
    CAP = 100

    def run_ticket_task(self, usage):
        responses = [
            tool_response('ticket_search', {'tenant': 'acorn', 'title': 'Export stuck'},
                          {'completion_tokens': 10}),
            tool_response('ticket_update', {'id': 'AC-17', 'priority': 'high'}, usage),
            {'model': 'test', 'usage': {'completion_tokens': 5}, 'choices': [{
                'finish_reason': 'stop',
                'message': {'role': 'assistant', 'content': 'AC-17 is now high.'}}]}]
        with (tempfile.TemporaryDirectory() as directory,
              mock.patch.object(cli, 'completion', side_effect=responses),
              mock.patch.object(cli.runtime, 'image_id', return_value='test')):
            return cli.run_task('ticket-routing', 'test', Path(directory), None, 'unused',
                                'http://unused/v1', 'none', 0, 60, None, 'default', self.CAP)

    def test_response_over_the_cap_is_recorded_but_not_applied(self):
        result = self.run_ticket_task({'completion_tokens': self.CAP + 1})
        self.assertEqual(result['failure'], 'server exceeded output token cap')
        self.assertEqual([c['name'] for c in result['calls']], ['ticket_search'])
        self.assertEqual(result['events'][-1]['usage'], {'completion_tokens': self.CAP + 1})
        self.assertFalse(result['checks']['target'])
        self.assertFalse(result['artefact_passed'])
        self.assertFalse(result['conversation_finished'])

    def test_response_at_the_cap_or_without_usage_is_applied(self):
        for usage in ({'completion_tokens': self.CAP}, {}, None):
            with self.subTest(usage=usage):
                result = self.run_ticket_task(usage)
                self.assertIsNone(result['failure'])
                self.assertTrue(result['passed'], result['checks'])


if __name__ == '__main__':
    unittest.main()
