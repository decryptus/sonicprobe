# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import unittest

from sonicprobe.libs.i18n import CatalogError, catalog, check_catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.en = {'hello': 'Hello {name}', 'count': '{name} has {n} items'}
        self.fr = {'hello': 'Bonjour {name}', 'count': '{n} éléments pour {name}'}

    def test_reorder_and_unicode(self):
        check_catalog(self.en, self.fr)
        messages = catalog(self.en, self.fr)
        self.assertEqual(messages['count'].format(name='Zoé', n=2), '2 éléments pour Zoé')

    def test_missing_translation_fails_gate_but_falls_back_at_runtime(self):
        del self.fr['count']
        self.assertRaises(CatalogError, check_catalog, self.en, self.fr)
        first = catalog(self.en, self.fr)
        self.assertEqual(first['count'], self.en['count'])
        first['hello'] = 'changed'
        self.assertEqual(catalog(self.en)['hello'], 'Hello {name}')
        self.assertEqual(self.fr['hello'], 'Bonjour {name}')

    def test_malformed_entries(self):
        for invalid in (None, 1, '', ' ', '{name}{name}', '{user}', '{name.x}',
                        '{name[0]}', '{name!s}', '{name:03}', '{', '{}', '{0}'):
            broken = dict(self.fr, hello=invalid)
            for validate in (catalog, check_catalog):
                self.assertRaises(CatalogError, validate, self.en, broken)
        self.assertRaises(CatalogError, catalog, self.en, {'unknown': 'value'})
        self.assertRaises(CatalogError, check_catalog, self.en, None)
        self.assertRaises(CatalogError, catalog, [])
        self.assertRaises(CatalogError, catalog, {})
        self.assertRaises(CatalogError, catalog, {'': 'text'})

    def test_literal_braces_and_no_recursive_formatting(self):
        messages = catalog({'hint': '{{name}} = {name}'})
        self.assertEqual(messages['hint'].format(name='{other}'), '{name} = {other}')
