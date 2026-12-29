# OpenProcedures

An open database of government procedures, readable by people and software.

Official instructions are scattered over many websites, change often and are hard
to compare. Each OpenProcedures entry lists who a procedure is for, its steps,
documents, fees and deadlines. **Every fact cites an official source**, and anything
the sources leave out is listed as an open question instead of being guessed.

> [!WARNING]
> **Early stage.** All five entries are drafts. They were extracted from official
> pages with the help of AI, and no person has checked them yet. Do not rely on them
> without reading the linked sources. This is not legal or tax advice.

## What is covered

One procedure so far, registering as self-employed:

| Country | Entry | Status |
| --- | --- | --- |
| France | [Register a micro-enterprise](data/procedures/fr/register-self-employed.yaml) | Draft |
| Germany | [Register a trade or freelance activity](data/procedures/de/register-self-employed.yaml) | Draft |
| Italy | [Open a VAT number as a freelance professional](data/procedures/it/register-self-employed.yaml) | Draft |
| Portugal | [Open activity as a self-employed worker](data/procedures/pt/register-self-employed.yaml) | Draft |
| Spain | [Register as self-employed](data/procedures/es/register-self-employed.yaml) | Draft |

## You can help

If you know one of these procedures, the most useful thing you can do is **check an
entry against its official sources**. You do not need to write code. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## Run it

You need Python 3.11 or later.

```sh
git clone https://github.com/lorenzoautomazione-dev/openprocedures
cd openprocedures
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'

openprocedures validate            # check every entry
openprocedures build               # build the website and the API in dist/
python -m http.server -d dist      # open http://localhost:8000
openprocedures monitor             # look for changes in the official pages
pytest
```

## Use the data

Entries are YAML files in [`data/procedures`](data/procedures), described by a
[JSON Schema](schema/procedure.schema.json). The build also writes a static JSON API:

- `api/v0/index.json` lists every entry with its status
- `api/v0/procedures/{id}.json` is one entry, for example `it-register-self-employed`
- `api/v0/schema.json` is the schema

Any tool that can make an HTTP request can use it, including n8n and AI assistants.
Always show `verification.status` and the sources to your users. The format is at
version 0.1 and may still change.

## How entries stay current

1. A weekly job reads the cited pages and compares them with the last run.
2. If a page changed, it opens an issue with the new lines and the entries affected.
3. A contributor compares the page with the entry and proposes a correction.
4. Another person reviews it. Git keeps the full history.

The job stores only hashes, never the text of the pages. It respects `robots.txt`,
and reports pages it cannot read. Nothing is published automatically.

In the first run it could read 13 of the 18 cited pages. The Italian Revenue Agency
refuses automated visits, and Urssaf and the German federal law site did not answer.
Those five pages have to be checked by hand for now.

## Next

- Have a person check the first five entries
- Draft corrections with Claude when a page changes, for a person to review
- Translate entries, keeping the original official terms
- Add more countries, then a second procedure

## License

Code is under the [MIT License](LICENSE). Data is under
[CC BY 4.0](data/LICENSE.md).
