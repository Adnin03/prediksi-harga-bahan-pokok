import streamlit as st
import pandas as pd
import pickle
import plotly.graph_objects as go

# ─── CONFIG ───────────────────────────────────────────────
st.set_page_config(
    page_title="PanganCast — Prediksi Harga Bahan Pokok",
    page_icon="🛒",
    layout="wide"
)

# ─── LOAD DATA ────────────────────────────────────────────
@st.cache_data
def load_data():
    with open('all_forecasts.pkl', 'rb') as f:
        all_forecasts = pickle.load(f)
    with open('all_metrics.pkl', 'rb') as f:
        all_metrics = pickle.load(f)
    df_agg = pd.read_csv('df_agg.csv', parse_dates=['date'])
    return all_forecasts, all_metrics, df_agg

all_forecasts, all_metrics, df_agg = load_data()

# Mapping nama komoditas ke Bahasa Indonesia
commodity_map = {
    'Rice': 'Beras',
    'Rice (medium quality)': 'Beras (Kualitas Medium)',
    'Rice (high quality)': 'Beras (Kualitas Premium)',
    'Rice (low quality)': 'Beras (Kualitas Rendah)',
    'Wheat flour': 'Tepung Terigu',
    'Eggs': 'Telur Ayam',
    'Eggs (broiler)': 'Telur Ayam Broiler',
    'Meat (beef)': 'Daging Sapi',
    'Meat (beef, first quality)': 'Daging Sapi (Kualitas 1)',
    'Meat (beef, second quality)': 'Daging Sapi (Kualitas 2)',
    'Meat (chicken)': 'Daging Ayam',
    'Meat (chicken, broiler)': 'Daging Ayam Broiler',
    'Milk (condensed)': 'Susu Kental Manis',
    'Sugar': 'Gula',
    'Sugar (local)': 'Gula Lokal',
    'Sugar (premium)': 'Gula Premium',
    'Oil (vegetable)': 'Minyak Goreng',
    'Oil (vegetable, bulk)': 'Minyak Goreng Curah',
    'Oil (vegetable, packaged)': 'Minyak Goreng Kemasan',
    'Fuel (kerosene)': 'Minyak Tanah',
    'Chili (red)': 'Cabai Merah',
    'Chili (red, curly)': 'Cabai Merah Keriting',
    'Chili (red, large)': 'Cabai Merah Besar',
    "Chili (bird's eye)": 'Cabai Rawit',
    "Chili (bird's eye, green)": 'Cabai Rawit Hijau',
    "Chili (bird's eye, red)": 'Cabai Rawit Merah',
    'Garlic': 'Bawang Putih',
    'Garlic (medium)': 'Bawang Putih (Medium)',
    'Onions (shallot)': 'Bawang Merah',
    'Onions (shallot, medium)': 'Bawang Merah (Medium)',
}

# Balik mapping untuk keperluan lookup
commodity_map_reverse = {v: k for k, v in commodity_map.items()}

# ─── HEADER ───────────────────────────────────────────────
st.title("🛒 PanganCast")
st.markdown("#### Prediksi Harga Bahan Pokok Indonesia")
st.markdown("Data historis dari **WFP (World Food Programme)** · Model **Prophet**")
st.divider()

# ─── SIDEBAR ──────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Pengaturan")
    
    commodity_list_id = sorted([
    commodity_map.get(c, c) for c in all_forecasts.keys()
    ])
    selected_id = st.selectbox("Pilih Komoditas", commodity_list_id)
    selected = commodity_map_reverse.get(selected_id, selected_id)
    
    periods = st.slider(
    "Prediksi berapa bulan ke depan?",
    min_value=3,
    max_value=50,
    value=12,
    step=1
    )

# ─── AMBIL DATA KOMODITAS ─────────────────────────────────
forecast = all_forecasts[selected]
metrics = all_metrics.get(selected, None)
df_historis = df_agg[df_agg['commodity'] == selected].copy()

# Batas prediksi sesuai slider
last_date = df_historis['date'].max()
forecast_filtered = forecast[forecast['ds'] <= 
    pd.Timestamp(last_date) + pd.DateOffset(months=periods)]

# Hitung harga
harga_terakhir = df_historis.sort_values('date')['price'].iloc[-1]
harga_prediksi = forecast_filtered.tail(1)['yhat'].values[0]
perubahan = ((harga_prediksi - harga_terakhir) / harga_terakhir) * 100

# ─── WARNING UNTUK KOMODITAS VOLATILE ────────────────────
if metrics and metrics['MAPE'] > 20:
    st.warning(
        f"⚠️ **Peringatan:** Komoditas **{selected}** memiliki tingkat "
        f"volatilitas tinggi (MAPE {metrics['MAPE']}%). "
        f"Prediksi mungkin kurang akurat karena harga sangat dipengaruhi "
        f"cuaca, musim panen, dan kebijakan impor."
    )

# ─── METRIK RINGKASAN ─────────────────────────────────────
# Hitung bulan target prediksi
from dateutil.relativedelta import relativedelta
import locale

target_date = pd.Timestamp(last_date) + relativedelta(months=periods)
target_date_str = target_date.strftime('%B %Y')

# Ganti jumlah kolom jadi 3 (hapus MAPE)
col1, col2, col3 = st.columns(3)

with col1:
    st.metric(
        "Harga Terakhir",
        f"Rp {harga_terakhir:,.0f}",
        help="Harga rata-rata bulan terakhir di data"
    )

with col2:
    st.metric(
        f"Prediksi pada {target_date_str}",
        f"Rp {harga_prediksi:,.0f}",
        delta=f"{perubahan:+.1f}%"
    )

with col3:
    if metrics:
        st.metric(
            "Rata-rata Error",
            f"Rp {metrics['MAE']:,.0f}",
            help="Rata-rata selisih prediksi vs harga aktual"
        )
st.divider()

# ─── GRAFIK UTAMA ─────────────────────────────────────────
st.subheader(f"📈 Grafik Harga — {selected_id}")

fig = go.Figure()

# Data historis
fig.add_trace(go.Scatter(
    x=df_historis['date'],
    y=df_historis['price'],
    name='Harga Historis',
    line=dict(color='#2196F3', width=2),
    mode='lines'
))

# Area prediksi (rentang atas-bawah)
forecast_future = forecast_filtered[
    forecast_filtered['ds'] > last_date
]
fig.add_trace(go.Scatter(
    x=pd.concat([forecast_future['ds'], 
                 forecast_future['ds'].iloc[::-1]]),
    y=pd.concat([forecast_future['yhat_upper'], 
                 forecast_future['yhat_lower'].iloc[::-1]]),
    fill='toself',
    fillcolor='rgba(255, 152, 0, 0.2)',
    line=dict(color='rgba(255,255,255,0)'),
    name='Rentang Prediksi',
    showlegend=True
))

# Garis prediksi
fig.add_trace(go.Scatter(
    x=forecast_future['ds'],
    y=forecast_future['yhat'],
    name='Prediksi',
    line=dict(color='#FF9800', width=2, dash='dash'),
    mode='lines'
))

fig.update_layout(
    height=450,
    hovermode='x unified',
    legend=dict(orientation='h', y=-0.2),
    xaxis_title='Tanggal',
    yaxis_title='Harga (IDR/kg)',
    plot_bgcolor='white',
    paper_bgcolor='white',
    xaxis=dict(showgrid=True, gridcolor='#f0f0f0'),
    yaxis=dict(showgrid=True, gridcolor='#f0f0f0')
)

st.plotly_chart(fig, use_container_width=True)

# ─── TABEL PREDIKSI ───────────────────────────────────────
with st.expander("📋 Lihat Tabel Prediksi"):
    df_table = forecast_future[['ds', 'yhat', 
                                 'yhat_lower', 'yhat_upper']].copy()
    df_table.columns = ['Bulan', 'Prediksi (Rp)', 
                         'Batas Bawah (Rp)', 'Batas Atas (Rp)']
    df_table['Bulan'] = df_table['Bulan'].dt.strftime('%B %Y')
    df_table['Prediksi (Rp)'] = df_table['Prediksi (Rp)'].apply(
        lambda x: f"Rp {x:,.0f}")
    df_table['Batas Bawah (Rp)'] = df_table['Batas Bawah (Rp)'].apply(
        lambda x: f"Rp {x:,.0f}")
    df_table['Batas Atas (Rp)'] = df_table['Batas Atas (Rp)'].apply(
        lambda x: f"Rp {x:,.0f}")
    st.dataframe(df_table, use_container_width=True, hide_index=True)

# ─── FOOTER ───────────────────────────────────────────────
st.divider()
st.caption(
    "📊 Data: World Food Programme (WFP) · "
    "Model: Facebook Prophet · "
    "Dibuat oleh Adnin Danil Azkia"
)