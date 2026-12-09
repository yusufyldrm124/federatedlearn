import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from html import escape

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


def number(value, decimals=1):
    return f'{float(value):,.{decimals}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def chart(fig, height=330, **layout):
    settings = dict(template='plotly_dark', paper_bgcolor='#101b2a',
                    plot_bgcolor='#101b2a', font=dict(family='Arial, sans-serif', color='#dbe7f6', size=12),
                    height=height, margin=dict(l=45,r=22,t=35,b=50),
                    legend=dict(orientation='h', y=-.23), hoverlabel=dict(bgcolor='#17283d'))
    settings.update(layout)
    fig.update_layout(**settings)
    fig.update_xaxes(gridcolor='#24354b', zeroline=False)
    fig.update_yaxes(gridcolor='#24354b', zeroline=False)
    st.plotly_chart(fig, width='stretch', theme=None, config={'displaylogo':False,'responsive':True})



ROOT=Path(__file__).resolve().parents[2]
RESULTS=ROOT/'results'/'performance'
setup('Performans Laboratuvarı')
hero('02 / PERFORMANCE LAB','Performans laboratuvarı','Model boyutu, işlem maliyeti, kaynak tüketimi ve gecikme darboğazlarını gerçek benchmark sonuçlarıyla incele.')

METRICS={
 'model_mib':('ONNX dosyası','MiB'), 'package_mib':('ZIP paketi','MiB'),
 'compression_savings_pct':('Sıkıştırma kazancı','%'), 'sha256_ms':('SHA-256','ms'),
 'metadata_ms':('Metadata hazırlama','ms'), 'ed25519_sign_ms':('Saf Ed25519 imzalama','ms'),
 'ed25519_verify_ms':('Saf Ed25519 doğrulama','ms'), 'sign_stage_ms':('İmzalama aşaması','ms'),
 'zip_ms':('ZIP paketleme aşaması','ms'), 'latest_ms':('Sürüm sorgusu','ms'),
 'download_ms':('HTTP indirme','ms'), 'download_mib_s':('HTTP aktarım hızı','MiB/s'),
 'validation_ms':('Güvenlik doğrulaması','ms'), 'atomic_install_ms':('Atomik kurulum','ms'),
 'total_update_ms':('Toplam OTA','ms'), 'runtime_load_ms':('ONNX yükleme','ms'),
 'inference_ms':('ONNX tahmin','ms'), 'cpu_percent':('İşlem CPU kullanımı','%'),
 'baseline_rss_mib':('Başlangıç RSS','MiB'), 'peak_rss_mib':('Örneklenen tepe RSS','MiB'),
 'rss_delta_mib':('Tepe RSS artışı','MiB')}
PHASES=[('latest_ms','Sürüm sorgusu',MUTED),('download_ms','HTTP indirme',BLUE),('validation_ms','Güvenlik doğrulaması',AMBER),('atomic_install_ms','Atomik kurulum',GREEN)]
COLORS=[CYAN,PURPLE,BLUE,AMBER,GREEN,RED]

runs=sorted([p for p in RESULTS.glob('run_*') if p.is_dir() and all((p/name).is_file() for name in ('performance_raw.csv','performance_summary.csv','environment.json'))],reverse=True)
with st.sidebar:
    st.markdown('## NEXUS / OTA')
    st.caption('PERFORMANS LABORATUVARI')
    st.button('↻ Sonuçları yenile',width="stretch")
if not runs:
    st.warning('Tamamlanmış performans ölçümü bulunamadı.')
    st.write('Aranan klasör:', str(RESULTS))
    st.write('Bulunan deney klasörleri:', [p.name for p in RESULTS.glob('run_*') if p.is_dir()])
    st.caption('Her deney klasöründe performance_raw.csv, performance_summary.csv ve environment.json olmalı.')
    st.code('python -m experiments.performance_benchmark --sizes 1 10 50 100 --repeats 3')
    st.stop()
with st.sidebar:
    run=st.selectbox('Deney çalışması',runs,format_func=lambda p:p.name)
try:
    raw=pd.read_csv(run/'performance_raw.csv',sep=';',encoding='utf-8-sig')
    summary=pd.read_csv(run/'performance_summary.csv',sep=';',encoding='utf-8-sig')
    environment=json.loads((run/'environment.json').read_text(encoding='utf-8'))
    required={'target_size_mib','trial',*METRICS}
    if raw.empty or not required.issubset(raw.columns): raise ValueError('Ham sonuç dosyasında zorunlu sütunlar eksik.')
    if summary.empty or not {'target_size_mib','metric','n','mean','median','std','min','max','p95'}.issubset(summary.columns): raise ValueError('Özet sonuç dosyası eksik.')
    for col in ('target_size_mib','n','mean','median','std','min','max','p95'):
        summary[col]=pd.to_numeric(summary[col],errors='raise')
    if not isinstance(environment,dict): raise ValueError('Deney ortamı geçersiz.')
    for col in required: raw[col]=pd.to_numeric(raw[col],errors='raise')
    if not np.isfinite(raw[list(required)].to_numpy(dtype=float)).all(): raise ValueError('Ham sonuçlarda sonlu olmayan değer var.')
    if (raw['target_size_mib']<=0).any() or (raw['total_update_ms']<=0).any(): raise ValueError('Geçersiz boyut veya toplam OTA süresi.')
    raw=raw.sort_values(['target_size_mib','trial'])
except (OSError,ValueError,TypeError,pd.errors.ParserError) as exc:
    st.error(f'Ölçüm dosyaları okunamadı: {exc}')
    st.caption(f'Dosya konumu: {run}')
    st.stop()

st.caption(f'Ölçüm kaynağı: {run.name} · {len(raw)} kayıt')
sizes=sorted(raw.target_size_mib.unique().tolist())
means=raw.groupby('target_size_mib')[list(METRICS)].mean().sort_index()
with st.sidebar:
    size=st.selectbox('İncelenen model',sizes,index=len(sizes)-1,format_func=lambda x:f'{x:g} MiB')
    st.caption(f'{len(raw)} ölçüm · {len(sizes)} model boyutu')
    st.caption('Veri kaynağı: kayıtlı benchmark dosyaları. Canlı kaynak ölçümü değildir.')
selected=raw[raw.target_size_mib==size]
m=means.loc[size]
count=len(selected)
min_size=sizes[0]
base=means.loc[min_size]
ratio=m.total_update_ms/base.total_update_ms
bottleneck=max(PHASES,key=lambda p:m[p[0]])
share=m[bottleneck[0]]/m.total_update_ms*100
p95=selected.total_update_ms.quantile(.95)
std=selected.total_update_ms.std(ddof=1) if count>1 else None

# Plotly charts: use raw measurements, compute sample SD only when n > 1.
def lines(keys, unit, height=360, errors=False, ylog=False):
    fig=go.Figure()
    for i,key in enumerate(keys):
        g=raw.groupby('target_size_mib')[key]
        avg=g.mean().sort_index(); sd=g.std(ddof=1).reindex(avg.index); n=g.count().reindex(avg.index)
        error_y=dict(type='data',array=[None if pd.isna(v) else float(v) for v in sd],visible=True,color=COLORS[i%len(COLORS)]) if errors and (n>1).any() else None
        fig.add_scatter(x=avg.index.to_list(),y=avg.to_list(),mode='lines+markers',name=METRICS[key][0],line=dict(color=COLORS[i%len(COLORS)],width=2.8),marker=dict(size=8),error_y=error_y,customdata=n.to_list(),hovertemplate='%{x:g} MiB · %{y:.3f} '+unit+'<br>n=%{customdata}<extra>%{fullData.name}</extra>')
    fig.update_xaxes(tickmode='array',tickvals=sizes)
    if ylog: fig.update_yaxes(type='log')
    chart(fig,height=height,xaxis_title='Hedef tensor boyutu (MiB)',yaxis_title=unit)


def phase_chart():
    fig=go.Figure()
    for key,label,color in PHASES:
        fig.add_bar(x=means.index.to_list(),y=means[key].to_list(),name=label,marker_color=color)
    rest=(means.total_update_ms-means[[p[0] for p in PHASES]].sum(axis=1)).clip(lower=0)
    fig.add_bar(x=means.index.to_list(),y=rest.to_list(),name='Diğer süre',marker_color='#475569')
    fig.add_scatter(x=means.index.to_list(),y=means.total_update_ms.to_list(),mode='lines+markers',name='Ölçülen toplam',line=dict(color='#f1f5f9',width=2,dash='dot'))
    fig.update_xaxes(tickmode='array',tickvals=sizes)
    chart(fig,height=420,barmode='stack',xaxis_title='Hedef tensor boyutu (MiB)',yaxis_title='Ortalama süre (ms)')


def phase_share():
    fig=go.Figure()
    for key,label,color in PHASES:
        fig.add_bar(x=[float(m[key])],y=['OTA'],orientation='h',name=label,marker_color=color,hovertemplate='%{x:.2f} ms<extra>%{fullData.name}</extra>')
    rest=max(0,float(m.total_update_ms-sum(m[key] for key,_,_ in PHASES)))
    if rest: fig.add_bar(x=[rest],y=['OTA'],orientation='h',name='Diğer süre',marker_color='#475569')
    fig.update_yaxes(visible=False)
    chart(fig,height=200,barmode='stack',xaxis_title='Süre (ms)')

cols=st.columns(4)
with cols[0]: kpi('SEÇİLİ MODEL',f'{size:g} MiB',f'Gerçek ONNX dosyası ortalama {number(m.model_mib,3)} MiB · {count} tekrar.')
with cols[1]: kpi('ORTALAMA OTA',f'{number(m.total_update_ms)} ms','Sürüm sorgusundan atomik kurulum bitimine kadar.',GREEN)
with cols[2]: kpi('EN BÜYÜK MALİYET',bottleneck[1],f'Toplam OTA ortalamasının yaklaşık %{number(share)} kadarı.',AMBER)
with cols[3]: kpi('TEPE RSS ARTIŞI',f'{number(m.rss_delta_mib)} MiB','Başlangıca göre örneklenen tepe artışının ortalaması.',PURPLE)

note('ÖLÇÜM ANALİZİ',f'{size:g} MiB için en uzun ortalama aşama {bottleneck[1].lower()}: {number(m[bottleneck[0]])} ms. Toplam OTA süresi {min_size:g} MiB ölçümünün {number(ratio,2)} katı. Bu pay süre dağılımını gösterir; gecikmenin fiziksel nedenini tek başına kanıtlamaz.',AMBER)
if count<10:
    note('ÖRNEKLEM UYARISI',f'Seçili boyutta {count} tekrar var. Ortalama, standart sapma ve özellikle P95 sınırlı bilgi taşır. Daha çok tekrar, ölçümlerin kararlılığını değerlendirmeyi kolaylaştırır.',MUTED)

overview,crypto,resources,network,runtime,records=st.tabs(['◈ Gecikme analizi','⬡ Kriptografi & ZIP','▥ Kaynak tüketimi','↗ Ağ & paket','⚙ ONNX Runtime','▤ Ölçüm arşivi'])

with overview:
    st.subheader('OTA gecikme bütçesi')
    st.caption('Birbirini izleyen dört aşama ve ölçülen toplam süre. Sunucuda paket oluşturma bu toplama dahil değildir.')
    phase_chart()
    st.subheader(f'{size:g} MiB · Süre dağılımı')
    phase_share()
    phases=pd.DataFrame([{'Aşama':label,'Ortalama (ms)':float(m[key]),'Toplam OTA içindeki pay (%)':float(m[key]/m.total_update_ms*100)} for key,label,_ in PHASES])
    st.dataframe(phases.round(3),hide_index=True,width="stretch")
    st.subheader('Tekrarlar arasındaki değişkenlik')
    lines(['total_update_ms'],'ms',errors=True)
    st.caption('Noktalar ortalamadır; hata çubukları ±1 örneklem standart sapmasıdır (güven aralığı değildir). Tek tekrarlı boyutlarda standart sapma gösterilmez.')
    c1,c2,c3,c4=st.columns(4)
    c1.metric('Medyan',f'{number(selected.total_update_ms.median())} ms',help='Ölçümlerin ortanca değeri.')
    c2.metric('P95',f'{number(p95)} ms',help='Ölçülen sürelerin ampirik 95. yüzdelik tahmini; az tekrarda güvenilirliği sınırlıdır.')
    c3.metric('Standart sapma',f'{number(std)} ms' if std is not None else '—',help='Tekrarlar arasındaki değişkenlik (n−1).')
    c4.metric('En uzun tekrar',f'{number(selected.total_update_ms.max())} ms',help='Seçilen model boyutunda gözlenen maksimum süre.')
    fig=go.Figure()
    for i,s in enumerate(sizes):
        vals=raw.loc[raw.target_size_mib==s,'total_update_ms']
        fig.add_box(y=vals.tolist(),name=f'{s:g} MiB',boxpoints='all',jitter=.22,pointpos=0,marker_color=COLORS[i%len(COLORS)])
    chart(fig,height=350,yaxis_title='Toplam OTA (ms)',showlegend=False)
    st.caption('Kutular ve noktalar tek tek tekrarları gösterir. Az örneklemde kutu grafikleri yalnızca betimleyicidir.')

with crypto:
    st.subheader('Sunucu hazırlama maliyeti')
    c1,c2,c3=st.columns(3)
    c1.metric('SHA-256',f'{number(m.sha256_ms,3)} ms',help='ONNX dosyasının hash hesabı.')
    c2.metric('İmzalama aşaması',f'{number(m.sign_stage_ms,3)} ms',help='Model hash kontrolü, anahtar yükleme, imza ve dosyaya yazma dahil.')
    c3.metric('ZIP aşaması',f'{number(m.zip_ms)} ms',help='Hash ve imza kontrolü, sıkıştırma, ZIP kontrolü ve dosya yazımı dahil.')
    lines(['sha256_ms','metadata_ms','sign_stage_ms','zip_ms'],'ms',errors=True)
    st.caption('Bu hazırlık aşamaları bazı kontrolleri tekrar eder; süreleri saf kriptografik işlemlerle toplayarak toplam OTA süresi hesaplanmaz.')
    st.subheader('Saf Ed25519 maliyeti')
    c1,c2=st.columns(2)
    c1.metric('İmzalama',f'{number(m.ed25519_sign_ms,4)} ms',help='Bellekteki metadata üzerinde Ed25519.sign çağrısı.')
    c2.metric('Doğrulama',f'{number(m.ed25519_verify_ms,4)} ms',help='Bellekteki metadata ve imza üzerinde Ed25519.verify çağrısı.')
    lines(['ed25519_sign_ms','ed25519_verify_ms'],'ms',errors=True)
    note('NEDEN BU AYRIM?', 'ONNX verisinin tamamı Ed25519 ile imzalanmaz; imzalanan küçük metadata modelin SHA-256 değerini içerir. Bu yüzden saf imza maliyeti ile model boyutuna bağlı hash ve ZIP maliyeti ayrı değerlendirilir.')

with resources:
    st.subheader('Bellek profili · RSS')
    c1,c2,c3=st.columns(3)
    c1.metric('Başlangıç RSS',f'{number(m.baseline_rss_mib)} MiB')
    c2.metric('Tepe RSS ortalaması',f'{number(m.peak_rss_mib)} MiB')
    c3.metric('Tepe artış ortalaması',f'{number(m.rss_delta_mib)} MiB')
    lines(['baseline_rss_mib','peak_rss_mib','rss_delta_mib'],'MiB',errors=True)
    st.subheader('İşlemci kullanımı')
    c1,c2=st.columns(2)
    c1.metric('Ortalama işlem CPU',f'%{number(m.cpu_percent)}',help='CPU zamanı / duvar saati × 100. Birden fazla çekirdekte %100 üstü mümkündür.')
    c2.metric('Mantıksal çekirdek eşdeğeri',number(m.cpu_percent/100,2),help='Ölçülen süreç CPU süresinin yaklaşık çekirdek eşdeğeri; sistem genelindeki kullanım değildir.')
    lines(['cpu_percent'],'%',errors=True)
    if len(sizes)>1 and size!=min_size and m.cpu_percent<base.cpu_percent and m.atomic_install_ms>base.atomic_install_ms:
        note('OLASI DARBOĞAZ','En küçük modelle karşılaştırıldığında işlem CPU oranı daha düşük, atomik kurulum süresi daha yüksek. I/O beklemesi olası bir açıklamadır; bu deney disk bekleme süresini ölçmediği için kesin sonuç çıkarılamaz.',AMBER)
    st.caption('CPU ve RSS, aynı Python sürecindeki geçici sunucu ile istemciyi birlikte kapsar. RSS tepe değerleri yaklaşık 10 ms aralıklarla örneklenmiştir; gerçek maksimum daha yüksek olabilir.')

with network:
    st.subheader('Yerel HTTP taşıma performansı')
    c1,c2,c3=st.columns(3)
    c1.metric('İndirme süresi',f'{number(m.download_ms)} ms')
    c2.metric('Aktarım hızı',f'{number(m.download_mib_s)} MiB/s')
    c3.metric('Sürüm sorgusu',f'{number(m.latest_ms,3)} ms')
    lines(['download_mib_s'],'MiB/s',errors=True)
    lines(['latest_ms','download_ms'],'ms',errors=True)
    st.subheader('Paket boyutu ve sıkıştırma')
    c1,c2,c3=st.columns(3)
    c1.metric('ONNX',f'{number(m.model_mib,3)} MiB')
    c2.metric('ZIP',f'{number(m.package_mib,3)} MiB')
    c3.metric('Sıkıştırma kazancı',f'%{number(m.compression_savings_pct,4)}',help='Ham model + metadata + imza toplamına göre ZIP kazancı; negatif olabilir.')
    lines(['model_mib','package_mib'],'MiB')
    lines(['compression_savings_pct'],'%',errors=True)
    note('DENEY KOŞULU','Aktarım yerel HTTP üzerinden ölçüldü, gerçek internet hızı değildir. Sentetik rastgele tensorlar zor sıkıştığı için ZIP ve ONNX boyutları birbirine yakın olabilir.')

with runtime:
    st.subheader('ONNX Runtime · yükleme ve tahmin')
    c1,c2=st.columns(2)
    c1.metric('Oturum yükleme',f'{number(m.runtime_load_ms,3)} ms',help='Kurulumdan sonra yeni InferenceSession oluşturma.')
    c2.metric('Tek tahmin',f'{number(m.inference_ms,4)} ms',help='Oturum açıldıktan sonra tek session.run çağrısı.')
    lines(['runtime_load_ms'],'ms',errors=True)
    lines(['inference_ms'],'ms',errors=True)
    note('MODEL SINIRI','Sentetik ONNX modelleri aynı basit hesaplamayı yapar. Dosya boyutu artışı gerçek bir sinir ağının hesaplama karmaşıklığı artışı değildir. Bu iki ölçüm kurulum sonrası ayrı alınmıştır; toplam OTA süresine tekrar eklenmez.')

with records:
    st.subheader('Ham ölçümler')
    metric=st.selectbox('İstatistikte incelenecek metrik',list(METRICS),index=list(METRICS).index('total_update_ms'),format_func=lambda k:f'{METRICS[k][0]} ({METRICS[k][1]})')
    selected_summary=summary[summary.metric==metric].copy()
    selected_summary.loc[selected_summary.n<=1,'std']=np.nan
    st.dataframe(selected_summary.rename(columns={'target_size_mib':'Boyut (MiB)','metric':'Metrik','n':'Tekrar','mean':'Ortalama','median':'Medyan','std':'Std. sapma','min':'Min','max':'Maks','p95':'P95'}),hide_index=True,width="stretch")
    st.dataframe(raw,hide_index=True,width="stretch")
    c1,c2,c3=st.columns(3)
    c1.download_button('Ham ölçümler CSV', (run/'performance_raw.csv').read_bytes(),'performance_raw.csv','text/csv')
    c2.download_button('İstatistikler CSV',(run/'performance_summary.csv').read_bytes(),'performance_summary.csv','text/csv')
    c3.download_button('Deney ortamı JSON',(run/'environment.json').read_bytes(),'environment.json','application/json')
    with st.expander('Deney ortamı ve tekrarlanabilirlik'):
        st.json(environment)
    with st.expander('Önceki Matplotlib grafikleri'):
        for graph in sorted(run.glob('*.png')): st.image(str(graph),caption=graph.name)

st.caption('NEXUS OTA • Ölçümler seçilen deney klasöründen okunur; sonuçlar değiştirilmez.')
