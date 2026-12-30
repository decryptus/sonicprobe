# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""English-first flat catalogs. Storage and locale negotiation belong to the caller."""
from __future__ import unicode_literals

import re
from string import Formatter

from six import string_types


_FIELD = re.compile(r'\A[A-Za-z_][A-Za-z_0-9]*\Z')


class CatalogError(ValueError):
    """Invalid catalog or incompatible translation. No message text is exposed."""


def _signature(message):
    if not isinstance(message, string_types) or not message.strip():
        raise CatalogError('invalid_message')
    fields = []
    try:
        for _, name, spec, conversion in Formatter().parse(message):
            if name is None:
                continue
            if not _FIELD.match(name) or spec or conversion:
                raise CatalogError('invalid_placeholder')
            fields.append(name)
    except ValueError:
        raise CatalogError('invalid_placeholder')
    return sorted(fields)


def _catalog(messages):
    if not isinstance(messages, dict):
        raise CatalogError('invalid_catalog')
    for key in messages:
        if not isinstance(key, string_types) or not key.strip():
            raise CatalogError('invalid_key')
    return dict(messages)


def _merge(english, translation, complete):
    result = _catalog(english)
    if not result:
        raise CatalogError('empty_source')
    signatures = dict((key, _signature(value)) for key, value in result.items())
    overrides = _catalog(translation)
    if complete and set(overrides) != set(result):
        raise CatalogError('catalog_keys')
    for key, value in overrides.items():
        if key not in signatures or _signature(value) != signatures[key]:
            raise CatalogError('catalog_mismatch')
        result[key] = value
    return result


def check_catalog(english, translation):
    """Check raw keys and named placeholder multiplicity before any fallback."""
    _merge(english, translation, True)


def catalog(english, translation=None):
    """Return an independent dictionary with validated partial overrides."""
    return _merge(english, {} if translation is None else translation, False)
