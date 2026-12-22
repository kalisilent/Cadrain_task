"""Generate a local self-contained aggregate report. No images, predictions or OCR text."""
from html import escape
from pathlib import Path
import argparse,json,os

def pct(metric):
    return '—' if not metric['total'] else f"{metric['percent']:.2f}%"

def detail(metric):
    return f"{pct(metric)} · {metric['count']:,} / {metric['total']:,}"

def report(run,r):
    html=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Redaction evaluation</title><style>
body{background:#f3f6fa;color:#152c41;font:16px/1.5 system-ui;margin:4% auto;width:min(94%,980px)}
section{background:white;border:1px solid #cfdae4;padding:1.3rem;margin:1rem 0;border-radius:.65rem}
h1,h2{line-height:1.15}h2{font-size:1.2rem}small{color:#405771}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:1rem}
b{display:block;font-size:1.85rem}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:.55rem;border-bottom:1px solid #dee5ec;text-align:right}th:first-child{text-align:left}
.warn{border-left:5px solid #ab4b1b;padding-left:1rem}section{overflow:auto}
</style><body><small>LOCAL EVALUATION &nbsp; / &nbsp; SCREENSHOT MASKS</small><h1>How much private information did the masks cover?</h1>''']
    mode='Compact' if run.get('compact') else 'Full'
    html.append(f"<p>{r['frames']:,} screens · {r['withheld']} withheld ({r['positive_withheld']} with private data) · Vision model {escape(run['model'])} · {mode} CPU</p>")
    html.append('<p class="warn">Rates use completed outputs only. Review any withheld frames separately. Results apply only to the labelled inputs. Synthetic screens can overstate performance on real desktops.</p><section class="grid">')
    for k,label in [('full_zero_leak','Sensitive screens fully covered'),('full_regions','Private rectangles fully covered'),('oversmash_clean','Clean screens masked in error')]:
        m=r[k]
        html.append(f"<div>{label}<b>{pct(m)}</b>{m['count']:,} of {m['total']:,}</div>")
    html.append('</section><section><h2>Coverage by category</h2><p>Each row counts labelled rectangles or screens containing that category. A screen can appear in multiple rows.</p><table><tr><th>Category</th><th>Full rectangle</th><th>Matched at IoU ≥ 0.30</th><th>All of category covered</th></tr>')
    for k,v in sorted(r['classes'].items(),key=lambda kv:kv[1]['full']['percent']):
        html.append('<tr><th>'+escape(k)+'</th>'+''.join('<td>'+detail(v[i])+'</td>' for i in ['full','matched','full_screens'])+'</tr>')
    html.append('</table></section><section><h2>Completely missed regions</h2>')
    html.append(f"<p>{detail(r['screens_with_untouched'])} sensitive screens had at least one labelled region with no mask overlap. Across all labelled regions the proportion was {detail(r['untouched_regions'])}.</p><table>")
    for k,v in sorted(r['classes'].items(),key=lambda kv:-kv[1]['untouched']['percent']):
        html.append('<tr><th>'+escape(k)+'</th><td>'+detail(v['untouched'])+'</td></tr>')
    html.append('</table></section><section><h2>Other checks</h2><table>')
    for k,label in [('iou30_zero_leak','All regions matched on a sensitive screen'),('matched_regions','Regions matched at IoU ≥ 0.30'),('visible_target_pixels','Labelled pixels left visible'),('oversmash_pixels','Pixels masked outside labels / all unlabelled pixels'),('reference_zero_leak','Paired sensitive screens with every changed pixel hidden'),('reference_visible','Changed pixels still visible on paired screens')]:
        html.append(f'<tr><th>{label}</th><td>{detail(r[k])}</td></tr>')
    html.append('</table><p>Overlap can leave readable characters. Complete rectangle coverage can fail on blank margins. Paired renders test changed pixels only. A dash means there were no eligible observations.</p></section>')
    html.append(f"<section><h2>Processing time</h2>Model setup took {run['init_s']:.2f} seconds. First frame took {r['first_ms']} ms.<table><tr><th>After first frame</th><th>p50 ms</th><th>p95 ms</th><th>p99 ms</th></tr>")
    for k,label in [('warm_ms','Total'),('warm_input_ms','OCR or trace input'),('warm_fusion_ms','Detection, fusion and painting')]:
        v=r[k]
        if v: html.append(f"<tr><th>{label} ({v['n']})</th><td>{v['p50']}</td><td>{v['p95']}</td><td>{v['p99']}</td></tr>")
    html.append('</table><p>Includes native OCR startup when used. Excludes reading the PNG, scoring and writing files. Each percentile is calculated separately.</p></section></body></html>')
    return ''.join(html)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('run',type=Path)
    folder=p.parse_args().run
    if os.name=='nt' and folder.resolve().drive.upper()!='D:': p.error('Use D: for reports')
    html=report(*[json.loads((folder/name).read_bytes()) for name in ('run.json','summary.json')])
    (folder/'report.html').write_text(html,encoding='utf8')
