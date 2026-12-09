"""NEXUS OTA: standalone operations dashboard with server-side navigation."""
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
    settings = dict(template='plotly_dark', paper_bgcolor='#101b2a', plot_bgcolor='#101b2a',
                    font=dict(family='Arial, sans-serif', color='#dbe7f6', size=12),
                    height=height, margin=dict(l=45,r=22,t=35,b=50),
                    legend=dict(orientation='h', y=-.23), hoverlabel=dict(bgcolor='#17283d'))
    settings.update(layout)
    fig.update_layout(**settings)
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


from pathlib import Path
from collections import Counter
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.api_client import load_dashboard, DashboardAPIError, SERVER_URL
from dashboard.metrics import DEVICE_IDS, build_fleet_rows, fleet_summary, filter_history, version_distribution


BASE_DIR = Path(__file__).resolve().parent.parent
SECURITY_FILE = BASE_DIR / 'results' / 'security_results.csv'
setup('Operasyon Merkezi')
st.sidebar.caption('Arayüz sürümü: NEXUS 1.3 · Bağımsız ana ekran')

with st.sidebar:
    st.markdown('## NEXUS / OTA')
    st.caption('OPERASYON MERKEZİ')
    st.button('↻ Verileri yenile', width="stretch")
    st.caption(f'API: {SERVER_URL}')
    st.caption('Salt okunur · Yerel ortam')

hero('01 / LIVE OPERATIONS', 'Dağıtım kontrol merkezi',
     'Hedef model, cihaz filosu, güncelleme akışı ve güvenlik deneylerini tek merkezden izle.')
try:
    data = load_dashboard()
except DashboardAPIError as exc:
    st.error(f'API verisi alınamadı: {exc}')
    st.code('python -m uvicorn server.main:app --host 127.0.0.1 --port 8000')
    st.stop()

rollout, devices, history, versions = (data[k] for k in ('rollout','devices','history','versions'))
rows = build_fleet_rows(devices, rollout)
s = fleet_summary(devices, rollout)
target = s['target_version']
active = rollout.get('active',False)
percentage = rollout.get('percentage',0) if active else 0
eligible = s['eligible_devices']
updated = s['updated_devices']
healthy = s['healthy_devices']
reported = s['reported_devices']
errors = s['rejected_devices'] + s['failed_devices']
healthy_pct = healthy / len(DEVICE_IDS) * 100

with st.sidebar:
    st.success('API çevrimiçi')
    st.caption('Son veri okuma (TSİ): '+timestamp_now())
    st.caption('Cihaz durumları son raporlarıdır; canlı bağlantı veya donanım doğrulaması değildir.')

# Native server-side navigation: render only the chosen section.
NAVIGATION = ['◈ Operasyon merkezi', '▦ Cihaz filosu', '≋ Olay akışı',
              '⬡ Güvenlik laboratuvarı', '▣ Paket merkezi']
with st.sidebar:
    section = st.radio('Bölüm seç', NAVIGATION, key='nexus_navigation')
st.caption('NEXUS OTA / ' + section)
st.divider()

if section == NAVIGATION[0]:
    cols = st.columns(4)
    with cols[0]: kpi('HEDEF MODEL',ver(target),'Sunucunun aktif dağıtım politikasında seçili sürüm.')
    with cols[1]: kpi('HEDEFE ULAŞAN',f'{updated}/10' if active else '—',f'{reported}/10 Canary cihazı rapor gönderdi.',GREEN if active and updated==10 else CYAN)
    with cols[2]: kpi('OLUMLU SON RAPOR',f'%{number(healthy_pct,0)}' if active else '—', 'Hedef sürüm + başarılı/zaten güncel son rapor; payda 10 cihaz.',GREEN if active and healthy==10 else AMBER)
    with cols[3]: kpi('SON RAPORDA HATA',str(errors),f'{s["rejected_devices"]} ret · {s["failed_devices"]} işlem hatası (Canary).',RED if errors else GREEN)
    if not active:
        note('OPERASYON DURUMU','Aktif bir dağıtım politikası bulunmuyor. Hedef sürüm metrikleri bu nedenle hesaplanmıyor.',AMBER)
    elif healthy == 10 and percentage == 100:
        note('OPERASYON ANALİZİ','10 Canary cihazının tamamı hedef sürümü ve olumlu işlem durumunu bildirdi. Bu, son raporlar üzerinden hesaplanan filo durumudur; bağımsız cihaz doğrulaması değildir.',GREEN)
    elif errors:
        note('DİKKAT',f'{errors} Canary cihazının son raporunda hata veya ret var. Sonraki dağıtım grubuna geçmeden olay akışını incele.',RED)
    else:
        note('OPERASYON ANALİZİ',f'{eligible}/10 cihaza erişim açıldı, {updated}/10 cihaz hedef sürümü bildirdi, {10-reported} cihazdan henüz rapor yok.')
    st.subheader('Dağıtım rotası')
    route=[]
    for stage in (10,30,50,100):
        opened = active and stage <= percentage
        count=stage//10
        group=rows[:count]
        good=sum(target is not None and r.get('current_version')==target and r.get('status') in ('success','no_update') for r in group)
        accent=GREEN if opened and good==count else CYAN if opened else MUTED
        route.append(f'<div class="nx-step" style="--accent:{accent}"><b>%{stage}</b><small>{count} cihaz · {"Açık" if opened else "Beklemede"}</small><small>{good}/{count} olumlu son rapor</small></div>')
    html('<div class="nx-route">'+''.join(route)+'</div>')
    c1,c2=st.columns(2)
    with c1:
        st.markdown(f'**Paket erişim izni: %{percentage}**')
        st.progress(percentage/100)
        st.caption(f'{eligible}/10 cihaz sunucu politikasına dahil.')
    with c2:
        st.markdown(f'**Hedefe ulaşma: {"%"+number(s["progress"],0) if active else "—"}**')
        st.progress(s['progress']/100)
        st.caption('Hedef sürüm raporlayan cihaz / tüm Canary filosu.')
    st.caption('Açık dağıtım aşaması, o aşamanın geçmişte başarıyla tamamlandığının bağımsız kanıtı değildir.')
    st.subheader('Canary cihaz topolojisi')
    device_grid(rows,target)
    c1,c2=st.columns(2)
    with c1:
        st.markdown('**Bildirilen model sürümleri**')
        counts=version_distribution(rows)
        donut(counts, [GREEN if k==ver(target) else MUTED if k=='Bilinmiyor' else BLUE for k in counts], '10 cihaz')
        st.caption('Rapor göndermeyen cihazların sürümü bilinmiyor olarak gösterilir.')
    with c2:
        st.markdown('**Cihazların son işlem sonuçları**')
        counts=Counter(r['status'] for r in rows)
        donut({status_label(k):v for k,v in counts.items()},[status_color(k) for k in counts], 'Son rapor')
        st.caption('Her Canary cihazı en fazla bir kez sayılır.')
    st.subheader('En son olaylar')
    st.dataframe(table(history[:8]),hide_index=True,width="stretch")

if section == NAVIGATION[1]:
    st.subheader('Filo envanteri')
    st.caption(f'{len(devices)} raporlayan cihaz · 10 tanımlı Canary cihazı. Bunlar canlı bağlantı sayıları değildir.')
    c1,c2,c3=st.columns([1,1,1])
    with c1: scope=st.radio('Kapsam',['Canary','Tüm raporlayanlar'],horizontal=True)
    with c2: query=st.text_input('Cihaz kimliği',placeholder='Canary-05')
    selected=rows if scope=='Canary' else devices
    with c3:
        options=sorted({r['status'] for r in selected})
        chosen=st.multiselect('Sonuç filtresi',options,format_func=status_label)
    selected=[r for r in selected if query.casefold() in r['device_id'].casefold() and (not chosen or r['status'] in chosen)]
    mismatch=st.checkbox('Yalnızca hedef sürümü bildirmeyenler',disabled=not active,key='mismatch')
    if mismatch and active: selected=[r for r in selected if r.get('current_version')!=target]
    device_grid(selected,target)
    st.dataframe(table(selected),hide_index=True,width="stretch")
    st.download_button('Filoyu CSV indir',csv_bytes(table(selected)),'nexus_fleet.csv','text/csv')

if section == NAVIGATION[2]:
    st.subheader('Güncelleme olay akışı')
    st.caption('Sunucudan alınan son en fazla 500 rapor. Bir cihaz birden fazla rapor gönderebilir.')
    cols=st.columns(4)
    for col,label,key,color in zip(cols,['KURULUM RAPORU','ZATEN GÜNCEL','GÜVENLİK REDDİ','İŞLEM HATASI'],['success','no_update','rejected','failed'],[GREEN,CYAN,RED,AMBER]):
        with col: kpi(label,sum(r['status']==key for r in history),'Alınan geçmiş kayıtlarında rapor adedi.',color)
    c1,c2,c3,c4=st.columns(4)
    with c1: only=st.checkbox('Sadece Canary',key='history_canary')
    with c2: did=st.selectbox('Cihaz',[None]+sorted({r['device_id'] for r in history}),format_func=lambda x:x or 'Tümü')
    with c3: stat=st.selectbox('Olay türü',[None]+sorted({r['status'] for r in history}),format_func=lambda x:status_label(x) if x else 'Tümü')
    with c4: tv=st.selectbox('Hedef sürüm',[None]+sorted({r['target_version'] for r in history if type(r.get('target_version')) is int}),format_func=lambda x:ver(x) if x else 'Tümü')
    filtered=filter_history(history,device_id=did,status=stat,canary_only=only)
    if tv is not None: filtered=[r for r in filtered if r.get('target_version')==tv]
    if filtered:
        df=pd.DataFrame(filtered)
        df['time']=pd.to_datetime(df['timestamp'],utc=True,errors='coerce').dt.tz_convert('Europe/Istanbul')
        df=df.dropna(subset=['time'])
        if not df.empty:
            df['minute']=df['time'].dt.floor('min')
            grouped=df.groupby(['minute','status']).size().reset_index(name='count')
            fig=go.Figure()
            for key,grp in grouped.groupby('status'):
                fig.add_bar(x=grp['minute'],y=grp['count'],name=status_label(key),marker_color=status_color(key))
            chart(fig,barmode='stack',height=340,yaxis_title='Rapor adedi',xaxis_title='Türkiye saati')
    if not filtered:
        st.info('Seçilen filtrelere uygun olay bulunamadı.')
    st.dataframe(table(filtered),hide_index=True,width="stretch")
    st.download_button('Filtrelenmiş olayları CSV indir',csv_bytes(table(filtered)),'nexus_events.csv','text/csv')

if section == NAVIGATION[3]:
    st.subheader('Güvenlik deneyleri ve olaylar')
    st.caption('13. aşamadaki bağımsız deney dosyası ile gerçek API raporları birbirinden ayrı gösterilir.')
    if SECURITY_FILE.is_file():
        try:
            sec=pd.read_csv(SECURITY_FILE,sep=';',encoding='utf-8-sig')
            required={'scenario','passed','expected','observed','model_preserved','before_version','after_version','detail'}
            if sec.empty or not required.issubset(sec.columns): raise ValueError('Deney dosyası boş veya sütunları eksik.')
            sec['ok']=sec['passed'].astype(str).str.strip().str.lower().eq('true')
            control=sec[sec['scenario']=='normal_update']
            attacks=sec[sec['scenario']!='normal_update']
            c1,c2,c3=st.columns(3)
            with c1: kpi('DENEY SONUÇLARI',f'{int(sec.ok.sum())}/{len(sec)}','Beklenen davranışı gösteren toplam deney.',GREEN if sec.ok.all() else RED)
            with c2: kpi('KARŞILANAN SENARYO',f'{int(attacks.ok.sum())}/{len(attacks)}','Normal güncelleme kontrolü hariç.',GREEN if len(attacks) and attacks.ok.all() else AMBER)
            with c3: kpi('NORMAL GÜNCELLEME','Kabul' if len(control) and control.ok.all() else 'Doğrulanmadı','Geçerli paket kontrol deneyi.',GREEN if len(control) and control.ok.all() else AMBER)
            names={'normal_update':'Normal güncelleme','model_manipulation':'Model değişikliği','metadata_tampering':'Metadata değişikliği','signature_forgery':'Geçersiz imza','rollback_attack':'Eski sürüm','expired_package':'Süresi dolmuş paket','wrong_public_key':'Yanlış açık anahtar','zip_slip':'ZIP yol kontrolü','zip_bomb':'ZIP boyut sınırı','interrupted_update':'SQLite işlem hatası','unauthorized_rollout':'Dağıtım grubu dışı erişim'}
            sec['Deney']=sec.scenario.map(lambda x:names.get(x,x))
            sec['Sonuç']=sec.ok.map({True:'PASS',False:'FAIL'})
            fig=go.Figure(go.Bar(x=[1]*len(sec),y=sec['Deney'],orientation='h',marker_color=[GREEN if x else RED for x in sec.ok],text=sec['Sonuç'],textposition='inside',hovertemplate='%{y}: %{text}<extra></extra>'))
            fig.update_xaxes(visible=False,range=[0,1.05])
            fig.update_yaxes(autorange='reversed')
            chart(fig,height=max(330,33*len(sec)+50),showlegend=False)
            st.dataframe(sec[['Deney','expected','observed','before_version','after_version','model_preserved','Sonuç','detail']].rename(columns={'expected':'Beklenen','observed':'Gözlenen','before_version':'Önce','after_version':'Sonra','model_preserved':'Model korundu','detail':'Açıklama'}),hide_index=True,width="stretch")
            note('DENEY KAPSAMI','PASS, yalnızca tanımlı senaryoda beklenen davranışın gözlendiği anlamına gelir. ZIP boyut ve SQLite kesinti deneyleri kontrollü simülasyonlardır; gerçek saldırıların tümünü kapsamaz.')
            st.download_button('Deney sonuçlarını indir',csv_bytes(sec.drop(columns=['ok'])),'nexus_security.csv','text/csv')
        except (OSError,ValueError,pd.errors.ParserError) as exc: st.error(f'Deney dosyası okunamadı: {exc}')
    else:
        st.info('Güvenlik deney dosyası henüz bulunamadı.')
        st.code('python -m experiments.security_experiments')
    st.divider()
    st.subheader('API tarafından bildirilen ret ve hatalar')
    rejected=[r for r in history if r['status'] in ('rejected','failed')]
    st.dataframe(table(rejected),hide_index=True,width="stretch")
    st.caption('Raporlar kimliği doğrulanmış güvenlik telemetrisi değildir; her ret saldırı anlamına gelmez.')

if section == NAVIGATION[4]:
    st.subheader('Paket envanteri')
    st.caption('FastAPI /versions çıktısında listelenen paketler; bu ekran paketleri yeniden doğrulamaz.')
    cols=st.columns(3)
    with cols[0]: kpi('DEPO PAKETLERİ',len(versions),'Sunucunun bildirdiği sürüm sayısı.')
    with cols[1]: kpi('EN YÜKSEK SÜRÜM',ver(max(versions) if versions else None),'Depodaki en büyük sürüm numarası.',BLUE)
    with cols[2]: kpi('AKTİF HEDEF',ver(target),'Dağıtım politikasındaki sürüm.',GREEN if active else MUTED)
    st.dataframe(pd.DataFrame([{'Sürüm':ver(v),'Paket':f'model_update_v{v}.zip','Durum':'Aktif hedef' if v==target else 'Depoda mevcut'} for v in sorted(versions)],columns=['Sürüm','Paket','Durum']),hide_index=True,width="stretch")
    note('PAKET DOĞRULAMASI','Depoda bulunmak imzanın geçerli olduğunu veya paketin süresinin dolmadığını kanıtlamaz. Bu kontroller kurulum öncesinde istemcide yapılır.',AMBER)
    if active and target is not None:
        st.code(f'python -m client.fleet --target-version {target}')
        st.caption('Dağıtımı mevcut Fleet Manager yönetir. Bu panel sunucu politikasını değiştirmez.')
