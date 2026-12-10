"""dist/summary.md: a short Markdown summary written by `python -m tracker publish` from dist/terms.csv,
dist/changes.csv and publish.build(). Prints only counts."""
from __future__ import annotations

import csv
from collections import Counter

from . import config as C


def write() -> None:
    from .publish import OPT_OUT_SCOPE, REFERENCE, build

    NL = chr(10)
    D = C.ROOT / "dist"
    T = list(csv.DictReader(open(D / "terms.csv", encoding="utf-8-sig")))
    Ch = list(csv.DictReader(open(D / "changes.csv", encoding="utf-8-sig")))
    rows, unchecked, attempted = build(False)
    etsy = next(r for r in T if r["site"] == REFERENCE)
    alts = [r for r in T if r["site"] != REFERENCE]
    N = len(alts)

    def counts(sub):
        c = Counter(r["group"] for r in sub)
        return {"A": c["A"], "D": c["D"], "C": c["C"], "E2": c["E2"],
                "Bb": sum(1 for r in sub if r["group"] == "B" and r["licence_strength"] == "broad"),
                "Bl": sum(1 for r in sub if r["group"] == "B" and r["licence_strength"] != "broad")}

    def block(sub, label):
        c = counts(sub)
        n = len(sub)
        share = f"{n} of {N} alternatives ({round(100 * n / N) if N else 0}%)"
        opt = (f"- {c['C']} of {n} offer an opt-out in the terms read." if c["C"]
               else "- Opt-out: none found in the terms read.")
        return [f"### {label}: {share}", "",
                f"- {c['A']} of {n} say they may use seller content to train or develop AI.",
                f"- {c['D']} of {n} promise not to train AI on seller content.",
                opt,
                f"- {c['Bb']} of {n} take a broad licence over seller content and do not mention AI training"
                f" (plus {c['Bl']} with a limited or unclear licence).",
                f"- {c['E2']} of {n} were readable, but no seller-content licence or AI-training clause was found.", ""]

    def row_line(r):
        q = r["key_quote"]
        return (f"- **{r['site']}** (group {r['group']}, licence {r['licence_strength']}, review {r['review']}, "
                f"copy {r['copy_date']}, {r['copy_source']}): \"{q}\" [source]({r['source_url']})")


    ai_alts = [r for r in alts if r["review"] == "AI-checked"]
    person_alts = [r for r in alts if r["review"] == "person"]
    picks = [r for r in alts if r["group"] == "A"] + [r for r in alts if r["group"] == "D"]
    broad = [r for r in alts if r["group"] == "B" and r["licence_strength"] == "broad" and r["perpetual"] == "yes"]
    pref = ["Shopify", "Redbubble", "eBay", "Society6", "Teachers Pay Teachers"]
    broad.sort(key=lambda r: pref.index(r["site"]) if r["site"] in pref else 99)
    picks = (picks + broad)[:5]

    L = ["# Fine Print Index: summary", "",
         f"Not yet published. Pages last checked {max(r['last_checked'] for r in rows)[:10] if rows else ''}. {REFERENCE} is the reference row;"
         f" the counts below are for **{N} alternatives** (Etsy excluded). "
         f"{len(unchecked)} more sites could not be checked (listed below).", "",
         "## Etsy (reference row)", "", row_line(etsy), "",
         "## Headline counts", "",
         f"Review: {len(person_alts)} of {N} alternatives confirmed by a person; the rest AI-checked"
         f" ({len(ai_alts)}; Claude compared each proposal with the saved page, a person has not confirmed it)."
         f" {REFERENCE} (reference row): {etsy['review']}.", ""]
    L += block(alts, "All checked alternatives (person or AI-checked)")
    L += block(person_alts, "Person-confirmed alternatives only")
    L += ["Opt-outs were searched for in the terms read only. " + OPT_OUT_SCOPE, ""]
    L += ["## Changes found (History)", "",
          f"{sum(1 for c in Ch if c['review'] == 'person')} of {len(Ch)} confirmed by a person; the rest are AI-checked only.", ""]
    for c in Ch:
        L.append(f"- **{c['site']}** {c['page']}, {c['from']} -> {c['to']} ({c['review']}): {c['literal_change']}"
                 f" ([before]({c['from_source']}), [after]({c['to_source']}))")
    L += ["", "## Sites we could not check", ""]
    for u in unchecked:
        L.append(f"- **{u['site']}**: {u['reason']}")
        if u.get("context"):
            L.append(f"  - {u['context']}")
    L += ["", "## Five strongest example rows", ""]
    L += [row_line(r) for r in picks]
    L += ["", "## What this data cannot say", "",
          "It shows what published terms said on the copy date. It does not show what a company does in practice,"
          " it is not legal advice, and it says nothing about terms we could not read.", ""]
    (D / "summary.md").write_text(NL.join(L), encoding="utf-8")
    print("  summary.md written:", N, "alternatives,", len(Ch), "changes,", len(unchecked), "not checked,",
          [r["site"] for r in picks], "max quote words",
          max(len(r["key_quote"].replace(" …", "").split()) for r in picks + [etsy]))
