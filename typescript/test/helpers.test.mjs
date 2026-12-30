import assert from 'node:assert/strict';
import test from 'node:test';
import {checkCatalog, record, text, translator, uniqueBy} from '@decryptus/sonicprobe';

const en = {welcome:'Hello {name}', count:'{n} items'};
const fr = {welcome:'Bonjour {name}', count:'{n} éléments'};

test('JSON decoding and duplicate IDs', () => {
  for (const bad of [null, 1, [], new Date()]) assert.throws(()=>record(bad));
  for (const bad of [' ', 'long', null, 0]) assert.throws(()=>text(bad, 3));
  const row = record({id:'__proto__'});
  assert.equal(uniqueBy([row], x=>x.id).get(row.id), row);
  assert.throws(()=>uniqueBy([row,row], x=>x.id), /duplicate_key/);
});

test('complete catalogs required for CI even if fallback is available', () => {
  checkCatalog(en,fr);
  for (const broken of [{count:fr.count}, {...fr,extra:'?'}, {...fr,count:''},
    {...fr,count:'{other}'}, {...fr,count:'{n}{n}'}, {...fr,count:'{n'}]) {
    assert.throws(()=>checkCatalog(en, broken));
  }
});

test('partial locale, English fallback, no recursive interpolation or global state', () => {
  const override = {welcome:fr.welcome};
  const t = translator(en,override);
  override.welcome = 'changed';
  assert.equal(t('welcome',{name:'{n} $&'}),'Bonjour {n} $&');
  assert.equal(t('count',{n:0}),'0 items');
  assert.equal(translator(en)('welcome',{name:'Jo'}),'Hello Jo');
  assert.throws(()=>t('welcome',Object.create({name:'Jo'})));
  assert.throws(()=>t('toString'));
  assert.throws(()=>translator(en,{welcome:'Missing parameter'}));
});
