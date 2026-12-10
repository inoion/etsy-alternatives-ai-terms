# Etsy-alternatives AI-training terms: data exports

Written by `python -m tracker publish`. Both files are UTF-8 with BOM (opens in Excel).

Every row links to a page we saved: `source_url` / `from_source` / `to_source` are the live page or Wayback Machine
snapshot the quote was read from. In changes.csv, `from_saved` / `to_saved` are the paths of our saved text of
that exact copy (in data/raw/ of this project; that folder is not in the public repository because of its size,
so use source_url to check a quote). A claim without a saved page is never exported. Rows with no key quote
(group E2, key_quote "not found") point at the terms copy we read.

## Headline counts (computed twice)

- All checked alternatives (person or AI-checked): 51 of 51 alternatives (100%). 1 of 51 say they may use seller content to train or develop AI; 3 of 51 promise not to; opt-out: none found in the terms read; 34 of 51 take a broad licence without mentioning AI training (plus 4 limited or unclear); 9 of 51 readable with nothing found.
- Person-confirmed alternatives only: 4 of 51 alternatives (8%). 1 of 4 say they may use seller content to train or develop AI; 3 of 4 promise not to; opt-out: none found in the terms read; 0 of 4 take a broad licence without mentioning AI training (plus 0 limited or unclear); 0 of 4 readable with nothing found.

Counts are of the alternatives in terms.csv; Etsy is a reference row and is not counted. The published headline boxes use the first set. Help-centre pages and account settings were not checked.

## terms.csv (one row per reviewed site whose terms we could read)

Sites whose terms we could not read (group E1, for example blocked by robots.txt) are not in terms.csv; they are
listed under "Sites we could not check" on the page. A site without a saved copy is never exported.


| column | meaning |
|---|---|
| site | marketplace or shop builder |
| group | A trains and says so · B broad licence, no AI-training clause · C opt-out available · D explicit ban / promise not to train · E2 readable, nothing found |
| licence_strength | broad / limited / unclear / not found: strength of the seller-content licence in the terms (rule below) |
| perpetual | yes / no / unclear: a sentence granting a licence over seller content says perpetual or irrevocable (sentences covering only comments, reviews, feedback, Submissions or UGC do not count); no = the licence ends when content is removed |
| ai_mentioned_in_terms | yes / no: AI wording anywhere in the terms or seller agreement |
| key_quote | exact quote of the deciding clause (starts at a sentence start; over 40 words is cut to 40 + " …"); "not found" if none |
| source_url | the page the quote was read from (with a text fragment that highlights it) |
| fetched_at | when we fetched or saved that copy (UTC) |
| copy_date | date of the text the quote was read from: the snapshot date for a Wayback Machine copy (for example Mercari, whose live terms our fetcher could not read), the save date for a copy saved by hand from a browser, otherwise the fetch date |
| copy_source | live / live page (section cut from a combined page) / Wayback Machine snapshot / saved by hand from a browser |
| review | "person" = group and key quote confirmed by a person; "AI-checked" = checked by Claude against the saved page, with its evidence note, not yet confirmed by a person |
| note_review | "AI-checked": every note is text written by Claude and checked against the saved page, not confirmed by a person |
| note | extra wording shown under the group (for example Vinted's licence wording, ArtStation's Safety and Discovery Tools licence) |
| second_quote / second_quote_source | a second exact clause shown next to the key quote (Etsy's no-copycat promise); its review status is AI-checked unless a person confirmed it |

## Licence rule

- broad = the licence is worldwide AND at least one of perpetual, irrevocable, sublicensable, transferable,
  regardless of the stated purpose.
- limited = tied to a narrow stated purpose (for example "solely to operate the service") with none of those four
  words, or described as "limited".
- unclear = anything else. Negated words ("non-transferable") never count.
- Broad markers take precedence over the word "limited" in the text.

## changes.csv (one row per published change)

| column | meaning |
|---|---|
| site, page | site and page (terms / seller) |
| from, to | dates of the two saved copies the change falls between (not the day it was made) |
| literal_change | the literal text edit, e.g. "removed the word 'solely' ..." |
| from_source, to_source | the two copies (Wayback snapshot or live URL) |
| from_saved, to_saved | our saved text of each copy |
| review | "person" or "AI-checked" (as above) |

The data says what published terms said on the dates checked. It does not say what a company does in practice and
is not legal advice.
