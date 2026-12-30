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
