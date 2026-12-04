# Submission

This folder is the program the hackathon runs. Open a terminal in this repository and run:

```bash
system/run /Users/jennl/Downloads/screening/dev output/dev.jsonl
```

That command reads the data folder (the one that contains `hits.jsonl`, `alerts.jsonl`, `customers.jsonl`, and the other files) and writes one JSON line per hit to `output/dev.jsonl`. If the `output` folder does not exist yet, the script creates it. The copy of that file in the repository is the submitted dev-set prediction. Other files in `output/` stay gitignored.

`system/run` works from any current directory. The two paths can be relative or absolute. A small fake dataset is included for tests:

```bash
system/run tests/fixtures/dev /tmp/check.jsonl
```

Scratch files (the joined rows, the cleaned rows, and the comparison spreadsheet) are written to a temporary folder and deleted when the run finishes. They are not written into the data folder or the repository.

## Architecture

`system/run` is a short Python 3 script. It uses the standard library only. It runs the same four steps as `python -m spon run`, in the same order. The decisions come from the if-then rules in `spon/model_rules.py`.

```mermaid
flowchart TD
    start["system/run data-folder output-file"] --> temp["Temporary folder"]
    temp --> join["1. Join — find the customer and the listed person"]
    join --> clean["2. Clean — dates, countries, names, notes"]
    clean --> features["3. Features — comparison columns, written as a spreadsheet"]
    features --> rules["4. Rules — the first matching rule wins"]
    rules --> copy["Copy the decision file to the path you asked for"]
    copy --> done["Delete the temporary folder"]
```

The rules do not read the spreadsheet from step 3. They compare the cleaned rows themselves, by calling the same comparison function the spreadsheet uses. Step 3 is still run, so this command does the same work as `python -m spon run`.

Each output line is one JSON object with these fields, in this order:

| Field | Meaning |
| --- | --- |
| `hit_id` | the watchlist hit |
| `alert_id` | the alert the hit belongs to |
| `decision` | `SAME_ENTITY`, `DIFFERENT_ENTITY`, or `REVIEW` |
| `reason_code` | which rule fired |
| `customer_record_id` | the customer record the alert resolved to, `AMBIGUOUS` if more than one person fits, or `null` if nobody fits |
| `reason` | a few sentences naming this hit's own facts |
| `evidence` | the ids of the records that decided it |

## How it finds the customer

An alert names the person who was screened, and it usually carries a link: an account number, a login, or an email. The join step follows that link into the accounts and the customer records.

When the link reaches more than one person, such as the holders of a joint account, the screened name, date of birth, country, and city choose the holder. A blank field on either side is skipped. A blank is not a disagreement.

When the alert has no link, the join step searches customer records by name. A small typo still matches. Nicknames and spelling variants come from `name_variants.json` in the data folder, so Mohammed and Mohamed can match.

Records that belong to one person are then grouped:

- same phone number and the same full date of birth, or
- the same document number on an approved identity check.

`customer_record_id` is the record that group was reached through. It is `AMBIGUOUS` when more than one person still fits, and `null` when no record fits.

An approved identity check outranks the name and date of birth typed on the customer record. The latest approved check wins. A rejected or expired check is left out.

## How it finds the listed person

The listed person starts as the hit row: name, aliases, countries, dates, profile notes, and deceased date.

Countries written as `GB`, `UK`, or `British` are all turned into `United Kingdom`, and the same kind of cleanup is applied to every country. The hit's country, nationality, citizenship, the country at the end of an address, and the place of birth are all part of that set.

A date of birth is taken from the hit's date field when that field is filled in. When it is empty, regular expressions read the profile notes. They look for phrases such as "born on 17 July 1939", "DOB: 6/20/1955", and "aged 30 in November 1998". An age in a given year becomes two possible birth years, one either side of the birthday. A partial date stays partial. A year alone is kept as a year, and the missing month and day are left empty.

On the customer side, the same kind of regular expression reads identity-check notes. A note such as "validated the identity of PHILIPPE MATHIEU (DOB 1971-11-04)" supplies a name, a date of birth, and a document country.

Web search snippets are used for a birth year only when the hit's own fields and its profile notes have no date. A snippet is kept when it uses the same kind of listing as the hit (for example "a sanctioned individual" or "named in adverse media") and it names a country the hit is already linked to.

## How evidence is represented

`evidence` is a JSON list of ids copied from the files:

- `CUS-…` a customer record
- `KYC-…` an identity check
- `NOTE-…` a support note
- `SR-…` a web search result
- occasionally a field on the hit, such as `H-1009#deceased_date`

The list holds the records the firing rule used. The ids are sorted, and duplicates are removed. It is the evidence for the decision, not a log of every row the program opened.

`reason` is the sentence or sentences that rule builds from this hit's facts. `reason_code` is the name of that rule.

The rules run in one fixed order. The first rule that applies is the answer:

1. No customer record was found. Decision: `REVIEW`, code `INSUFFICIENT_DATA`.
2. A contradiction. Decision: `DIFFERENT_ENTITY`. The contradictions are: a person compared with a company, a listed person who died before the screening date, a customer who was too young at the earliest report (or a company that did not exist yet), birth dates that clash, no country in common, or a verified legal name that agrees with none of the hit's names. There is one hold-back: when the name and the date of birth agree, and only the country differs, the hit stays `REVIEW`. A country gap on its own cannot clear a name and date-of-birth match.
3. Agreement. Decision: `SAME_ENTITY`. For a person, the name and the date of birth agree. A shared country makes the code `NAME_DOB_LOCATION_MATCH`; with no country comparison available the code is `NAME_DOB_MATCH`. For a company, the name and a country agree, and the code is `NAME_LOCATION_MATCH`.
4. Anything still open. Decision: `REVIEW`, code `INSUFFICIENT_DATA`.

When several different customers fit the alert and every one of them gets the same decision, that decision is kept and `customer_record_id` is `AMBIGUOUS`. When those customers lead to different decisions, the hit is `REVIEW` with code `AMBIGUOUS_CUSTOMER_RECORD`.

## Same result on every run

Each run reads the files and applies the same rules. Hits are written in `hit_id` order. Evidence ids are sorted. The nickname list is `name_variants.json` from the data folder, read the same way every time.

The script has no random numbers and makes no network calls. It does not look at today's date. The one "before" check compares the hit's deceased date with the alert's `screened_at`, and both of those values come from the files.

Running the command five times on the same folder writes the same bytes each time: the same decisions, the same reason codes, the same customer ids, the same reason text, and the same evidence ids.

## Model, prompts, time, and cost

The model is the rules list in `spon/model_rules.py`. There are no prompts, and there is no machine-learning model. Birth dates written in notes, in profile text, or in a search snippet are pulled out with regular expressions, as described above. `OPENROUTER_API_KEY` is not read.

On the development set of 819 hits this pipeline takes about 8 seconds. A run makes no API calls, so the cost is $0.

## Three decisions from the development set

These three lines are real output from that set. Each walk-through follows the rule in `spon/model_rules.py` that prints that exact text.

### A clear mismatch — H-000535

Alert `A-37F5DB`. Customer `CUS-722439`.

```json
{"hit_id": "H-000535", "alert_id": "A-37F5DB", "decision": "DIFFERENT_ENTITY", "reason_code": "LOCATION_MISMATCH", "customer_record_id": "CUS-722439", "reason": "The customer is linked only to Nigeria but the hit is linked only to United Kingdom.", "evidence": ["CUS-722439", "KYC-07F929"]}
```

A customer record was found, so the run got past the "nobody to compare" rule. The earlier contradiction rules did not apply: this is not a person compared with a company, the death-date rule did not fire, the customer was not too young for the earliest report, and the birth dates were not a clash.

The country rule then found no country in common. The customer side is only Nigeria. The hit side is only United Kingdom. That rule clears the hit, which is why the decision is `DIFFERENT_ENTITY` and the code is `LOCATION_MISMATCH`. The sentence is the rule's own sentence, with those two countries filled in.

The same country gap is held for review when the name agrees and the date of birth agrees as well. This hit was cleared, so that hold-back did not apply: name and date of birth were not both in agreement.

The evidence ids are the ones that rule cites: the customer record, and `KYC-07F929`, the approved identity check that records a document country for this customer. Together those sources are only Nigeria.

### A match — H-0181BD

Alert `A-957E63`. Customer `CUS-775419`.

```json
{"hit_id": "H-0181BD", "alert_id": "A-957E63", "decision": "SAME_ENTITY", "reason_code": "NAME_DOB_LOCATION_MATCH", "customer_record_id": "CUS-775419", "reason": "The customer's date of birth 1985-09-12 (NOTE-CB2CB8) agrees with the hit's 1985 or 1986. The customer's name agrees with the hit's name COSTA, MARCOS ROBERTO. Both are linked to Brazil.", "evidence": ["CUS-138588", "CUS-775419", "NOTE-CB2CB8", "SR-590704"]}
```

No contradiction rule fired. The agreement rule for a person then found the three facts it requires.

The date of birth the rules trusted is `1985-09-12`, and the id in parentheses is `NOTE-CB2CB8`. That id means the latest approved identity evidence is a KYC note, and the date was read out of the note with a regular expression. An approved check is used ahead of the date typed on the customer record. The hit's years are `1985 or 1986`. Two neighbouring years are what an age phrase produces ("aged 30 in 1998" can be either of two birth years). The evidence id `SR-590704` means those years were read from a web search snippet. Search snippets are used only when the hit's date field and its profile notes have no date. The customer date `1985-09-12` agrees with the hit year `1985`: the year matches, and the hit gives no month or day that could clash. The extra year `1986` does not cancel that agreement. One agreeing date is enough.

The customer's name agrees with the hit's name `COSTA, MARCOS ROBERTO`. Both sides are linked to Brazil, so the shared country makes the code `NAME_DOB_LOCATION_MATCH`.

`customer_record_id` is `CUS-775419`, the record the alert resolved to. The evidence list also includes `CUS-138588`. That is another record of the same person: records are grouped when they share a phone number and a full date of birth, or the same document number on an approved check. The note and the search result are in the list because they supplied the dates the rule compared.

### Left for a person to review — H-008282

Alert `A-438429`. Customer `CUS-225760`.

```json
{"hit_id": "H-008282", "alert_id": "A-438429", "decision": "REVIEW", "reason_code": "INSUFFICIENT_DATA", "customer_record_id": "CUS-225760", "reason": "Both the customer and the hit are linked to Nigeria. The customer's name agrees with the hit's name Faruk, Umar. The date of birth cannot be compared, so the hit can be neither cleared nor confirmed.", "evidence": ["CUS-225760", "KYC-63A0C2"]}
```

A customer was found, and none of the contradiction rules fired. Nigeria is on both sides, so the countries overlap and the location rule does not clear the hit. The name agrees with `Faruk, Umar`.

The date of birth cannot be compared. In the rules, that status means the customer side, the hit side, or both sides have no date. A missing date stays missing. It does not become a clash, and it does not become an agreement.

Confirming a person needs the name and a birth date to agree. Clearing the hit needs a contradiction. This hit has the name and the country, and it does not have a date that can be compared, so the last rule leaves it as `REVIEW` with code `INSUFFICIENT_DATA`. The three sentences are that rule's own sentences, filled in with Nigeria and `Faruk, Umar`.

The evidence ids are the customer record and `KYC-63A0C2`, the latest approved identity check. The review rule adds that check id whenever an approved check is on file, so the check that was opened can be found again.
