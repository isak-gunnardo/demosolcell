import streamlit as st
import pandas as pd
import plotly.express as px

# ---------------------------------------------------------
# ⚙️ OMRÅDEN OCH FILER
# ---------------------------------------------------------
AREAS = {
    "Ekenässjön": {
        "file": "Solcells_leads.csv",
        "name": "Ekenässjön",
        "columns": {
            "X": "lon",
            "Y": "lat",
            "Taklutning_median": "Taklutning",
            "aspekt_median": "Riktning",
            "adressomrade_faststalltnamn": "Gatuadress",
            "adressplatsnummer": "Husnummer",
            "bokstavstillagg": "Bokstav",
            "postnummer": "Postnummer",
            "postort": "Postort",
            "kommunnamn": "Kommun",
            "Takarea_m2": "Takarea",
            "sol_median": "Soltimmar",
            "MedianInkomstinkomst_Field4": "Inkomst"
        }
    },
    "Jönköping": {
        "file": "FINAL_V1.csv",
        "name": "Jönköping",
        "columns": {
            "X": "lon",
            "Y": "lat",
            "lutning_median": "Taklutning",
            "aspekt_median": "Riktning",
            "adressomrade_faststalltnamn": "Gatuadress",
            "adressplatsnummer": "Husnummer",
            "bokstavstillagg": "Bokstav",
            "postnummer": "Postnummer",
            "postort": "Postort",
            "kommunnamn": "Kommun",
            "Takarea_m2": "Takarea",
            "sol_median": "Soltimmar",
            "Inkomstjkpglan — 000005FW_Field4": "Inkomst"
        }
    }
}
# ---------------------------------------------------------

st.set_page_config(page_title="Sesol Solar Scout", layout="wide", page_icon="☀️")

# Områdesväljare längst upp
st.markdown("### 📍 Välj område")
selected_area = st.selectbox(
    "Vilket område vill du analysera?",
    options=list(AREAS.keys()),
    index=0
)

area_config = AREAS[selected_area]
COLUMN_MAP = area_config["columns"]

# --- 1. Ladda och städa data ---
@st.cache_data
def load_data(filename, column_map):
    try:
        # Läser in CSV-filen
        df = pd.read_csv(filename)
        
        # Byt namn på kolumnerna baserat på inställningarna ovan
        existing_cols = {key: val for key, val in column_map.items() if key in df.columns}
        df = df.rename(columns=existing_cols)
        
        # Konvertera inkomst till numeriskt värde (multiplicera med 1000 eftersom det är i tusentals)
        if 'Inkomst' in df.columns:
            df['Inkomst'] = pd.to_numeric(df['Inkomst'], errors='coerce') * 1000
        
        # Säkerställ att vi har koordinater
        if 'lat' not in df.columns or 'lon' not in df.columns:
            st.error("⚠️ Hittar inga koordinater! Valde du 'AS_XY' under 'Layer Options' -> 'Geometry' när du exporterade från QGIS?")
            st.stop()
        
        # Konvertera från SWEREF99 TM till WGS84 (lat/lon)
        # Om koordinaterna är stora (över 1000), är de i SWEREF99 TM format
        if df['lon'].mean() > 1000:
            try:
                from pyproj import Transformer
                # SWEREF99 TM (EPSG:3006) till WGS84 (EPSG:4326)
                transformer = Transformer.from_crs("EPSG:3006", "EPSG:4326", always_xy=True)
                df['lon'], df['lat'] = transformer.transform(df['lon'].values, df['lat'].values)
            except ImportError:
                st.error("⚠️ Paketet 'pyproj' behövs för att konvertera koordinater. Installera det med: pip install pyproj")
                st.stop()
            
        return df
    except FileNotFoundError:
        return None

# Ladda data baserat på valt område
df = load_data(area_config["file"], COLUMN_MAP)

# --- 2. Kontroll om filen saknas ---
if df is None:
    st.error(f"❌ Hittar inte filen '{area_config['file']}'")
    st.info("Gör så här: Lägg din exporterade CSV-fil i samma mapp som denna python-fil.")
    st.stop()

# --- VÄDERSTRECK FUNKTION ---
def get_compass_text(degrees):
    """Omvandlar grader (0-360) till text (Norr, Söder, etc)"""
    # Hantera om värdet saknas
    if pd.isna(degrees):
        return "Okänd"
    
    # Normalisera om det skulle finnas negativa tal
    degrees = degrees % 360
    
    if 337.5 <= degrees or degrees < 22.5:
        return "Norr (Skugga)"
    elif 22.5 <= degrees < 67.5:
        return "Nordöst"
    elif 67.5 <= degrees < 112.5:
        return "Öster (Morgonsol)"
    elif 112.5 <= degrees < 157.5:
        return "Sydöst 🌤️"
    elif 157.5 <= degrees < 202.5:
        return "Söder (Toppen!) ☀️"
    elif 202.5 <= degrees < 247.5:
        return "Sydväst 🌤️"
    elif 247.5 <= degrees < 292.5:
        return "Väster (Kvällssol)"
    elif 292.5 <= degrees < 337.5:
        return "Nordväst"
    else:
        return "Okänd"

# Använd funktionen för att skapa en ny kolumn med text
if "Riktning" in df.columns:
    # 'apply' kör funktionen på varje rad i tabellen
    df["Väderstreck"] = df["Riktning"].apply(get_compass_text)

# --- 3. Sidopanel (Filter) ---
st.sidebar.title("🔍 Filter")
st.sidebar.markdown("Justera kriterierna för dina leads:")

# Filter: Inkomst (Hantera om kolumnen saknas)
if "Inkomst" in df.columns:
    min_inc, max_inc = int(df["Inkomst"].min()), int(df["Inkomst"].max())
    inkomst_filter = st.sidebar.slider("💰 Minsta Inkomst (kr)", min_inc, max_inc, 250000)
else:
    st.sidebar.warning("Ingen inkomst-data hittades.")
    inkomst_filter = 0

# Filter: Taklutning (15-60 grader är ofta bäst för solceller)
if "Taklutning" in df.columns:
    lutning_range = st.sidebar.slider("🏠 Taklutning (grader)", 0, 90, (15, 60))
else:
    lutning_range = (0, 90)

# Filter: Riktning (180 = Söder, 90 = Öster, 270 = Väster)
if "Riktning" in df.columns:
    st.sidebar.caption("180° = Söderläge (Bäst)")
    riktning_range = st.sidebar.slider("🧭 Väderstreck (Grader)", 0, 360, (135, 225))
else:
    riktning_range = (0, 360)

# --- 4. Filtrera Datan ---
# Vi skapar en kopia och applicerar filter
filtered_df = df.copy()

if "Inkomst" in filtered_df.columns:
    filtered_df = filtered_df[filtered_df["Inkomst"] >= inkomst_filter]

if "Taklutning" in filtered_df.columns:
    # Inkludera även hus MED saknade värden (de filtreras inte bort)
    filtered_df = filtered_df[
        (filtered_df["Taklutning"].isna()) |  # Saknas data? Behåll dem!
        ((filtered_df["Taklutning"] >= lutning_range[0]) & 
         (filtered_df["Taklutning"] <= lutning_range[1]))
    ]

if "Riktning" in filtered_df.columns:
    # Inkludera även hus MED saknade värden (de filtreras inte bort)
    filtered_df = filtered_df[
        (filtered_df["Riktning"].isna()) |  # Saknas data? Behåll dem!
        ((filtered_df["Riktning"] >= riktning_range[0]) & 
         (filtered_df["Riktning"] <= riktning_range[1]))
    ]

# --- 5. Huvud-UI ---
st.title(f"☀️ Solcells potential: {selected_area}")
st.markdown(f"Vi hittade **{len(filtered_df)}** heta leads som matchar dina kriterier.")

# Layout: Karta till vänster, Tabell till höger (eller under på mobil)
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("📍 Karta över leads")
    if not filtered_df.empty:
        # Skapa karta med Plotly
        # För att undvika NaN-problem, skapa en temporär kolumn för size
        plot_df = filtered_df.copy()
        
        # Fyll NaN-värden i Taklutning med ett standardvärde (10) för visualisering
        if "Taklutning" in plot_df.columns:
            plot_df["Taklutning_plot"] = plot_df["Taklutning"].fillna(10)
            use_size = "Taklutning_plot"
        else:
            use_size = None
        
        # Skapa en kombinerad adresskolumn för hover
        if "Gatuadress" in plot_df.columns and "Husnummer" in plot_df.columns:
            if "Bokstav" in plot_df.columns:
                plot_df["Adress"] = plot_df.apply(
                    lambda row: f"{row['Gatuadress']} {int(row['Husnummer'])}{row['Bokstav']}" 
                    if pd.notna(row['Bokstav']) 
                    else f"{row['Gatuadress']} {int(row['Husnummer'])}", 
                    axis=1
                )
            else:
                plot_df["Adress"] = plot_df.apply(
                    lambda row: f"{row['Gatuadress']} {int(row['Husnummer'])}", 
                    axis=1
                )
        
        # Bygg hover_data med bara kolumner som finns
        hover_cols = [col for col in ["Adress", "Takarea", "Soltimmar", "Väderstreck", "Taklutning"] 
                      if col in plot_df.columns]
        
        # Använd Soltimmar för färgkodning om tillgängligt
        if "Soltimmar" in plot_df.columns:
            color_col = "Soltimmar"
            color_scale = "YlOrRd"  # Gul till Orange till Röd (mer soltimmar = varmare färg)
        else:
            color_col = None
            color_scale = None
        
        fig = px.scatter_mapbox(
            plot_df,
            lat="lat",
            lon="lon",
            color=color_col,
            size=use_size,
            hover_data=hover_cols,
            color_continuous_scale=color_scale,
            zoom=13,
            height=600,
            labels={"Soltimmar": "Soltimmar/dag"}
        )
        fig.update_layout(mapbox_style="open-street-map")  # OpenStreetMap fungerar utan API-nyckel
        fig.update_layout(margin={"r":0,"t":0,"l":0,"b":0})
        
        # Aktivera zoom och pan med musen
        config = {
            'scrollZoom': True,  # Aktivera zoom med mushjulet
            'displayModeBar': True,  # Visa verktygsfältet
            'displaylogo': False  # Dölj Plotly-loggan
        }
        
        st.plotly_chart(fig, use_container_width=True, config=config)
    else:
        st.warning("Inga hus matchar filtren. Testa att bredda sökningen!")

with col2:
    st.subheader("📋 Topplista (sorterad efter soltimmar)")

    
    # Skapa en kombinerad kolumn för adress (gatuadress + husnummer + bokstav)
    display_df = filtered_df.copy()
    
    if "Gatuadress" in display_df.columns and "Husnummer" in display_df.columns:
        # Kombinera gatuadress med husnummer och eventuell bokstav
        if "Bokstav" in display_df.columns:
            display_df["Adress"] = display_df.apply(
                lambda row: f"{row['Gatuadress']} {int(row['Husnummer'])}{row['Bokstav']}" 
                if pd.notna(row['Bokstav']) 
                else f"{row['Gatuadress']} {int(row['Husnummer'])}", 
                axis=1
            )
        else:
            display_df["Adress"] = display_df.apply(
                lambda row: f"{row['Gatuadress']} {int(row['Husnummer'])}", 
                axis=1
            )
    elif "Gatuadress" in display_df.columns:
        display_df["Adress"] = display_df["Gatuadress"]
    elif "Husnummer" in display_df.columns:
        if "Bokstav" in display_df.columns:
            display_df["Adress"] = display_df.apply(
                lambda row: f"{int(row['Husnummer'])}{row['Bokstav']}" 
                if pd.notna(row['Bokstav']) 
                else str(int(row['Husnummer'])), 
                axis=1
            )
        else:
            display_df["Adress"] = display_df["Husnummer"].astype(int).astype(str)
    
    # Definiera kolumnordningen (med Adress istället för Gatuadress och Husnummer)
    desired_order = ["Adress", "Takarea", "Soltimmar", "Väderstreck", "Taklutning", "Inkomst", "Postnummer", "Postort", "Kommun"]
    
    # Formatera Inkomst om kolumnen finns
    if "Inkomst" in display_df.columns:
        display_df["Inkomst"] = display_df["Inkomst"].apply(
            lambda x: f"{int(x):,} kr".replace(",", " ") if pd.notna(x) else "-"
        )
    
    # Formatera Soltimmar om kolumnen finns
    if "Soltimmar" in display_df.columns:
        display_df["Soltimmar"] = display_df["Soltimmar"].apply(
            lambda x: f"{x:.1f} h/dag" if pd.notna(x) else "-"
        )
    
    # Formatera Takarea om kolumnen finns
    if "Takarea" in display_df.columns:
        display_df["Takarea"] = display_df["Takarea"].apply(
            lambda x: f"{int(x)} m²" if pd.notna(x) else "-"
        )
    
    # Formatera Taklutning om kolumnen finns
    if "Taklutning" in display_df.columns:
        display_df["Taklutning"] = display_df["Taklutning"].apply(
            lambda x: f"{x:.1f}°" if pd.notna(x) else "-"
        )
    
    # Visa bara kolumner som finns i önskad ordning
    cols_to_show = [c for c in desired_order if c in display_df.columns]
    
    # Sortera efter Soltimmar (högst först) om det finns, annars efter Takarea
    if "Soltimmar" in display_df.columns and display_df["Soltimmar"].notna().any():
        # Behöver sortera på den numeriska versionen innan formatering
        temp_sort_df = filtered_df.copy()
        if "Gatuadress" in temp_sort_df.columns and "Husnummer" in temp_sort_df.columns:
            if "Bokstav" in temp_sort_df.columns:
                temp_sort_df["Adress"] = temp_sort_df.apply(
                    lambda row: f"{row['Gatuadress']} {int(row['Husnummer'])}{row['Bokstav']}" 
                    if pd.notna(row['Bokstav']) 
                    else f"{row['Gatuadress']} {int(row['Husnummer'])}", 
                    axis=1
                )
            else:
                temp_sort_df["Adress"] = temp_sort_df.apply(
                    lambda row: f"{row['Gatuadress']} {int(row['Husnummer'])}", 
                    axis=1
                )
        display_df = temp_sort_df.sort_values(by="Soltimmar", ascending=False, na_position='last')
        
        # Formatera efter sortering
        if "Soltimmar" in display_df.columns:
            display_df["Soltimmar"] = display_df["Soltimmar"].apply(
                lambda x: f"{x:.1f} h/dag" if pd.notna(x) else "-"
            )
        if "Takarea" in display_df.columns:
            display_df["Takarea"] = display_df["Takarea"].apply(
                lambda x: f"{int(x)} m²" if pd.notna(x) else "-"
            )
        if "Taklutning" in display_df.columns:
            display_df["Taklutning"] = display_df["Taklutning"].apply(
                lambda x: f"{x:.1f}°" if pd.notna(x) else "-"
            )
        
    st.dataframe(display_df[cols_to_show], height=600, hide_index=True)

# Ladda ner-knapp
st.sidebar.markdown("---")
csv = filtered_df.to_csv(index=False).encode('utf-8')
st.sidebar.download_button(
    label="📥 Ladda ner lista som CSV",
    data=csv,
    file_name='heta_leads_ekenassjon.csv',
    mime='text/csv',
)