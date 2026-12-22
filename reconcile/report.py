"""Self-contained, printable decision sheet. No scripts or external assets."""
from html import escape


def table(columns, rows):
    header = "".join(f"<th>{escape(c)}</th>" for c in columns)
    cells = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>"
                    for row in rows)
    return f'<div class="wrap"><table><thead><tr>{header}</tr></thead><tbody>{cells}</tbody></table></div>'


def render(result):
    ok = result["decision"] == "MATCH"
    counts, sources = result["counts"], result["sources"]
    tone = "#00684f" if ok else "#a43a1d"
    heading = "Mapped values and record positions agree." if ok else "Review the differences before sign-off."
    if not result["same_bytes"] and ok:
        heading += " File bytes differ."
    metrics = [("Paired", counts["paired"]), ("Changed", counts["changed"]),
               ("Missing", counts["missing"]), ("Extra", counts["extra"]),
               ("Shifted", counts["shifted"])]
    cards = "".join(f'<div>{title}<strong>{count:,}</strong></div>' for title, count in metrics)
    money = table(["Field", "Legacy sum", "Candidate sum", "Net Δ", "Absolute Δ"],
                  ([name, *[v[k] for k in ("legacy", "candidate", "net", "absolute")]]
                   for name, v in result["numeric"].items())) if result["numeric"] else ""
    examples = table(["Finding", "Legacy row", "Candidate row", "Changed fields"],
                     ([v["kind"], v["legacy_record"] or "—", v["candidate_record"] or "—",
                       ", ".join(v["fields"]) or "—"] for v in result["examples"]))
    mapping = {f["name"]: f for f in sources["candidate"]["fields"]}

    def location(f):
        return f'{f["offset"]} + {f["width"]} · {f["kind"]}'

    coverage = table(["Field", "Legacy", "Candidate", "Changed pairs"],
                     ([f["name"], location(f), location(mapping[f["name"]]),
                       result["changed_by_field"][f["name"]]] for f in sources["legacy"]["fields"]))
    hashes = [(side.title(), src["sha256"]) for side, src in sources.items()]
    hashes.extend((k.title(), result[k + "_sha256"]) for k in ("contract", "checker", "findings"))
    manifest = "".join(f'<dt>{k}</dt><dd>{v}</dd>' for k, v in hashes)
    source_note = " &nbsp; / &nbsp; ".join(
        f'{side.title()} &nbsp; {s["records"]:,} × {s["record_length"]} bytes · {s["fields"][0]["encoding"]}'
        for side, s in sources.items())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Batch reconciliation · {result['decision']}</title>
<style>
*{{box-sizing:border-box}}body{{margin:auto;max-width:960px;padding:4vw;color:#122e37;font:16px/1.5 system-ui,sans-serif}}
header,footer{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;border-top:3px solid;padding-top:13px}}
header,b,dt{{font:bold 12px/1.6 monospace;letter-spacing:.08em;text-transform:uppercase}}
b{{color:{tone}}}h1{{font:normal clamp(28px,4vw,44px)/1.08 Georgia,serif;max-width:22em;margin:30px 0 16px}}
h2{{font-size:19px;margin:28px 0 8px}}p,footer{{font-size:14px;color:#415d67}}
section{{display:grid;grid-template-columns:repeat(5,1fr);gap:2px}}
section div{{background:#eaf2ef;padding:14px;font-size:13px}}strong{{font-size:25px;display:block}}
.wrap{{overflow-x:auto}}table{{border-collapse:collapse;text-align:right;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}
th,td{{white-space:nowrap;padding:8px;border-bottom:1px solid #ccdada}}th{{background:#eaf2ef}}
th:first-child,td:first-child{{text-align:left}}dd{{font:12px monospace;overflow-wrap:anywhere;margin:0 0 8px}}
@media(max-width:550px){{section{{grid-template-columns:repeat(3,1fr)}}}}
@media print{{body{{padding:0}}.wrap{{overflow:visible}}table{{font-size:10px}}h2{{break-after:avoid}}tr,dl{{break-inside:avoid}}}}
</style></head><body>
<header>Dragoman’s Journey &nbsp; / &nbsp; Batch reconciliation <b>{result['decision']}</b></header>
<h1>{heading}</h1><p>{source_note}</p><section>{cards}</section>
<p>Gate · {result['policy']} &nbsp; / &nbsp; File hashes {'agree' if result['same_bytes'] else 'differ'}
&nbsp; / &nbsp; Key · {escape(' + '.join(result['keys']))}</p>
<p>Expected rows per side · {result['expected_rows'] or 'No independent count supplied'}
&nbsp; / &nbsp; Review reasons · {', '.join(result['reasons']) or 'None'}</p>
<h2>Numeric controls</h2>{money or '<p>No non-key numeric fields.</p>'}
<p>Sums include all rows on each side. Deltas use paired rows only. Net is candidate minus legacy.
Absolute Δ adds individual differences without cancellation. Units follow the layout. No loss estimate is implied.</p>
<h2>Record review</h2>{examples if result['examples'] else '<p>No record-level differences.</p>'}
<p>First eight findings at most. See findings.jsonl for all record events. Rows start at 1.
A shifted row changed position and may also have changed values.</p>
<h2>Field coverage</h2>{coverage}<p>Byte offset from zero + width. Exact layouts and scales are in report.json.</p>
<h2>Replay fingerprints · SHA-256</h2><dl>{manifest}</dl>
<footer>Scope is limited to these extracts and this mapping. Confirm source runs and business rules separately.
Keep this report private. Aggregates and row positions may be sensitive.</footer></body></html>"""
