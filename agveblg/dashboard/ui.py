"""NEXUS OTA shared visual language; no backend mutations."""
from html import escape
from zoneinfo import ZoneInfo
from datetime import datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

CYAN = '#22d3ee'
GREEN = '#34d399'
AMBER = '#fbbf24'
RED = '#fb7185'
BLUE = '#60a5fa'
PURPLE = '#a78bfa'
MUTED = '#94a3b8'
STATUS = {'success': ('Başarılı', GREEN), 'no_update': ('Zaten güncel', CYAN),
          'downloaded': ('İndirildi', AMBER), 'rejected': ('Reddedildi', RED),
          'failed': ('İşlem hatası', RED), 'not_reported': ('Rapor yok', MUTED)}
CSS = '''<style>
.stApp {background: radial-gradient(ellipse at 85% 0%, #10253b 0%, #080f1c 42%, #080f1c 100%);}
[data-testid="stSidebar"] {background:#0d1727;border-right:1px solid #24354b;}
[data-testid="stHeader"] {background:transparent;}
.block-container {max-width:1500px;padding-top:2rem;padding-bottom:3rem;}
.nx-hero {position:relative;overflow:hidden;padding:25px 28px;border:1px solid #28465d;border-radius:19px;background:linear-gradient(115deg,#122b40,#0f172a 65%);margin:8px 0 22px;}
.nx-brand {font-size:12px;color:#67e8f9;letter-spacing:3px;font-weight:800;}
.nx-hero h1 {font-size:clamp(25px,3.3vw,42px);margin:8px 0;color:#f1f5f9;letter-spacing:-1.4px;line-height:1.1;}
.nx-hero p {color:#b2c2d7;margin:8px 0 0;max-width:800px;font-size:14px;}
.nx-kpi {background:linear-gradient(145deg,#142237,#101a2a);border:1px solid #263b52;border-top:2px solid var(--accent);border-radius:14px;padding:16px;min-height:150px;margin:0 0 10px;}
.nx-kpi .label {color:#a5b5cb;font-size:12px;letter-spacing:.6px;font-weight:700;min-height:32px;}
.nx-kpi .value {font-size:clamp(23px,3vw,37px);line-height:1.25;letter-spacing:-1px;color:var(--accent);font-weight:750;font-variant-numeric:tabular-nums;}
.nx-kpi .detail {color:#b1bfd2;font-size:12px;line-height:1.45;margin-top:9px;}
.nx-note {border-left:3px solid var(--accent);background:#102033;border-radius:8px;padding:13px 16px;margin:8px 0 16px;color:#dbe7f6;font-size:14px;line-height:1.6;}
.nx-note strong {color:var(--accent);font-size:12px;letter-spacing:1px;display:block;margin-bottom:4px;}
.nx-fleet {display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;margin:10px 0 18px;}
.nx-device {border:1px solid #294058;border-left:3px solid var(--accent);background:#101b2a;border-radius:12px;padding:13px;min-height:118px;}
.nx-device .id {font-size:12px;color:#b6c7dc;font-weight:700;}
.nx-device .ver {font-size:26px;color:#f1f5f9;font-weight:750;}
.nx-device .status {color:var(--accent);font-size:12px;font-weight:700;}
.nx-device small {color:#94a3b8;font-size:11px;}
.nx-route {display:grid;grid-template-columns:repeat(auto-fit,minmax(115px,1fr));gap:8px;margin:12px 0;}
.nx-step {border:1px solid #284056;border-top:3px solid var(--accent);background:#101b2a;padding:13px;border-radius:11px;}
.nx-step b {font-size:22px;color:var(--accent);display:block;}
.nx-step small {color:#b3c2d7;display:block;margin-top:4px;}
[data-testid="stMetric"] {background:#101b2a;border:1px solid #263b52;border-radius:12px;padding:12px;}
[data-testid="stDataFrame"] {border:1px solid #263b52;border-radius:10px;}
.stTabs [data-baseweb="tab-list"] {gap:7px;flex-wrap:wrap;}
.stTabs [data-baseweb="tab"] {background:#101b2a;border-radius:8px 8px 0 0;padding:10px 15px;}
@media (max-width:640px) {.block-container{padding:1rem;} .nx-hero{padding:18px;} .nx-kpi{min-height:130px;}}
</style>'''


def setup(title):
    st.set_page_config(page_title=f'NEXUS OTA | {title}', page_icon='🛡️', layout='wide')
    st.markdown(CSS, unsafe_allow_html=True)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def e(s):
    return escape(str(s), quote=True)


def hero(kicker, title, subtitle):
    html(f'<div class="nx-hero"><div class="nx-brand">NEXUS OTA / {e(kicker)}</div><h1>{e(title)}</h1><p>{e(subtitle)}</p></div>')


def kpi(label, value, detail, accent=CYAN):
    html(f'<div class="nx-kpi" style="--accent:{accent}"><div class="label">{e(label)}</div><div class="value">{e(value)}</div><div class="detail">{e(detail)}</div></div>')


def note(title, body, accent=CYAN):
    html(f'<div class="nx-note" style="--accent:{accent}"><strong>{e(title)}</strong>{e(body)}</div>')


def ver(value):
    return '—' if value is None or pd.isna(value) else f'v{int(value)}'


def number(value, decimals=1):
    return f'{float(value):,.{decimals}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def timestamp_now():
    return datetime.now(ZoneInfo('Europe/Istanbul')).strftime('%d.%m.%Y %H:%M:%S')


def status_label(status):
    return STATUS.get(status, (str(status), MUTED))[0]


def status_color(status):
    return STATUS.get(status, (str(status), MUTED))[1]


def chart(fig, height=330, **layout):
    fig.update_layout(template='plotly_dark', paper_bgcolor='#101b2a', plot_bgcolor='#101b2a',
                      font=dict(family='Arial, sans-serif', color='#dbe7f6', size=12),
                      height=height, margin=dict(l=45,r=22,t=35,b=50),
                      legend=dict(orientation='h', y=-.23), hoverlabel=dict(bgcolor='#17283d'), **layout)
    fig.update_xaxes(gridcolor='#24354b', zeroline=False)
    fig.update_yaxes(gridcolor='#24354b', zeroline=False)
    st.plotly_chart(fig, width="stretch", theme=None, config={'displaylogo':False,'responsive':True})


def donut(counts, colors=None, center=''):
    fig = go.Figure(go.Pie(labels=list(counts), values=list(counts.values()), hole=.72,
                           marker=dict(colors=colors or [CYAN,GREEN,PURPLE,AMBER,RED,MUTED][:len(counts)]),
                           textinfo='percent', hovertemplate='%{label}: %{value}<extra></extra>'))
    fig.add_annotation(text=e(center), x=.5,y=.5,showarrow=False,font=dict(size=22,color='#f8fafc'))
    chart(fig, height=300)


def device_grid(rows, target):
    cards = []
    for row in rows:
        status = row.get('status','not_reported')
        current = row.get('current_version')
        label = 'Hedefte' if target is not None and current == target else 'Hedef dışı' if current is not None and target is not None else 'Sürüm bilinmiyor' if current is None else 'Aktif hedef yok'
        eligibility = ('Dağıtıma açık' if row.get('eligible') else 'Beklemede') if 'eligible' in row else 'Diğer cihaz'
        cards.append(f'<div class="nx-device" style="--accent:{status_color(status)}"><div class="id">{e(row["device_id"])}</div><div class="ver">{e(ver(current))}</div><div class="status">{e(status_label(status))}</div><small>{e(label)} · {e(eligibility)}</small></div>')
    if cards: html('<div class="nx-fleet">'+''.join(cards)+'</div>')
    else: st.info('Filtreye uyan cihaz yok.')


def table(rows):
    df = pd.DataFrame(rows).reindex(columns=['device_id','current_version','target_version','status','message','timestamp'] + (['eligible'] if any('eligible' in r for r in rows) else []))
    df['current_version'] = df['current_version'].map(ver)
    df['target_version'] = df['target_version'].map(ver)
    df['status'] = df['status'].map(status_label)
    df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True, errors='coerce').dt.tz_convert('Europe/Istanbul').dt.strftime('%d.%m.%Y %H:%M:%S').fillna('—')
    if 'eligible' in df: df['eligible'] = df['eligible'].map({True:'Açık',False:'Beklemede'}).fillna('—')
    return df.rename(columns={'device_id':'Cihaz','current_version':'Bildirilen sürüm','target_version':'Hedef','status':'Sonuç','message':'Açıklama','timestamp':'Tarih / saat (TSİ)','eligible':'Dağıtım'})


def csv_bytes(df):
    safe = df.copy()
    for col in safe.columns:
        safe[col] = safe[col].map(lambda v: "'"+v if isinstance(v,str) and (v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n'))) else v)
    return safe.to_csv(index=False, sep=';').encode('utf-8-sig')
