# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed endpoint adapters for text generation and Ogg speech transcription."""

from __future__ import absolute_import

import base64
import json
import re
import uuid
from io import BytesIO

# Re-export Rejected for callers using the original adapter import.
from .ai import STRING, Rejected, Truncated, Unavailable

OPENAI = 'https://api.openai.com/v1/responses'
TRANSCRIBE = 'https://api.openai.com/v1/audio/transcriptions'
ANTHROPIC = 'https://api.anthropic.com/v1/messages'
GEMINI = 'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent'
MODEL = re.compile(r'\A[A-Za-z0-9._-]{1,128}\Z')
KEY = re.compile(r'\A[!-~]{1,1024}\Z')
DEFAULT_MAX_OUTPUT_TOKENS = 2048
MAX_REPLY = 1024 * 1024
MAX_INPUT = 8 * 1024 * 1024
TEXT = ('openai', 'anthropic', 'gemini')
SPEECH = ('openai', 'gemini')
TRANSIENT = (408, 429, 500, 502, 503, 504, 529)


def post(url, headers, body, timeout):
    """Bound the transfer and response. Never follow a credentialed redirect."""
    import pycurl

    buf = BytesIO()

    def write(chunk):
        if buf.tell() + len(chunk) > MAX_REPLY:
            return 0
        return buf.write(chunk)

    handle = pycurl.Curl()
    try:
        handle.setopt(pycurl.NOSIGNAL, 1)
        handle.setopt(pycurl.TIMEOUT_MS, max(1, int(timeout * 1000)))
        handle.setopt(pycurl.URL, url.encode('ascii'))
        handle.setopt(pycurl.HTTPHEADER, [v.encode('ascii') for v in headers])
        handle.setopt(pycurl.POSTFIELDS, body)
        handle.setopt(pycurl.WRITEFUNCTION, write)
        try:
            handle.perform()
            return handle.getinfo(pycurl.RESPONSE_CODE), buf.getvalue()
        except pycurl.error as exc:
            retry = exc.args[0] in (6, 7, 28, 52, 55, 56)
    finally:
        handle.close()
    if retry:
        raise Unavailable('connection_failed')
    raise Rejected('transport_failed')


def _form(model, audio):
    boundary = uuid.uuid4().hex
    prefix = ('--%s\r\nContent-Disposition: form-data; name="model"\r\n\r\n%s\r\n'
              '--%s\r\nContent-Disposition: form-data; name="file"; filename="note.ogg"\r\n'
              'Content-Type: audio/ogg\r\n\r\n' % (boundary, model, boundary))
    return ('Content-Type: multipart/form-data; boundary=' + boundary,
            prefix.encode('ascii') + audio + ('\r\n--%s--\r\n' % boundary).encode('ascii'))


def _read(provider, speech, data):
    if provider == 'openai':
        if speech:
            return data['text']
        if (data['status'] == 'incomplete'
                and (data.get('incomplete_details') or {}).get('reason') == 'max_output_tokens'):
            raise Truncated('output_token_limit')
        if data['status'] == 'completed':
            for message in data['output']:
                if message['type'] == 'message':
                    parts = message['content']
                    if all(p['type'] == 'output_text' for p in parts):
                        return ''.join(p['text'] for p in parts)
                    break
    elif provider == 'anthropic':
        if data['stop_reason'] == 'max_tokens':
            raise Truncated('output_token_limit')
        if data['stop_reason'] == 'end_turn':
            return ''.join(p['text'] for p in data['content'] if p['type'] == 'text')
    else:
        item = data['candidates'][0]
        if item['finishReason'] == 'MAX_TOKENS':
            raise Truncated('output_token_limit')
        if item['finishReason'] == 'STOP':
            return ''.join(p['text'] for p in item['content']['parts'] if not p.get('thought'))
    raise Rejected('incomplete_answer')


def provider(name, model, secret, speech=False, transport=post,
             max_output_tokens=DEFAULT_MAX_OUTPUT_TOKENS):
    """Build one adapter. Resolve the key only when this model is selected."""
    if (type(speech) is not bool or name not in (SPEECH if speech else TEXT)
            or not isinstance(model, STRING) or not MODEL.match(model) or not callable(secret)):
        raise ValueError('invalid_provider')
    if type(max_output_tokens) is not int or max_output_tokens < 1:
        raise ValueError('invalid_max_output_tokens')

    def invoke(payload, timeout):
        if speech:
            if not isinstance(payload, bytes) or not payload.startswith(b'OggS'):
                raise ValueError('invalid_ogg')
        elif not isinstance(payload, STRING) or not payload.strip():
            raise ValueError('invalid_text')
        if len(payload) > MAX_INPUT:
            raise ValueError('input_too_large')
        key = secret()
        if not isinstance(key, STRING) or not KEY.match(key):
            raise Rejected('invalid_key')
        content = 'Content-Type: application/json'
        if name == 'openai':
            url, auth = OPENAI, ['Authorization: Bearer ' + key]
            if speech:
                url = TRANSCRIBE
                content, body = _form(model, payload)
            else:
                obj = dict(model=model, input=payload, store=False, max_output_tokens=max_output_tokens)
        elif name == 'anthropic':
            url, auth = ANTHROPIC, ['x-api-key: ' + key, 'anthropic-version: 2023-06-01']
            obj = dict(model=model, max_tokens=max_output_tokens, messages=[dict(role='user', content=payload)])
        else:
            url, auth = GEMINI % model, ['x-goog-api-key: ' + key]
            if speech:
                parts = [dict(text='Transcribe the audio verbatim. Return only the transcript.'),
                         dict(inline_data=dict(mime_type='audio/ogg',
                                               data=base64.b64encode(payload).decode('ascii')))]
            else:
                parts = [dict(text=payload)]
            obj = dict(contents=[dict(role='user', parts=parts)],
                       generationConfig=dict(maxOutputTokens=max_output_tokens))
        if not (speech and name == 'openai'):
            body = json.dumps(obj).encode('utf-8')
        status, raw = transport(url, auth + [content], body, timeout)
        if status in TRANSIENT:
            raise Unavailable('temporarily_unavailable')
        if status != 200 or len(raw) > MAX_REPLY:
            raise Rejected('request_rejected')
        try:
            text = _read(name, speech, json.loads(raw.decode('utf-8')))
            if isinstance(text, STRING) and text.strip():
                return text.strip()
        except (ValueError, KeyError, IndexError, AttributeError, TypeError):
            pass
        raise Rejected('invalid_answer')

    return invoke
