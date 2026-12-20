# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest

from sonicprobe.libs.ai import Exhausted, InvalidAnswer, Router, Unavailable
from sonicprobe.libs.ai_providers import Rejected, provider


class Routing(unittest.TestCase):
    def test_order_is_explicit_and_frozen(self):
        adapters = {'local': lambda value, timeout: value}
        self.assertRaises(Exhausted, Router(adapters).run, 'test')
        for order in ('local', ['missing'], ['local', 'local'], ['local\n']):
            self.assertRaises(ValueError, Router, adapters, order)
        for timeout in (True, 0, -1, float('nan'), float('inf')):
            self.assertRaises(ValueError, Router, adapters, timeout=timeout)
        chain = Router(adapters, ['local'])
        adapters.clear()
        self.assertEqual(chain.run('test').value, 'test')

    def test_pause_recovery_and_isolation(self):
        now = [10]

        def primary(value, timeout):
            if now[0] < 15:
                raise Unavailable()
            return value

        def build():
            return Router({'a': primary, 'b': lambda p, t: p}, ['a', 'b'],
                          pause=5, clock=lambda: now[0])

        first = build()
        self.assertEqual(first.run(1).attempted, ('a', 'b'))
        self.assertEqual(first.run(2).attempted, ('b',))
        self.assertEqual(build().run(2).attempted, ('a', 'b'))
        now[0] += 5
        self.assertEqual(first.run(3).source, 'a')

    def test_explicit_validation_and_total_budget(self):
        def validate(value):
            if value != 'ok':
                raise InvalidAnswer()
            return 1

        router = Router({'one': lambda p, t: p, 'two': lambda p, t: 'ok'}, ['one', 'two'])
        self.assertEqual(router.run('bad', validate).value, 1)
        self.assertEqual(router.run('ok', validate).source, 'one')
        now = [0]

        def slow(value, timeout):
            self.assertEqual(timeout, 2)
            now[0] += 3
            return value

        limited = Router({'one': slow, 'two': self.fail}, ['one', 'two'], clock=lambda: now[0])
        self.assertRaises(Exhausted, limited.run, 1, budget=2)

    def test_protocols_without_network(self):
        for name, response in (
                ('openai', dict(status='completed', output=[dict(type='message', content=[
                    dict(type='output_text', text='ok')])])),
                ('anthropic', dict(stop_reason='end_turn', content=[dict(type='text', text='ok')])),
                ('gemini', dict(candidates=[dict(finishReason='STOP', content=dict(
                    parts=[dict(thought=True, text='skip'), dict(text='ok')]))]))):
            def transport(url, headers, body, timeout):
                self.assertNotIn('dummy', url)
                self.assertNotIn(b'dummy', body)
                self.assertTrue(any('dummy' in h for h in headers))
                self.assertEqual(timeout, 3)
                return 200, json.dumps(response).encode('ascii')

            invoke = provider(name, 'example', lambda: 'dummy', transport=transport)
            self.assertEqual(invoke('test', 3), 'ok')

    def test_ogg_and_validation(self):
        def transcribe(url, headers, body, timeout):
            self.assertIn(b'audio/ogg', body)
            return 200, b'{"text":"ok"}'

        invoke = provider('openai', 'model', lambda: 'dummy', True, transcribe)
        self.assertEqual(invoke(b'OggSdata', 5), 'ok')
        self.assertRaises(ValueError, invoke, b'bad', 5)
        self.assertRaises(ValueError, provider, 'anthropic', 'model', str, True)
        self.assertRaises(ValueError, provider, 'gemini', '../path', str)
        self.assertRaises(Rejected, provider('openai', 'model', lambda: 'x\ny'), 'test', 1)

    def test_only_transient_errors_forward_input(self):
        for status in (401, 302, 400, 200, 429, 503):
            first = provider('gemini', 'test', lambda: 'dummy',
                             transport=lambda *a: (status, b'private body'))
            chain = Router({'a': first, 'b': lambda p, t: p}, ['a', 'b'])
            if status in (429, 503):
                self.assertEqual(chain.run('test').source, 'b')
            else:
                with self.assertRaises(Rejected) as error:
                    chain.run('test')
                self.assertNotIn('private', str(error.exception))

    def test_custom_local_adapter_and_structured_result(self):
        class Local(object):
            def complete(self, prompt, context):
                return {'answer': prompt, 'usage': len(context)}

        def call(payload, timeout):
            return Local().complete(*payload)

        router = Router({'local': call, 'remote': self.fail}, ['local'])
        result = router.run(('example', ['event']))
        self.assertEqual(result.value, {'answer': 'example', 'usage': 1})
        self.assertEqual(result.attempted, ('local',))

    def test_refusal_never_retries(self):
        def refusal(url, headers, body, timeout):
            return 200, b'{"status":"completed","output":[{"type":"message","content":[{"type":"refusal"}]}]}'

        first = provider('openai', 'test', lambda: 'dummy', transport=refusal)
        self.assertRaises(Rejected, Router({'a': first, 'b': self.fail}, ['a', 'b']).run, 'test')

    def test_output_budget_mapping_and_default(self):
        from sonicprobe.libs.ai import Unavailable

        def capture(url, headers, body, timeout):
            bodies.append(json.loads(body.decode('utf-8')))
            return 503, b''

        for limit in (2048, 8192):
            options = {} if limit == 2048 else {'max_output_tokens': limit}
            bodies = []
            for name in ('openai', 'anthropic', 'gemini'):
                invoke = provider(name, 'test', lambda: 'dummy', False, capture, **options)
                self.assertRaises(Unavailable, invoke, 'test', 2)
            invoke = provider('gemini', 'test', lambda: 'dummy', True, capture, **options)
            self.assertRaises(Unavailable, invoke, b'OggSdata', 2)
            self.assertEqual(bodies[0]['max_output_tokens'], limit)
            self.assertEqual(bodies[1]['max_tokens'], limit)
            for body in bodies[2:]:
                self.assertEqual(body['generationConfig']['maxOutputTokens'], limit)
        for bad in (True, False, 0, -1, 1.5, None, '42'):
            self.assertRaises(ValueError, provider, 'openai', 'test', self.fail,
                              max_output_tokens=bad)

    def test_explicit_truncation_discards_partial_answers_without_cooldown(self):
        from sonicprobe.libs.ai import Truncated
        cases = (
            ('openai', {'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}}),
            ('anthropic', {'stop_reason': 'max_tokens', 'content': [{'type': 'text', 'text': 'partial'}]}),
            ('gemini', {'candidates': [{'finishReason': 'MAX_TOKENS'}]}),
        )
        for name, data in cases:
            def respond(url, headers, body, timeout):
                return 200, json.dumps(data).encode('ascii')

            first = provider(name, 'test', lambda: 'dummy', transport=respond)
            self.assertRaises(Truncated, first, 'prompt', 1)
            chain = Router({'a': first, 'b': lambda p, t: p}, ['a', 'b'], pause=60)
            for _ in range(2):
                answer = chain.run('prompt')
                self.assertEqual(answer.attempted, ('a', 'b'))
                self.assertEqual(answer.value, 'prompt')
            self.assertRaises(Exhausted, Router({'a': first}, ['a']).run, 'prompt')

    def test_shared_errors_and_permanent_failures(self):
        from sonicprobe.libs import ai
        self.assertIs(Rejected, ai.Rejected)
        for error in (ai.Rejected, ai.InvalidAnswer, ai.Unavailable, ai.Exhausted, ai.Truncated):
            self.assertTrue(issubclass(error, ai.AIError))
        cases = (
            ('openai', {'status': 'incomplete', 'incomplete_details': {'reason': 'content_filter'}}),
            ('openai', {'status': 'incomplete'}),
            ('anthropic', {'stop_reason': 'refusal'}),
            ('gemini', {'candidates': [{'finishReason': 'SAFETY'}]}),
        )
        for name, data in cases:
            def respond(url, headers, body, timeout):
                return 200, json.dumps(data).encode('ascii')

            first = provider(name, 'test', lambda: 'dummy', transport=respond)
            self.assertRaises(ai.Rejected, Router({'a': first, 'b': self.fail}, ['a', 'b']).run, 'test')
