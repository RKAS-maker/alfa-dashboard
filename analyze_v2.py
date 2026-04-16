"""ALFA Performance Analysis Dashboard v2"""
import pandas as pd
import sys, os, json
from datetime import datetime
from collections import defaultdict

PRESENT_CODES = {'P10', 'P8', 'P5'}
CUTOFF = pd.Timestamp('2026-03-01')


def parse_excel(fp):
    raw = pd.read_excel(fp, sheet_name='Sheet1', header=None)
    row0 = raw.iloc[0]
    data = raw.iloc[2:].reset_index(drop=True)
    wbs = [{'lbl': val, 'ss': i} for i, val in enumerate(row0)
           if isinstance(val, str) and val.startswith('Week')]
    weeks = []
    for idx, wb in enumerate(wbs):
        ss = wb['ss']
        ds = 13 if idx == 0 else wbs[idx-1]['ss'] + 6
        weeks.append({'lbl': wb['lbl'], 'days': list(range(ds, ss)), 'cs_idx': ss + 5})
    return data, weeks


def extract(data, weeks):
    result = []
    for wk in weeks:
        recs = []
        for _, row in data.iterrows():
            ec = row.iloc[0]
            if pd.isna(ec) or str(ec).strip() == '':
                continue
            daily = [str(row.iloc[d]).strip() if not pd.isna(row.iloc[d]) else ''
                     for d in wk['days']]
            pc = sum(1 for d in daily if d in PRESENT_CODES)
            snac = sum(1 for d in daily if d == 'SNA')
            snpc = sum(1 for d in daily if d == 'SNP')
            if pc >= 3: st = 'Power User'
            elif pc >= 1: st = 'Active'
            elif all(d in ('', '-', 'nan', 'NaT') for d in daily): st = 'Inactive'
            else: st = 'Risk'
            cs = str(row.iloc[wk['cs_idx']]).strip() if not pd.isna(row.iloc[wk['cs_idx']]) else ''
            try: doj = pd.Timestamp(row.iloc[3])
            except Exception: doj = pd.NaT
            dol = row.iloc[9]
            sep = not pd.isna(dol) and str(dol).strip() not in ('', 'nan', 'NaT')
            nj = doj >= CUTOFF if not pd.isna(doj) else False
            recs.append({'ec': str(ec).strip(),
                'name': str(row.iloc[2]).strip() if not pd.isna(row.iloc[2]) else '',
                'site': str(row.iloc[7]).strip() if not pd.isna(row.iloc[7]) else '',
                'agency': str(row.iloc[8]).strip() if not pd.isna(row.iloc[8]) else '',
                'dept': str(row.iloc[10]).strip() if not pd.isna(row.iloc[10]) else '',
                'bt': str(row.iloc[6]).strip() if not pd.isna(row.iloc[6]) else '',
                'pc': pc, 'snac': snac, 'snpc': snpc, 'st': st, 'cs': cs, 'nj': nj, 'sep': sep})
        result.append({'wk': wk['lbl'], 'recs': recs})
    return result


def cstats(recs):
    n = len(recs)
    if n == 0:
        return {'n':0,'pu':0,'ac':0,'ri':0,'pu_p':0.0,'ac_p':0.0,'ri_p':0.0,'ar':0.0,'snp_r':0.0,'ps':0,'snp':0}
    pu = sum(1 for r in recs if r['st'] == 'Power User')
    ac = sum(1 for r in recs if r['st'] == 'Active')
    ri = sum(1 for r in recs if r['st'] == 'Risk')
    ws = sum(1 for r in recs if r['pc'] >= 1)
    ps = sum(r['pc'] for r in recs)
    sn = sum(r['snpc'] for r in recs)
    return {'n':n,'pu':pu,'ac':ac,'ri':ri,
            'pu_p':round(pu/n*100,1),'ac_p':round(ac/n*100,1),'ri_p':round(ri/n*100,1),
            'ar':round(ws/n*100,1),'snp_r':round(sn/(ps+sn)*100,1) if ps+sn>0 else 0.0,
            'ps':ps,'snp':sn}

def summarize(wd):
    recs = wd['recs']
    act = [r for r in recs if r['cs'].lower() not in ('inactive','-','','nan')]
    new = [r for r in act if r['nj']]
    ext = [r for r in act if not r['nj']]
    avg = round((len(recs) + len(act)) / 2)
    return {'wk':wd['wk'],'avg':avg,'ap':len(act),'all':cstats(act),'new':cstats(new),'ext':cstats(ext)}

def agency_sum(wd):
    act = [r for r in wd['recs'] if r['cs'].lower() not in ('inactive','-','','nan')]
    ag = defaultdict(list)
    for r in act: ag[r['agency'] or 'Unknown'].append(r)
    return {a:{'all':cstats(rs),'new':cstats([r for r in rs if r['nj']]),'ext':cstats([r for r in rs if not r['nj']])} for a,rs in ag.items()}

def dept_sum(wd):
    act = [r for r in wd['recs'] if r['cs'].lower() not in ('inactive','-','','nan')]
    dp = defaultdict(list)
    for r in act: dp[r['dept'] or 'Unknown'].append(r)
    return {d:cstats(rs) for d,rs in dp.items()}

def detail_breakdown(all_wd):
    """Build Agency x Function x Business Title breakdown for last 3 weeks."""
    l3 = all_wd[-3:] if len(all_wd) >= 3 else all_wd
    l3_idx = len(all_wd) - len(l3)
    prev_wd = all_wd[l3_idx - 1] if l3_idx > 0 else None

    weeks_data = []
    for wd in l3:
        act = [r for r in wd['recs'] if r['cs'].lower() not in ('inactive', '-', '', 'nan')]
        groups = defaultdict(list)
        for r in act:
            key = (r['agency'] or 'Unknown', r['dept'] or 'Unknown', r['bt'] or 'Unknown')
            groups[key].append(r)
        week_groups = {}
        for key, recs in groups.items():
            week_groups[key] = {
                'n': len(recs),
                'pu': sum(1 for r in recs if r['st'] == 'Power User'),
                'ac': sum(1 for r in recs if r['st'] == 'Active'),
                'ri': sum(1 for r in recs if r['st'] == 'Risk'),
            }
        weeks_data.append({'wk': wd['wk'], 'groups': week_groups})

    prev_groups = {}
    if prev_wd:
        act = [r for r in prev_wd['recs'] if r['cs'].lower() not in ('inactive', '-', '', 'nan')]
        groups = defaultdict(list)
        for r in act:
            key = (r['agency'] or 'Unknown', r['dept'] or 'Unknown', r['bt'] or 'Unknown')
            groups[key].append(r)
        for key, recs in groups.items():
            prev_groups[key] = {
                'n': len(recs), 'pu': sum(1 for r in recs if r['st'] == 'Power User'),
                'ac': sum(1 for r in recs if r['st'] == 'Active'),
                'ri': sum(1 for r in recs if r['st'] == 'Risk'),
            }

    all_keys = sorted(set(k for wd in weeks_data for k in wd['groups'].keys()))
    return weeks_data, prev_groups, all_keys


def find_pu_exits(all_wd):
    """Find Power Users who exited or dropped to Risk."""
    exits = []
    if len(all_wd) < 2:
        return exits
    latest, prev = all_wd[-1], all_wd[-2]
    prev_pu = {r['ec']: r for r in prev['recs'] if r['st'] == 'Power User'
               and r['cs'].lower() not in ('inactive', '-', '', 'nan')}
    latest_map = {r['ec']: r for r in latest['recs']}
    for ec, pr in prev_pu.items():
        lr = latest_map.get(ec)
        if lr is None or lr['cs'].lower() in ('inactive', '') or lr['sep']:
            exits.append({'name': pr.get('name', ec), 'agency': pr['agency'],
                          'dept': pr['dept'], 'bt': pr['bt'], 'slots': pr['pc'], 'reason': 'Exited/Inactive'})
        elif lr['st'] == 'Risk':
            exits.append({'name': lr.get('name', ec), 'agency': lr['agency'],
                          'dept': lr['dept'], 'bt': lr['bt'], 'slots': pr['pc'], 'reason': 'Dropped to Risk (0 slots)'})
    return exits



def calc_depletion(all_wd):

    res = []
    for wd in all_wd:
        dep = [r for r in wd['recs'] if r['cs'].lower() == 'inactive' and r['sep']]
        reasons, by_ag = defaultdict(int), defaultdict(int)
        for r in dep:
            if r['snpc'] >= 3: reasons['SNP 3+'] += 1
            elif r['pc'] == 0 and r['snac'] > 0: reasons['Zero engagement'] += 1
            elif r['pc'] == 0: reasons['No activity'] += 1
            else: reasons['Other'] += 1
            by_ag[r['agency']] += 1
        res.append({'wk':wd['wk'],'cnt':len(dep),'reasons':dict(reasons),'by_ag':dict(by_ag)})
    return res

def calc_insights(sums, ag_sums, deps):
    w, i = [], []
    if len(sums) < 2: return w, i
    L, P = sums[-1], sums[-2]
    lo, po = L['all'], P['all']
    d = lo['pu_p'] - po['pu_p']
    if d > 0: w.append("Power User %% up %.1fpp (%.1f%% to %.1f%%)" % (d, po['pu_p'], lo['pu_p']))
    elif d < -3: i.append("Power User %% down %.1fpp to %.1f%%" % (abs(d), lo['pu_p']))
    d = lo['ri_p'] - po['ri_p']
    if d < 0: w.append("Risk reduced %.1fpp (%.1f%% to %.1f%%)" % (abs(d), po['ri_p'], lo['ri_p']))
    elif d > 3: i.append("Risk up %.1fpp to %.1f%%" % (d, lo['ri_p']))
    if lo['ar'] >= 70: w.append("Activity rate healthy at %.1f%%" % lo['ar'])
    elif lo['ar'] < 50: i.append("Activity rate low at %.1f%%" % lo['ar'])
    if lo['snp_r'] > 10: i.append("SNP rate high at %.1f%%" % lo['snp_r'])
    elif lo['snp_r'] <= 5: w.append("SNP rate controlled at %.1f%%" % lo['snp_r'])
    la = ag_sums[-1] if ag_sums else {}
    best = max(la.items(), key=lambda x: x[1]['all']['pu_p'], default=None)
    worst = max(la.items(), key=lambda x: x[1]['all']['ri_p'], default=None)
    if best and best[1]['all']['pu_p'] > 40: w.append("Top agency: %s at %.1f%% PU" % (best[0], best[1]['all']['pu_p']))
    if worst and worst[1]['all']['ri_p'] > 40: i.append("Agency concern: %s at %.1f%% Risk" % (worst[0], worst[1]['all']['ri_p']))
    if deps and deps[-1]['cnt'] > 0:
        dp = deps[-1]
        tr = max(dp['reasons'].items(), key=lambda x: x[1], default=('N/A', 0))
        i.append("%d depleted in %s: %s (%d)" % (dp['cnt'], dp['wk'], tr[0], tr[1]))
    if L['new']['n'] > 0 and L['new']['ri_p'] > 50: i.append("New cohort risk at %.1f%%" % L['new']['ri_p'])
    if L['ext']['n'] > 0 and L['ext']['ri_p'] > 40: i.append("Existing pool risk at %.1f%%" % L['ext']['ri_p'])
    return w, i

def _ta(c, p):
    d = c - p
    if d > 0: return '<span style="color:#22c55e">&#9650;+%.1f</span>' % d
    elif d < 0: return '<span style="color:#ef4444">&#9660;%.1f</span>' % d
    return '<span style="color:#94a3b8">-</span>'

def _tai(c, p):
    d = c - p
    if d < 0: return '<span style="color:#22c55e">&#9660;%.1f</span>' % d
    elif d > 0: return '<span style="color:#ef4444">&#9650;+%.1f</span>' % d
    return '<span style="color:#94a3b8">-</span>'

def _badge(val, g, w, inv=False):
    cls = ('bg' if val <= g else ('by' if val <= w else 'br')) if inv else ('bg' if val >= g else ('by' if val >= w else 'br'))
    return '<span class="b %s">%.1f%%</span>' % (cls, val)


def build_html(site, sums, ag_sums, dept_sums, deps, well, improve, detail_data=None, pu_exits=None):
    now = datetime.now().strftime('%d-%b-%Y %H:%M')
    wks = [s['wk'] for s in sums]
    L = sums[-1]
    P = sums[-2] if len(sums) >= 2 else L
    lo, po = L['all'], P['all']

    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template.html')
    with open(tpl_path, 'r', encoding='utf-8') as f:
        tpl = f.read()

    subtitle = '%s | %s | %s to %s | Activity Rate = Associates with 1+ slot / Active Pool' % (site, now, wks[0], wks[-1])

    # KPI
    kpi = '<div class="kpi-row">'
    kpi += '<div class="kpi"><div class="v">%d</div><div class="l">Avg Pool</div><div class="t">%s vs %s</div></div>' % (L['avg'], _ta(L['avg'], P['avg']), P['wk'])
    kpi += '<div class="kpi"><div class="v">%d</div><div class="l">Active Pool</div><div class="t">New:%d | Ext:%d</div></div>' % (L['ap'], L['new']['n'], L['ext']['n'])
    kpi += '<div class="kpi"><div class="v" style="color:#22c55e">%.1f%%</div><div class="l">Power Users</div><div class="t">%spp vs %s</div></div>' % (lo['pu_p'], _ta(lo['pu_p'], po['pu_p']), P['wk'])
    kpi += '<div class="kpi"><div class="v" style="color:#3b82f6">%.1f%%</div><div class="l">Active Users</div><div class="t">%spp vs %s</div></div>' % (lo['ac_p'], _ta(lo['ac_p'], po['ac_p']), P['wk'])
    kpi += '<div class="kpi"><div class="v" style="color:#ef4444">%.1f%%</div><div class="l">Risk Users</div><div class="t">%spp vs %s</div></div>' % (lo['ri_p'], _tai(lo['ri_p'], po['ri_p']), P['wk'])
    kpi += '<div class="kpi"><div class="v" style="color:#f59e0b">%.1f%%</div><div class="l">Activity Rate</div><div class="t">%spp vs %s</div></div>' % (lo['ar'], _ta(lo['ar'], po['ar']), P['wk'])
    kpi += '<div class="kpi"><div class="v" style="color:#ef4444">%.1f%%</div><div class="l">SNP Rate</div><div class="t">%spp vs %s</div></div>' % (lo['snp_r'], _tai(lo['snp_r'], po['snp_r']), P['wk'])
    kpi += '</div>'

    # Insights
    ww_li = ''.join('<li>%s</li>' % x for x in well) if well else '<li>No significant positive trends</li>'
    ti_li = ''.join('<li>%s</li>' % x for x in improve) if improve else '<li>No critical concerns</li>'
    ins = '<div class="ins-row">'
    ins += '<div class="ins good"><h3 style="color:#86efac">What Went Well (%s vs %s)</h3><ul>%s</ul></div>' % (L['wk'], P['wk'], ww_li)
    ins += '<div class="ins bad"><h3 style="color:#fca5a5">What to Improve (%s)</h3><ul>%s</ul></div>' % (L['wk'], ti_li)
    ins += '</div>'

    # Comparison last 4 weeks - multi-column: All Pool | Existing Pool | New Pool per week
    l4 = sums[-4:] if len(sums) >= 4 else sums
    nw = len(l4)
    # Header row 1: Metrics + Week spans (each week spans 3 cols)
    h1 = '<th rowspan="2" style="vertical-align:bottom">Metrics</th>'
    for s in l4:
        h1 += '<th colspan="3" style="text-align:center;border-left:2px solid #475569">%s</th>' % s['wk']
    # Header row 2: All Pool | Existing Pool | New Pool repeated
    h2 = ''
    for _ in l4:
        h2 += '<th style="border-left:2px solid #475569">All Pool</th><th>Existing Pool</th><th>New Pool</th>'

    # Map l4 indices back to full sums indices so each week can find its predecessor
    all_sums_idx = []
    for s in l4:
        for i, fs in enumerate(sums):
            if fs['wk'] == s['wk']:
                all_sums_idx.append(i)
                break

    def _fmt_cell(count, pct, prev_pct, positive_is_good, has_border):
        """Format: count in colored badge + arrow with WoW change %."""
        bdr = 'border-left:2px solid #475569;' if has_border else ''
        if prev_pct is None:
            return '<td style="%s"><span class="b by">%d</span></td>' % (bdr, count)
        diff = round(pct - prev_pct, 1)
        if diff == 0:
            return '<td style="%s"><span class="b by">%d</span><br><span style="color:#94a3b8;font-size:10px">&#8212;0.0</span></td>' % (bdr, count)
        good = (diff > 0) if positive_is_good else (diff < 0)
        bcls = 'bg' if good else 'by'
        if diff > 0:
            acol = '#22c55e' if positive_is_good else '#f59e0b'
            arrow = '<br><span style="color:%s;font-size:10px">&#9650;+%.1f</span>' % (acol, diff)
        else:
            acol = '#22c55e' if not positive_is_good else '#f59e0b'
            arrow = '<br><span style="color:%s;font-size:10px">&#9660;%.1f</span>' % (acol, diff)
        return '<td style="%s"><span class="b %s">%d</span>%s</td>' % (bdr, bcls, count, arrow)

    def _fmt_cell_pct_change(count, prev_count, positive_is_good, has_border):
        """Format: count in colored badge + arrow with % change from previous value."""
        bdr = 'border-left:2px solid #475569;' if has_border else ''
        if prev_count is None:
            return '<td style="%s"><span class="b by">%d</span></td>' % (bdr, count)
        if prev_count == 0:
            if count == 0:
                return '<td style="%s"><span class="b by">%d</span><br><span style="color:#94a3b8;font-size:10px">&#8212;0.0%%</span></td>' % (bdr, count)
            return '<td style="%s"><span class="b bg">%d</span><br><span style="color:#22c55e;font-size:10px">&#9650;New</span></td>' % (bdr, count)
        pct_change = round((count - prev_count) / prev_count * 100, 1)
        if pct_change == 0:
            return '<td style="%s"><span class="b by">%d</span><br><span style="color:#94a3b8;font-size:10px">&#8212;0.0%%</span></td>' % (bdr, count)
        good = (pct_change > 0) if positive_is_good else (pct_change < 0)
        bcls = 'bg' if good else 'by'
        if pct_change > 0:
            acol = '#22c55e' if positive_is_good else '#f59e0b'
            arrow = '<br><span style="color:%s;font-size:10px">&#9650;+%.1f%%</span>' % (acol, pct_change)
        else:
            acol = '#22c55e' if not positive_is_good else '#f59e0b'
            arrow = '<br><span style="color:%s;font-size:10px">&#9660;%.1f%%</span>' % (acol, pct_change)
        return '<td style="%s"><span class="b %s">%d</span>%s</td>' % (bdr, bcls, count, arrow)

    def cr4(label, fn_all, fn_ext, fn_new):
        row = '<tr><td>%s</td>' % label
        for idx, s in enumerate(l4):
            row += '<td style="border-left:2px solid #475569">%s</td><td>%s</td><td>%s</td>' % (fn_all(s), fn_ext(s), fn_new(s))
        return row + '</tr>'

    def cr4_hl(label, key, pct_key, positive_is_good=True):
        """Highlighted row: count in badge + WoW pp change arrow."""
        row = '<tr><td>%s</td>' % label
        for idx, s in enumerate(l4):
            si = all_sums_idx[idx]
            prev = sums[si - 1] if si > 0 else None
            for ci, cohort in enumerate(['all', 'ext', 'new']):
                count = s[cohort][key]
                pct = s[cohort][pct_key]
                pp = prev[cohort][pct_key] if prev else None
                row += _fmt_cell(count, pct, pp, positive_is_good, ci == 0)
        return row + '</tr>'

    def cr4_abs(label, key, positive_is_good=True):
        """Highlighted row for absolute values: count in badge + % change arrow."""
        row = '<tr><td>%s</td>' % label
        for idx, s in enumerate(l4):
            si = all_sums_idx[idx]
            prev = sums[si - 1] if si > 0 else None
            for ci, cohort in enumerate(['all', 'ext', 'new']):
                count = s[cohort][key]
                pc = prev[cohort][key] if prev else None
                row += _fmt_cell_pct_change(count, pc, positive_is_good, ci == 0)
        return row + '</tr>'

    def cr4_pct(label, key, positive_is_good=True):
        """Percentage row: show value + WoW change arrow (no badge)."""
        row = '<tr><td>%s</td>' % label
        for idx, s in enumerate(l4):
            si = all_sums_idx[idx]
            prev = sums[si - 1] if si > 0 else None
            for ci, cohort in enumerate(['all', 'ext', 'new']):
                val = s[cohort][key]
                pv = prev[cohort][key] if prev else None
                bdr = 'border-left:2px solid #475569;' if ci == 0 else ''
                if pv is None:
                    row += '<td style="%s">%.1f%%</td>' % (bdr, val)
                else:
                    diff = round(val - pv, 1)
                    if diff == 0:
                        row += '<td style="%s">%.1f%%</td>' % (bdr, val)
                    elif diff > 0:
                        acol = '#22c55e' if positive_is_good else '#f59e0b'
                        row += '<td style="%s">%.1f%% <span style="color:%s;font-size:10px">&#9650;+%.1f</span></td>' % (bdr, val, acol, diff)
                    else:
                        acol = '#22c55e' if not positive_is_good else '#f59e0b'
                        row += '<td style="%s">%.1f%% <span style="color:%s;font-size:10px">&#9660;%.1f</span></td>' % (bdr, val, acol, diff)
        return row + '</tr>'

    comp = '<div class="sec"><h2>Week-over-Week Comparison (Last %d Weeks)</h2>' % nw
    comp += '<div style="font-size:11px;color:#94a3b8;margin-bottom:10px">Existing Pool: DOJ &lt; 1-Mar-2026 | New Pool: DOJ &gt;= 1-Mar-2026</div>'
    comp += '<table class="ct" style="font-size:11px"><thead>'
    comp += '<tr>%s</tr><tr>%s</tr>' % (h1, h2)
    comp += '</thead><tbody>'
    comp += cr4_abs('Pool', 'n', positive_is_good=True)
    comp += cr4_hl('Power Users', 'pu', 'pu_p', positive_is_good=True)
    comp += cr4_hl('Active Users', 'ac', 'ac_p', positive_is_good=True)
    comp += cr4_hl('Risk Users', 'ri', 'ri_p', positive_is_good=False)
    comp += cr4_pct('Activity Rate', 'ar', positive_is_good=True)
    comp += cr4_pct('SNP Rate', 'snp_r', positive_is_good=False)
    comp += cr4_abs('Present Slots', 'ps', positive_is_good=True)
    comp += '</tbody></table></div>'

    # Agency table
    la = ag_sums[-1] if ag_sums else {}
    pa = ag_sums[-2] if len(ag_sums) >= 2 else {}
    sa = sorted(la.items(), key=lambda x: x[1]['all']['pu_p'], reverse=True)
    ag_rows = ''
    for ag, d in sa:
        a = d['all']
        pv = pa.get(ag, {}).get('all', {})
        ppu, pri = pv.get('pu_p', 0), pv.get('ri_p', 0)
        ag_rows += '<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%.1f%%</td><td>%s</td><td>%s</td><td>%.1f%%</td><td>%.1f%%</td><td>%d</td><td>%.1f%%</td><td>%d</td><td>%.1f%%</td></tr>' % (
            ag, a['n'], _badge(a['pu_p'],40,25), _ta(a['pu_p'],ppu), a['ac_p'],
            _badge(a['ri_p'],20,40,True), _tai(a['ri_p'],pri), a['ar'], a['snp_r'],
            d['new']['n'], d['new']['pu_p'], d['ext']['n'], d['ext']['pu_p'])
    ag_tbl = '<div class="sec"><h2>Agency Performance (%s) vs %s</h2>' % (L['wk'], P['wk'])
    ag_tbl += '<table><thead><tr><th>Agency</th><th>Pool</th><th>PU%%</th><th>PU WoW</th><th>Active%%</th><th>Risk%%</th><th>Risk WoW</th><th>Activity</th><th>SNP%%</th><th>New</th><th>New PU%%</th><th>Ext</th><th>Ext PU%%</th></tr></thead><tbody>'
    ag_tbl += ag_rows + '</tbody></table></div>'

    # Dept table
    ld = dept_sums[-1] if dept_sums else {}
    dr = ''.join('<tr><td>%s</td><td>%d</td><td>%.1f%%</td><td>%.1f%%</td><td>%.1f%%</td><td>%.1f%%</td><td>%d</td><td>%d</td></tr>' % (
        dp, d['n'], d['pu_p'], d['ac_p'], d['ri_p'], d['ar'], d['ps'], d['snp']) for dp, d in sorted(ld.items()))
    dt = '<div class="sec"><h2>Department Breakdown (%s)</h2>' % L['wk']
    dt += '<table><thead><tr><th>Dept</th><th>Pool</th><th>PU%%</th><th>Active%%</th><th>Risk%%</th><th>Activity</th><th>Present</th><th>SNP</th></tr></thead><tbody>' + dr + '</tbody></table></div>'

    # Depletion
    dep_r = ''
    for dp in deps:
        tr = max(dp['reasons'].items(), key=lambda x: x[1], default=('N/A', 0))
        tad = max(dp['by_ag'].items(), key=lambda x: x[1], default=('N/A', 0))
        dep_r += '<tr><td>%s</td><td>%d</td><td>%s (%d)</td><td>%s (%d)</td></tr>' % (dp['wk'], dp['cnt'], tr[0], tr[1], tad[0], tad[1])
    dep_t = '<div class="sec"><h2>Depletion Analysis</h2><table><thead><tr><th>Week</th><th>Depleted</th><th>Top Reason</th><th>Top Agency</th></tr></thead><tbody>' + dep_r + '</tbody></table></div>'

    # Charts
    ag_names = sorted(set(a for aw in ag_sums for a in aw.keys()))
    ag_trend = {a: [aw.get(a, {}).get('all', {}).get('pu_p', 0) for aw in ag_sums] for a in ag_names}
    colors = ['#22c55e','#3b82f6','#f59e0b','#ef4444','#a855f7','#ec4899']
    ag_ds = ','.join('{label:"%s",data:%s,borderColor:"%s",tension:0.3,fill:false}' % (a, json.dumps(ag_trend[a]), colors[i%6]) for i, a in enumerate(ag_names))
    wj = json.dumps(wks)

    # Chart 1: Grouped stacked bars - Prior Mar'26 & Mar'26 Onwards side by side
    ext_pu = json.dumps([s['ext']['pu_p'] for s in sums])
    ext_ac = json.dumps([s['ext']['ac_p'] for s in sums])
    ext_ri = json.dumps([s['ext']['ri_p'] for s in sums])
    new_pu = json.dumps([s['new']['pu_p'] for s in sums])
    new_ac = json.dumps([s['new']['ac_p'] for s in sums])
    new_ri = json.dumps([s['new']['ri_p'] for s in sums])

    c = "const w=%s;\n" % wj
    c += "new Chart(document.getElementById('c1'),{type:'bar',data:{labels:w,datasets:["
    c += "{label:'Power User',data:%s,backgroundColor:'#22c55e',stack:'Prior Mar 26',borderRadius:4}," % ext_pu
    c += "{label:'Active',data:%s,backgroundColor:'#3b82f6',stack:'Prior Mar 26',borderRadius:4}," % ext_ac
    c += "{label:'Risk',data:%s,backgroundColor:'#ef4444',stack:'Prior Mar 26',borderRadius:4}," % ext_ri
    c += "{label:'Power User ',data:%s,backgroundColor:'#22c55e',stack:'Mar 26 Onwards',borderRadius:4}," % new_pu
    c += "{label:'Active ',data:%s,backgroundColor:'#3b82f6',stack:'Mar 26 Onwards',borderRadius:4}," % new_ac
    c += "{label:'Risk ',data:%s,backgroundColor:'#ef4444',stack:'Mar 26 Onwards',borderRadius:4}" % new_ri
    c += "]},options:{responsive:true,maintainAspectRatio:false,"
    c += "plugins:{legend:{display:false},"
    c += "title:{display:true,color:'#94a3b8',font:{size:12},text:['Left bar: Prior Mar\\'26  |  Right bar: Mar\\'26 Onwards','Power User (Green) | Active (Blue) | Risk (Red)']}},"
    c += "scales:{x:{stacked:true,ticks:{color:'#94a3b8'},grid:{color:'#334155'}},"
    c += "y:{stacked:true,max:100,ticks:{color:'#94a3b8',callback:v=>v+'%%'},grid:{color:'#334155'}}}}});\n"
    c += "new Chart(document.getElementById('c2'),{type:'line',data:{labels:w,datasets:[{label:'Activity Rate',data:%s,borderColor:'#f59e0b',backgroundColor:'rgba(245,158,11,0.1)',fill:true,tension:0.3},{label:'SNP Rate',data:%s,borderColor:'#ef4444',backgroundColor:'rgba(239,68,68,0.1)',fill:true,tension:0.3}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#e2e8f0'}}},scales:{x:{ticks:{color:'#94a3b8'},grid:{color:'#334155'}},y:{max:100,ticks:{color:'#94a3b8',callback:v=>v+'%%'},grid:{color:'#334155'}}}}});\n" % (
        json.dumps([s['all']['ar'] for s in sums]), json.dumps([s['all']['snp_r'] for s in sums]))
    c += "new Chart(document.getElementById('c3'),{type:'line',data:{labels:w,datasets:[%s]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:'#e2e8f0',font:{size:10}}}},scales:{x:{ticks:{color:'#94a3b8'},grid:{color:'#334155'}},y:{max:100,ticks:{color:'#94a3b8',callback:v=>v+'%%'},grid:{color:'#334155'}}}}});" % ag_ds

    footer = 'ALFA Dashboard v2 | %s | Cohort: New=DOJ>=1-Mar-2026, Existing=DOJ<1-Mar-2026' % now

    # Detail breakdown table: Agency x Function x BT, last 3 weeks
    detail_html = ''
    if detail_data:
        wds, prev_g, all_keys = detail_data
        def _chg(cur, prev_val, positive_good=True):
            if prev_val is None or prev_val == 0:
                return '%d' % cur
            diff = round((cur - prev_val) / prev_val * 100, 1) if prev_val != 0 else 0
            if diff == 0:
                return '%d' % cur
            good = (diff > 0) if positive_good else (diff < 0)
            col = '#22c55e' if good else '#f59e0b'
            arr = '&#9650;+%.1f%%' % diff if diff > 0 else '&#9660;%.1f%%' % diff
            return '%d <span style="color:%s;font-size:9px">%s</span>' % (cur, col, arr)

        dh1 = '<th rowspan="2">Agency</th><th rowspan="2">Function</th><th rowspan="2">Business Title</th>'
        for wd in wds:
            dh1 += '<th colspan="4" style="text-align:center;border-left:2px solid #475569">%s</th>' % wd['wk']
        dh2 = ''
        for _ in wds:
            dh2 += '<th style="border-left:2px solid #475569">Pool</th><th>PU</th><th>Active</th><th>Risk</th>'

        detail_html = '<div class="sec"><h2>Detailed Breakdown: Agency x Function x Business Title (Last 3 Weeks)</h2>'
        detail_html += '<div style="max-height:500px;overflow-y:auto">'
        detail_html += '<table class="ct" style="font-size:11px"><thead><tr>%s</tr><tr>%s</tr></thead><tbody>' % (dh1, dh2)

        for key in all_keys:
            ag, fn, bt = key
            detail_html += '<tr><td style="text-align:left">%s</td><td style="text-align:left">%s</td><td style="text-align:left;font-size:10px">%s</td>' % (ag, fn, bt)
            prev_data = prev_g.get(key)
            for wi, wd in enumerate(wds):
                d = wd['groups'].get(key, {'n': 0, 'pu': 0, 'ac': 0, 'ri': 0})
                # Previous for comparison
                if wi == 0:
                    p = prev_data
                else:
                    p = wds[wi-1]['groups'].get(key)
                pn = p['n'] if p else None
                ppu = p['pu'] if p else None
                pac = p['ac'] if p else None
                pri = p['ri'] if p else None
                detail_html += '<td style="border-left:2px solid #475569">%s</td>' % _chg(d['n'], pn, True)
                detail_html += '<td>%s</td>' % _chg(d['pu'], ppu, True)
                detail_html += '<td>%s</td>' % _chg(d['ac'], pac, True)
                detail_html += '<td>%s</td>' % _chg(d['ri'], pri, False)
            detail_html += '</tr>'
        detail_html += '</tbody></table></div></div>'

    # Power User exits / lowlight
    pu_html = ''
    if pu_exits:
        pu_html = '<div class="lowlight"><h2>Lowlight: Power Users Lost (%s to %s)</h2>' % (sums[-2]['wk'] if len(sums) >= 2 else '?', sums[-1]['wk'])
        pu_html += '<table><thead><tr><th>Name</th><th>Agency</th><th>Function</th><th>Business Title</th><th>Prev Slots</th><th>Reason</th></tr></thead><tbody>'
        for e in pu_exits:
            pu_html += '<tr><td>%s</td><td>%s</td><td>%s</td><td style="font-size:10px">%s</td><td>%d</td><td>%s</td></tr>' % (
                e['name'], e['agency'], e['dept'], e['bt'], e['slots'], e.get('reason', 'Exited/Inactive'))
        pu_html += '</tbody></table></div>'

    html = tpl
    for k, v in [('{{SITE}}',site),('{{SUBTITLE}}',subtitle),('{{KPI_SECTION}}',kpi),
                  ('{{INSIGHTS_SECTION}}',ins),('{{COMPARISON_TABLE}}',comp),
                  ('{{DETAIL_TABLE}}',detail_html),('{{PU_EXITS}}',pu_html),
                  ('{{AGENCY_TABLE}}',ag_tbl),('{{DEPT_TABLE}}',dt),
                  ('{{DEPLETION_TABLE}}',dep_t),('{{CHARTS_JS}}',c),('{{FOOTER}}',footer)]:
        html = html.replace(k, v)
    return html


def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_v2.py <path_to_excel>"); sys.exit(1)
    fp = sys.argv[1]
    if not os.path.exists(fp):
        print("Not found: %s" % fp); sys.exit(1)
    print("Reading: %s" % fp)
    data, weeks = parse_excel(fp)
    print("  %d rows, %d weeks" % (len(data), len(weeks)))
    all_wd = extract(data, weeks)
    site = str(data.iloc[0, 7]).strip() if not pd.isna(data.iloc[0, 7]) else 'Unknown'
    sums = [summarize(w) for w in all_wd]
    ag_sums = [agency_sum(w) for w in all_wd]
    dept_sums = [dept_sum(w) for w in all_wd]
    deps = calc_depletion(all_wd)
    w, i = calc_insights(sums, ag_sums, deps)
    dd = detail_breakdown(all_wd)
    pu_ex = find_pu_exits(all_wd)
    html = build_html(site, sums, ag_sums, dept_sums, deps, w, i, detail_data=dd, pu_exits=pu_ex)
    safe = site.replace(' ','_').replace(',','').replace('(','').replace(')','')
    out = os.path.join(os.path.dirname(fp) or '.', 'alfa_dashboard_%s.html' % safe)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(html)
    L = sums[-1]
    print("\nDashboard: %s" % out)
    print("%s: Avg=%d Active=%d (New:%d Ext:%d)" % (L['wk'], L['avg'], L['ap'], L['new']['n'], L['ext']['n']))
    print("  PU=%.1f%% Active=%.1f%% Risk=%.1f%%" % (L['all']['pu_p'], L['all']['ac_p'], L['all']['ri_p']))


if __name__ == '__main__':
    main()
