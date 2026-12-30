# Sonicprobe 0.3.69rc1

This candidate adds `sonicprobe.libs.i18n` for flat Python message catalogs.
Use `check_catalog(english, translations)` to catch missing or extra keys
and inconsistent placeholders before shipping a translation. At runtime,
`catalog(english, translations)` fills missing messages from English and
returns a new dictionary. Invalid overrides raise `CatalogError`.

Use simple named fields such as `{name}` and double literal braces.
Applications still select the locale and load their own translations.
This version requires HTTPdis 0.8.1 or later.

## Français

Cette préversion ajoute les catalogues de messages Python dans
`sonicprobe.libs.i18n`. Avant livraison, `check_catalog` vérifie les clés
et les champs nommés par rapport à la version anglaise. À l’exécution,
`catalog` reprend le texte anglais pour les traductions absentes et
renvoie un nouveau dictionnaire. Une traduction invalide déclenche
`CatalogError`.

Utilisez des champs simples comme `{name}` et doublez les accolades
littérales. L’application choisit la langue et charge les traductions.
Cette version exige HTTPdis 0.8.1 ou une version ultérieure.
