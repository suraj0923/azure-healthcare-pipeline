"""Build docs/index.html from run_report.json (fictional aggregates only)."""
import json
from pathlib import Path

PAGE = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>What did each load change?</title>
<style>*{box-sizing:border-box}body{margin:auto;max-width:960px;background:#f5f6f7;color:#162538;font:16px/1.55 system-ui;padding:20px 16px}a{color:#0b5c8c}h1{font:normal 40px/1.1 Georgia}section{background:#fff;border:1px solid #dbe1e7;border-radius:12px;padding:18px;margin:18px 0;overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:8px;text-align:right;border-bottom:1px solid #dee5ed}td:first-child,th:first-child{text-align:left}select{font:inherit;max-width:100%;padding:6px}footer{color:#526277;font-size:14px}</style>
<nav><b>MOHAMMED SURAJ SHAIK</b> · <a href="https://github.com/suraj0923/azure-healthcare-pipeline">Code</a></nav>
<h1>What did each load change?</h1><p>Corrections, deletions, retries and bad rows in fictional hospital stays, processed locally with SQLite.</p>
<section><label>View <select id="view"></select></label><div id="grid"></div></section>
<footer>All data is generated and fictional. The Azure files in the repository are templates that have not been deployed.</footer>
<script>
const d=__DATA__;
const el=id=>document.getElementById(id);
const table=list=>'<table><tr>'+Object.keys(list[0]).map(k=>'<th>'+k.replaceAll('_',' ')+'</th>').join('')+'</tr>'+list.map(r=>'<tr>'+Object.values(r).map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
const views={'Load history':d.runs,'Quarantined rows by reason':d.quarantine,'Current stays by site':d.gold,'Version history':[d.history]};
for(const k in views)el('view').add(new Option(k,k));
const render=()=>{el('grid').innerHTML=table(views[el('view').value]||d.runs)};
el('view').onchange=render;render();
</script></html>
"""


def page(report):
    return PAGE.replace("__DATA__", json.dumps(report).replace("<", "\\u003c"))


if __name__ == "__main__":
    Path("docs/index.html").write_text(page(json.loads(Path("run_report.json").read_text())))
    print("Wrote docs/index.html")
