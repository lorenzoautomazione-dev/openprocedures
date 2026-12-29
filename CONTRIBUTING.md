# Contributing

Thank you for helping. You can write issues in any language.

## Check an entry

This is what the project needs most.

1. Open an entry in [`data/procedures`](data/procedures) and each of its sources.
2. Compare every fact with the source it cites.
3. If something is wrong, unclear or missing, open an issue or fix it in a pull request.
4. If everything is right and `open_questions` is empty, set the status and add yourself:

```yaml
verification:
  status: verified
  checks:
    - {by: your-github-username, date: "2027-01-15"}
```

Only a person can verify an entry. An AI check does not count.

## Add an entry

1. Copy an existing entry to `data/procedures/{country}/{procedure}.yaml`. Use the
   two-letter country code, and the same procedure key as the other countries.
2. Fill it in, following the rules below, with the status `draft`.
3. Run `openprocedures validate` and `pytest`.
4. Open a pull request.

## Rules for facts

- **Cite an official source for every fact.** Use government sites and laws, not
  blogs, forums, news or AI answers.
- **Do not guess.** If the sources do not state a fee, use `not_stated`. Put gaps and
  contradictions in `open_questions`.
- **Use your own words.** Do not copy text from the pages.
- **Keep the official names** of forms and documents in the original language, so
  readers can recognise them.
- **Set `accessed` to the date you read the page.** Do not change it without reading
  the page again.
- **No personal data**, and no advice on individual cases.

You may use AI to draft an entry. Say so in the pull request, and check every fact yourself.

## Change the code

Keep dependencies few, add a test for each change in behaviour, and explain changes to
the schema in the pull request, because other software depends on it.

The [data format guide](docs/data-format.md) explains the fields.
