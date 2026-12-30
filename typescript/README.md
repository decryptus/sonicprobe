# @decryptus/sonicprobe

Private TypeScript development package for JSON validation and plain-text localization.
No Python runtime or UI framework is required.

```ts
import {record, text, checkCatalog, translator} from '@decryptus/sonicprobe';

const en = {title: 'Welcome {name}'};
const fr = {title: 'Bienvenue {name}'};
checkCatalog(en, fr);
const t = translator(en, fr);
const title = t('title', {name: text(record(response).name)});
```

Validate each complete translation in CI. At runtime a missing override falls
back to English. Insert results as plain text. Use uniqueBy to reject duplicate
IDs before building a selection list. Invalid input raises TypeError.

Decode required own fields and bounded arrays before indexing a response.

```ts
import {field, list, searchTerms} from '@decryptus/sonicprobe';
const names = field(response, 'items', rows =>
  list(rows, row => field(row, 'name', text), 500));
const matches = searchTerms('hotel cote');
const visible = names.filter(name => matches(name, 'Côte d’Azur'));
```

Each whitespace-separated term must occur in at least one label. Matching ignores
case and combining marks. Use this for display search only. Compare IDs exactly.
