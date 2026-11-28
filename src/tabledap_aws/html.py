"""HTML pages: index pages and the tabledap forms (.html, .subset, .graph, .help)."""
from __future__ import annotations

import json
from html import escape as e

from .catalog import Catalog, Dataset
from .discovery import attr_value_string
from .model import ResultTable, sorted_attrs
from .writers import FILE_TYPES, NOT_IMPLEMENTED
from .writers.text import html_table

CSS = """
body{font-family:Arial,Helvetica,sans-serif;font-size:14px;margin:0 12px 24px;color:#000;background:#fff}
h1{font-size:20px}h2{font-size:16px;margin-top:22px}
table.erd{border-collapse:collapse;font-size:13px}
table.erd th,table.erd td{border:1px solid #999;padding:2px 5px;vertical-align:top;text-align:left}
table.erd th{background:#e8e8f0}
table.erd.nowrap td,table.erd.nowrap th{white-space:nowrap}
table.erd td.R{text-align:right}
.commonBGColor{background:#f1ecd8}
.banner{background:#2a4f7c;color:#fff;margin:0 -12px 12px;padding:10px 12px;font-size:18px}
.banner a{color:#fff;text-decoration:none}
.N{white-space:nowrap}.small{font-size:12px;color:#444}
input[type=text]{font-size:13px}kbd{background:#eee;padding:1px 3px}
"""


def page(title: str, body: str, erddap_url: str, crumbs: list[tuple[str, str]] | None = None) -> str:
    trail = f'<a href="{e(erddap_url)}/index.html">ERDDAP</a>'
    for label, href in crumbs or []:
        trail += " &gt; " + (f'<a href="{e(href)}">{e(label)}</a>' if href else e(label))
    return (
        '<!DOCTYPE html>\n<html lang="en-US">\n<head>\n<meta charset="UTF-8">\n'
        f"<title>{e(title)}</title>\n"
        f'<link rel="stylesheet" type="text/css" href="{e(erddap_url)}/images/erddap2.css">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n</head>\n<body>\n'
        f'<div class="banner"><a href="{e(erddap_url)}/index.html">ERDDAP-compatible data server</a></div>\n'
        f"<h1 class=\"N\">{trail}</h1>\n{body}\n</body>\n</html>\n"
    )


def index_page(catalog: Catalog, erddap_url: str) -> str:
    u = e(erddap_url)
    body = f"""
<p>This server offers {len(catalog.datasets)} tabular dataset(s) through an
ERDDAP-compatible API: pick a subset of a dataset and download it in the file format you need.
<ul>
<li><a href="{u}/info/index.html?page=1&amp;itemsPerPage=1000">View a list of all datasets</a>
<li><a href="{u}/tabledap/index.html?page=1&amp;itemsPerPage=1000">tabledap datasets</a>
 (<a href="{u}/tabledap/documentation.html">documentation</a>)
<li><a href="{u}/search/index.html?page=1&amp;itemsPerPage=1000&amp;searchFor=">Full text search</a>
<li><a href="{u}/categorize/index.html">Search by category</a>
<li><a href="{u}/tabledap/allDatasets.html">The <kbd>allDatasets</kbd> table</a>
</ul>
<form action="{u}/search/index.html" method="get">
<input type="hidden" name="page" value="1"><input type="hidden" name="itemsPerPage" value="1000">
<input type="text" name="searchFor" size="40" placeholder="Search datasets"> <input type="submit" value="Search">
</form>"""
    return page("ERDDAP", body, erddap_url)


def linked_dataset_table(table: ResultTable, erddap_url: str) -> str:
    """The dataset list as HTML, with links (ERDDAP's makeHtmlDatasetTable, simplified)."""
    get = lambda n: table.col(n).values.tolist()  # noqa: E731
    rows = ['<table class="erd commonBGColor">', "<tr><th>tabledap<th>Subset<th>Make A Graph"
            "<th>files<th>Title<th>Summary<th>Info<th>Background Info<th>Institution<th>Dataset ID</tr>"]
    link = lambda href, text: f'<a href="{e(href)}">{e(text)}</a>' if href else ""  # noqa: E731
    for td, sub, mag, files, title, summ, info, bg, inst, did in zip(
            get("tabledap"), get("Subset"), get("Make A Graph"), get("files"), get("Title"),
            get("Summary"), get("Info"), get("Background Info"), get("Institution"),
            get("Dataset ID")):
        rows.append(
            f"<tr><td>{link(td + '.html' if td else '', 'data')}<td>{link(sub, 'set')}"
            f"<td>{link(mag, 'graph')}<td>{link(files, 'files')}<td>{e(title)}"
            f'<td><span title="{e(summ)}">Summary</span>'
            f"<td>{link(info.rsplit('/index', 1)[0] + '/index.html', 'M')}"
            f"<td>{link(bg, 'background')}<td>{e(inst)}<td>{e(did)}</tr>")
    rows.append("</table>")
    return "\n".join(rows)


def info_page(ds: Dataset, table: ResultTable, erddap_url: str) -> str:
    u = e(erddap_url)
    did = e(ds.dataset_id)
    head = (f"<p><b>{e(ds.title)}</b><br><span class=\"small\">Institution: {e(ds.institution)} "
            f"&nbsp; Dataset ID: {did}</span>\n"
            f'<p><a href="{u}/tabledap/{did}.html">Data Access Form</a> | '
            f'<a href="{u}/tabledap/{did}.subset">Subset</a> | '
            f'<a href="{u}/tabledap/{did}.graph">Make A Graph</a> | '
            f'<a href="{u}/files/{did}/">Files</a>\n<p>')
    return page(f"ERDDAP - Information about {ds.title}", head + html_table(table, False, False),
                erddap_url, [("info", f"{erddap_url}/info/index.html"), (ds.dataset_id, "")])


def _file_type_options(kinds: tuple[str, ...], default: str) -> str:
    out = []
    for name, (_, kind, desc) in FILE_TYPES.items():
        if kind in kinds and name not in NOT_IMPLEMENTED:
            sel = " selected" if name == default else ""
            out.append(f'<option value="{name}"{sel}>{name} - {e(desc)}</option>')
    return "\n".join(out)


_OPS = ("=", "!=", "=~", "<=", ">=", "<", ">")

_FORM_JS = """
function pe(s){return encodeURIComponent(s).replace(/%2C/g,',').replace(/%3A/g,':');}
function buildQuery(){
  var d=document, vars=[], q='';
  d.querySelectorAll('input.dv:checked').forEach(function(c){vars.push(c.value);});
  META.forEach(function(v,i){
    for(var k=0;k<2;k++){
      var val=d.getElementById('val'+k+'_'+i).value.trim();
      if(val==='') continue;
      var op=d.getElementById('op'+k+'_'+i).value;
      if((v.string||op==='=~') && val.charAt(0)!=='"') val='"'+val.replace(/\\\\/g,'\\\\\\\\').replace(/"/g,'\\\\"')+'"';
      q+='&'+v.name+pe(op)+pe(val);
    }
  });
  if(d.getElementById('distinct')&&d.getElementById('distinct').checked) q+='&distinct()';
  var ob=d.getElementById('orderByFn'), obv=d.getElementById('orderByVars');
  if(ob&&ob.value&&obv.value.trim()) q+='&'+ob.value+'(%22'+pe(obv.value.trim())+'%22)';
  return vars.join(',')+q;
}
function dataUrl(){return BASE+document.getElementById('fileType').value+'?'+buildQuery();}
function showUrl(){document.getElementById('url').value=dataUrl();}
function go(){window.location=dataUrl();}
"""


def data_access_form(ds: Dataset, erddap_url: str) -> str:
    """tabledap's .html page: choose variables, constraints and a file type."""
    u, did = e(erddap_url), e(ds.dataset_id)
    meta, rows = [], []
    for i, v in enumerate(ds.variables):
        attrs = ds.var_attrs(v)
        meta.append({"name": v.name, "string": v.is_string})
        units = attrs.get("units")
        rng = attrs.get("actual_range")
        lo = hi = ""
        if rng and not v.is_string:
            if v.is_time:
                from .timeutil import epoch_to_iso

                lo, hi = (epoch_to_iso(float(x)) for x in rng.values)
            else:
                lo, hi = [s.strip() for s in attr_value_string(rng).split(",")]
        label = v.name + (" (UTC)" if v.is_time else (f" ({units.as_str()})" if units else ""))
        tip = "\n".join(f"{k}: {attr_value_string(a)}" for k, a in sorted_attrs(attrs))

        def ops(k: int, default: str) -> str:
            return (f'<select id="op{k}_{i}">' + "".join(
                f'<option{" selected" if o == default else ""}>{e(o)}</option>' for o in _OPS)
                + "</select>")

        rows.append(
            f'<tr><td><label title="{e(tip)}"><input type="checkbox" class="dv" value="{e(v.name)}" '
            f"checked> {e(label)}</label>"
            f'<td>{ops(0, "=" if v.is_string else ">=")} <input type="text" id="val0_{i}" size="22" '
            f'value="{e(lo) if v.is_time else ""}">'
            f'<td>{ops(1, "<=")} <input type="text" id="val1_{i}" size="22" '
            f'value="{e(hi) if v.is_time else ""}">'
            f'<td class="small">{e(lo)}<td class="small">{e(hi)}</tr>')
    order_fns = "".join(f"<option>{f}</option>" for f in (
        "", "orderBy", "orderByDescending", "orderByClosest", "orderByCount", "orderByLimit",
        "orderByMax", "orderByMin", "orderByMinMax", "orderByMean", "orderBySum"))
    body = f"""
<p><b>{e(ds.title)}</b><br><span class="small">Institution: {e(ds.institution)} &nbsp;
Dataset ID: {did}</span><br>
<a href="{u}/info/{did}/index.html">Information</a> |
<a href="{u}/tabledap/{did}.subset">Subset</a> |
<a href="{u}/tabledap/{did}.graph">Make A Graph</a> |
<a href="{u}/files/{did}/">Files</a>
<form onsubmit="return false">
<table class="erd commonBGColor">
<tr><th>Variable <label class="small"><input type="checkbox" checked
 onclick="document.querySelectorAll('input.dv').forEach(c=>c.checked=this.checked)"> all</label>
<th>Optional Constraint #1<th>Optional Constraint #2<th>Minimum<th>Maximum</tr>
{''.join(rows)}
</table>
<p><b>Server-side functions</b><br>
<label><input type="checkbox" id="distinct"> distinct()</label> &nbsp;
<select id="orderByFn">{order_fns}</select>
(&quot;<input type="text" id="orderByVars" size="30" placeholder="e.g. station,time">&quot;)
<p><b>File type:</b> <select id="fileType">
{_file_type_options(("data", "meta"), ".htmlTable")}
</select>
<p><input type="button" value="Just generate the URL:" onclick="showUrl()">
<input type="text" id="url" size="80" readonly>
<p><input type="button" value="Submit" onclick="go()">
<span class="small">(Please be patient. It may take a while to get the data.)</span>
</form>
<script>
var BASE={json.dumps(f"{erddap_url}/tabledap/{ds.dataset_id}")};
var META={json.dumps(meta)};
{_FORM_JS}
</script>
<h2>The Dataset Attribute Structure (.das) for this Dataset</h2>
<p><a href="{u}/tabledap/{did}.das">{did}.das</a>
<h2>Using tabledap to Request Data and Graphs from Tabular Datasets</h2>
<p>See the <a href="{u}/tabledap/documentation.html">tabledap documentation</a>."""
    return page(f"ERDDAP - {ds.title} - Data Access Form", body, erddap_url,
                [("tabledap", f"{erddap_url}/tabledap/index.html"), (ds.dataset_id, "")])


def subset_form(ds: Dataset, erddap_url: str, distinct: ResultTable | None,
                selected: dict[str, str], preview_html: str, count: int | None) -> str:
    """tabledap's .subset page: pick values of the subsetVariables (faceted search)."""
    u, did = e(erddap_url), e(ds.dataset_id)
    if not ds.subset_variables or distinct is None:
        body = "<p>This dataset has no <kbd>subsetVariables</kbd>, so .subset isn't available."
        return page(f"ERDDAP - {ds.title} - Subset", body, erddap_url)
    from .writers.base import sv_cells, time_strings

    selects = []
    for c in distinct.columns:
        if c.is_time:
            vals = time_strings(c)
        elif c.is_string:
            vals = c.values.tolist()
        else:
            vals = sv_cells(c, False)
        uniq = sorted(set(vals), key=lambda s: (s.lower(), s))
        cur = selected.get(c.name, "")
        opts = '<option value="">(ANY)</option>' + "".join(
            f'<option value="{e(v)}"{" selected" if v == cur else ""}>{e(v)}</option>' for v in uniq)
        selects.append(f'<tr><td>{e(c.name)}<td>= <select name="{e(c.name)}" '
                       f'onchange="this.form.submit()">{opts}</select>'
                       f'<td class="small">{len(uniq)} option(s)</tr>')
    constraint = "".join(
        "&" + name + "=" + (json.dumps(val) if ds.var(name).is_string else val)
        for name, val in selected.items())
    from urllib.parse import quote

    q = quote(constraint, safe="&=,:")
    body = f"""
<p><b>{e(ds.title)}</b><br><span class="small">Dataset ID: {did}</span><br>
<a href="{u}/info/{did}/index.html">Information</a> |
<a href="{u}/tabledap/{did}.html">Data Access Form</a> |
<a href="{u}/tabledap/{did}.graph">Make A Graph</a>
<h2>Select a subset</h2>
<form method="get" action="{u}/tabledap/{did}.subset">
<table class="erd commonBGColor">{''.join(selects)}</table>
<noscript><input type="submit" value="Update"></noscript>
</form>
<p>{'' if count is None else f'{count} matching combination(s). '}
Download the matching data:
<a href="{u}/tabledap/{did}.csv?{e(q)}">.csv</a> |
<a href="{u}/tabledap/{did}.json?{e(q)}">.json</a> |
<a href="{u}/tabledap/{did}.nc?{e(q)}">.nc</a> |
<a href="{u}/tabledap/{did}.htmlTable?{e(q)}">.htmlTable</a> |
<a href="{u}/tabledap/{did}.html">more options</a>
<h2>Distinct values of the subset variables</h2>
{preview_html}"""
    return page(f"ERDDAP - {ds.title} - Subset", body, erddap_url,
                [("tabledap", f"{erddap_url}/tabledap/index.html"), (ds.dataset_id, "")])


def graph_form(ds: Dataset, erddap_url: str, query: str) -> str:
    """tabledap's .graph page: choose axes and see the image."""
    u, did = e(erddap_url), e(ds.dataset_id)
    numeric = [v.name for v in ds.variables if v.is_numeric]
    if len(numeric) < 2:
        return page("Make A Graph", "<p>This dataset needs at least 2 numeric variables to make "
                    "a graph.", erddap_url)
    default_x = "time" if "time" in numeric else numeric[0]
    default_y = next(n for n in numeric if n not in (default_x, "latitude", "longitude")) \
        if any(n not in (default_x, "latitude", "longitude") for n in numeric) else numeric[1]
    opts = lambda cur, blank=False: ('<option value=""></option>' if blank else "") + "".join(  # noqa: E731
        f'<option{" selected" if n == cur else ""}>{e(n)}</option>' for n in numeric)
    body = f"""
<p><b>{e(ds.title)}</b><br><span class="small">Dataset ID: {did}</span><br>
<a href="{u}/info/{did}/index.html">Information</a> |
<a href="{u}/tabledap/{did}.html">Data Access Form</a> |
<a href="{u}/tabledap/{did}.subset">Subset</a>
<form onsubmit="draw();return false">
<table class="erd commonBGColor">
<tr><td>Graph Type<td><select id="draw"><option>linesAndMarkers</option><option>lines</option>
<option>markers</option><option>sticks</option></select></tr>
<tr><td>X Axis<td><select id="x">{opts(default_x)}</select></tr>
<tr><td>Y Axis<td><select id="y">{opts(default_y)}</select></tr>
<tr><td>Color<td><select id="c">{opts("", True)}</select> <span class="small">(markers only)</span></tr>
<tr><td>Constraints<td><input type="text" id="con" size="60"
 placeholder='e.g. &amp;station="A1"&amp;time&gt;=2024-01-01' value="{e(query)}"></tr>
</table>
<p><input type="submit" value="Redraw the Graph">
<a id="link" href="#">image URL</a> | <a id="dl" href="#">data as .csv</a>
</form>
<p><img id="img" alt="graph" style="border:1px solid #999;max-width:100%">
<script>
var BASE={json.dumps(f"{erddap_url}/tabledap/{ds.dataset_id}")};
function draw(){{
  var d=document, v=[d.getElementById('x').value,d.getElementById('y').value], c=d.getElementById('c').value;
  if(c) v.push(c);
  var con=d.getElementById('con').value.trim(); if(con && con.charAt(0)!='&') con='&'+con;
  con=con.split('&').map(function(p){{return p.replace(/[<>"]/g,encodeURIComponent);}}).join('&');
  var q=v.join(',')+con, g='&.draw='+(c?'markers':d.getElementById('draw').value);
  d.getElementById('img').src=BASE+'.largePng?'+q+g;
  d.getElementById('link').href=BASE+'.png?'+q+g;
  d.getElementById('dl').href=BASE+'.csv?'+q;
}}
draw();
</script>"""
    return page(f"ERDDAP - {ds.title} - Make A Graph", body, erddap_url,
                [("tabledap", f"{erddap_url}/tabledap/index.html"), (ds.dataset_id, "")])


def documentation_page(erddap_url: str) -> str:
    u = e(erddap_url)
    rows = "".join(
        f"<tr><td>{name}<td>{e(desc)}"
        f"{' <i>(not implemented on this server)</i>' if name in NOT_IMPLEMENTED else ''}</tr>"
        for name, (_, _, desc) in FILE_TYPES.items())
    body = f"""
<h2>tabledap request URLs</h2>
<p><kbd>{u}/tabledap/<i>datasetID</i>.<i>fileType</i>{{?<i>query</i>}}</kbd>
<p>The query is a comma-separated list of variables, followed by zero or more constraints and
server-side functions, each starting with <kbd>&amp;</kbd>. For example:<br>
<kbd>{u}/tabledap/<i>datasetID</i>.csv?time,latitude,longitude,temperature&amp;time&gt;=2024-01-01&amp;temperature&lt;10</kbd>
<ul>
<li>Constraint operators: <kbd>= != &lt; &lt;= &gt; &gt;= =~</kbd> (<kbd>=~</kbd> is a regular expression match).
<li>String values go in double quotes: <kbd>&amp;station="A1"</kbd>.
<li>Times are ISO 8601 (<kbd>2024-01-31T12:00:00Z</kbd>), seconds since 1970, or relative:
 <kbd>now-7days</kbd>, <kbd>max(time)-1month</kbd>.
<li>Functions: <kbd>distinct()</kbd>, <kbd>orderBy("a,b")</kbd>, <kbd>orderByDescending</kbd>,
 <kbd>orderByMax</kbd>, <kbd>orderByMin</kbd>, <kbd>orderByMinMax</kbd>, <kbd>orderByClosest</kbd>,
 <kbd>orderByLimit</kbd>, <kbd>orderByCount</kbd>, <kbd>orderByMean</kbd>, <kbd>orderBySum</kbd>.
<li>Percent-encode special characters in the query.
</ul>
<h2>File types</h2>
<table class="erd commonBGColor"><tr><th>fileType<th>Description</tr>{rows}</table>
<p>The full ERDDAP tabledap documentation applies:
<a href="https://coastwatch.pfeg.noaa.gov/erddap/tabledap/documentation.html">ERDDAP tabledap documentation</a>."""
    return page("ERDDAP - tabledap Documentation", body, erddap_url,
                [("tabledap", f"{erddap_url}/tabledap/index.html"), ("documentation", "")])
