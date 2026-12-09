import io
import json
import math
import os
import random
import urllib.request
import zipfile
from datetime import datetime

import pandas as pd
import streamlit as st

try:
    from streamlit_js_eval import get_geolocation
    HAS_JS_EVAL = True
except ImportError:
    HAS_JS_EVAL = False

try:
    from us_counties import US_STATES_AND_COUNTIES
except ImportError:
    if os.path.exists("us_counties.json"):
        with open("us_counties.json", "r", encoding="utf-8") as f:
            US_STATES_AND_COUNTIES = json.load(f)
    else:
        US_STATES_AND_COUNTIES = {
            "Alabama": ["Autauga", "Baldwin", "Jefferson", "Madison", "Mobile", "Montgomery"],
            "California": ["Alameda", "Los Angeles", "Orange", "Sacramento", "San Diego"],
            "Florida": ["Broward", "Duval", "Hillsborough", "Miami-Dade", "Orange"],
            "Georgia": ["Chatham", "Cobb", "DeKalb", "Fulton", "Gwinnett"],
            "New York": ["Bronx", "Kings", "New York", "Queens", "Richmond"],
            "Texas": ["Bexar", "Dallas", "Harris", "Tarrant", "Travis"],
        }

st.set_page_config(
    page_title="Cafe Game & Plant Logger",
    page_icon="☕",
    layout="wide",
)

BACKUP_FILE = "cafe_game_backup.json"


def load_backup():
    if os.path.exists(BACKUP_FILE):
        try:
            with open(BACKUP_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_backup():
    try:
        df_records = st.session_state.plant_df.to_dict(orient="records")
        payload = {
            "stars": st.session_state.stars,
            "plant_records": df_records,
            "cafe_stage": st.session_state.cafe_stage,
            "prestige": st.session_state.prestige,
            "day": st.session_state.day,
            "pantry": st.session_state.pantry,
            "menu_prices": st.session_state.menu_prices,
            "active_menu": st.session_state.active_menu,
            "competitors": st.session_state.competitors,
            "daily_customers": st.session_state.daily_customers,
            "promo_boost_days": st.session_state.promo_boost_days,
            "rival_news": st.session_state.rival_news,
            "difficulty": st.session_state.difficulty,
            "game_over": st.session_state.game_over,
            "game_over_reason": st.session_state.game_over_reason,
        }
        with open(BACKUP_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    except Exception:
        pass


COLUMNS = [
    "Submission ID",
    "Date",
    "Common Name",
    "Scientific Name",
    "Plant Type",
    "Infestation Level",
    "State",
    "County",
    "Latitude",
    "Longitude",
    "GPS Accuracy (m)",
    "Notes",
    "Photo Filename",
]

DIFFICULTY_SETTINGS = {
    "Easy": {
        "growth_mult": 0.65,
        "poach_mult": 0.65,
        "rival_income_mult": 0.75,
        "promo_chance": 0.15,
        "prestige_drain_mult": 0.5,
        "desc": "Slower rival growth, lighter customer poaching, and smaller rival star gains.",
    },
    "Normal": {
        "growth_mult": 1.0,
        "poach_mult": 1.0,
        "rival_income_mult": 1.0,
        "promo_chance": 0.30,
        "prestige_drain_mult": 1.0,
        "desc": "Balanced competition—rivals expand steadily, run flash sales, and merge if unchecked.",
    },
    "Hard": {
        "growth_mult": 1.45,
        "poach_mult": 1.35,
        "rival_income_mult": 1.40,
        "promo_chance": 0.45,
        "prestige_drain_mult": 1.5,
        "desc": "Cutthroat market—rivals earn stars fast, aggressively merge, and hunt for hostile takeovers!",
    },
}

DEFAULT_COMPETITORS = [
    {
        "id": "bean_there",
        "name": "Bean There",
        "tagline": "Cozy neighborhood drip & pastry nook",
        "image": "images/rival_bean_there.png",
        "emoji": "🫘",
        "popularity": 120,
        "stars": 450,
        "prestige": 15,
        "daily_profit": 45,
        "daily_customers": 8,
        "prestige_bonus": 5,
        "aggression": 1,
        "promo_active": False,
        "owned": False,
        "absorbed_by": "",
    },
    {
        "id": "daily_grind",
        "name": "Daily Grind",
        "tagline": "Fast commuter espresso counter",
        "image": "images/rival_daily_grind.png",
        "emoji": "⚡",
        "popularity": 260,
        "stars": 850,
        "prestige": 30,
        "daily_profit": 85,
        "daily_customers": 14,
        "prestige_bonus": 10,
        "aggression": 2,
        "promo_active": False,
        "owned": False,
        "absorbed_by": "",
    },
    {
        "id": "roast_toast",
        "name": "Roast & Toast",
        "tagline": "Artisanal pour-over & botanical tea bar",
        "image": "images/rival_roast_toast.png",
        "emoji": "🔥",
        "popularity": 420,
        "stars": 1300,
        "prestige": 50,
        "daily_profit": 140,
        "daily_customers": 22,
        "prestige_bonus": 18,
        "aggression": 3,
        "promo_active": False,
        "owned": False,
        "absorbed_by": "",
    },
    {
        "id": "velvet_espresso",
        "name": "Velvet Espresso",
        "tagline": "Luxury flagship roastery & lounge",
        "image": "images/rival_velvet_espresso.png",
        "emoji": "👑",
        "popularity": 680,
        "stars": 1950,
        "prestige": 80,
        "daily_profit": 230,
        "daily_customers": 35,
        "prestige_bonus": 30,
        "aggression": 4,
        "promo_active": False,
        "owned": False,
        "absorbed_by": "",
    },
]

RECIPES = {
    "Field Espresso": {
        "ingredients": {"Coffee Beans": 1},
        "base_sweet_spot": 15,
        "steps": ["Grind Dark Roast", "Tamp Puck", "Pull 25s Shot"],
    },
    "Honey Oat Latte": {
        "ingredients": {"Coffee Beans": 1, "Oat Milk": 1, "Wildflower Honey": 1},
        "base_sweet_spot": 19,
        "steps": ["Pull Espresso", "Swirl Wildflower Honey", "Steam Silky Oat Milk"],
    },
    "Botanical Matcha Fizz": {
        "ingredients": {"Botanical Matcha": 1, "Wildflower Honey": 1},
        "base_sweet_spot": 22,
        "steps": ["Sift Matcha", "Whisk Microfoam", "Pour Over Sparkling Ice"],
    },
    "Velvet Vanilla Cold Brew": {
        "ingredients": {"Coffee Beans": 1, "Oat Milk": 1, "Rare Vanilla Pod": 1},
        "base_sweet_spot": 26,
        "steps": ["Infuse Vanilla Bean", "Strain Cold Brew", "Float Velvet Cream"],
    },
}

INGREDIENT_SHOP = {
    "Coffee Beans": {"cost": 12, "bundle": 3, "value_mod": 0},
    "Oat Milk": {"cost": 14, "bundle": 3, "value_mod": 1},
    "Wildflower Honey": {"cost": 18, "bundle": 2, "value_mod": 2},
    "Botanical Matcha": {"cost": 25, "bundle": 2, "value_mod": 4},
    "Rare Vanilla Pod": {"cost": 35, "bundle": 2, "value_mod": 6},
}


def get_competitor_price(comp: dict) -> int:
    return 2000 + int(comp.get("popularity", 0))


def get_player_buyout_valuation(cafe_stage: int, prestige: int, player_stars: int) -> int:
    return 1800 + (cafe_stage * 600) + (prestige * 25) + (player_stars // 4)


def get_hidden_sweet_spot(drink: str) -> int:
    recipe = RECIPES[drink]
    return recipe["base_sweet_spot"] + sum(
        INGREDIENT_SHOP[i]["value_mod"] for i in recipe["ingredients"]
    )


def get_demand_weight(drink: str, price: int, rival_pressure: float = 0.0) -> float:
    sweet = get_hidden_sweet_spot(drink)
    diff = price - sweet
    if diff <= -6:
        base = 3.2
    elif diff <= -2:
        base = 2.4
    elif abs(diff) <= 2:
        base = 1.8
    elif diff <= 5:
        base = 0.95
    elif diff <= 9:
        base = 0.40
    else:
        base = 0.12

    if diff > 2 and rival_pressure > 0:
        penalty = max(0.25, 1.0 - (rival_pressure * 0.45))
        base *= penalty
    return max(0.05, base)


def get_active_rivals(competitors: list) -> list:
    return [
        c for c in competitors
        if not c.get("owned", False) and not c.get("absorbed_by", "")
    ]


def calculate_rival_threat(competitors: list, player_prestige: int, promo_boost_days: int, difficulty: str):
    diff_cfg = DIFFICULTY_SETTINGS.get(difficulty, DIFFICULTY_SETTINGS["Normal"])
    unowned = get_active_rivals(competitors)
    if not unowned:
        return {
            "unowned_count": 0,
            "total_rival_pop": 0,
            "stolen_customers": 0,
            "prestige_drain": 0,
            "pressure_ratio": 0.0,
            "threat_level": "Monopolized (No Rivals Left)",
            "active_promos": [],
        }

    total_rival_pop = sum(int(c.get("popularity", 0)) for c in unowned)
    active_promos = [c["name"] for c in unowned if c.get("promo_active", False)]

    player_defense = max(10, player_prestige * 18 + (350 if promo_boost_days > 0 else 0))
    pressure_ratio = min(1.5, total_rival_pop / (total_rival_pop + player_defense))

    raw_stolen = (total_rival_pop / 110.0) * (1.0 + 0.35 * len(active_promos)) * diff_cfg["poach_mult"]
    stolen_customers = int(round(raw_stolen))
    if promo_boost_days > 0:
        stolen_customers = max(0, int(stolen_customers * 0.5))

    prestige_drain = 0
    if total_rival_pop > player_prestige * 25:
        raw_drain = (1 + len(active_promos) + (total_rival_pop - player_prestige * 25) // 450) * diff_cfg["prestige_drain_mult"]
        prestige_drain = min(8, int(round(raw_drain)))
        if promo_boost_days > 0:
            prestige_drain = max(0, prestige_drain - 2)

    if pressure_ratio >= 0.72:
        threat_level = "🔴 CRITICAL THREAT"
    elif pressure_ratio >= 0.48:
        threat_level = "🟠 HIGH THREAT"
    elif pressure_ratio >= 0.25:
        threat_level = "🟡 MODERATE THREAT"
    else:
        threat_level = "🟢 LOW THREAT"

    return {
        "unowned_count": len(unowned),
        "total_rival_pop": total_rival_pop,
        "stolen_customers": stolen_customers,
        "prestige_drain": prestige_drain,
        "pressure_ratio": pressure_ratio,
        "threat_level": threat_level,
        "active_promos": active_promos,
    }


def start_new_cafe():
    """
    Starts a fresh cafe run:
    - Keeps player's Stars, Prestige, Pantry, Menu Prices, and Active Menu
    - Resets Cafe Stage to 1 and Day to 1
    - Releases all CPUs bought by the player AND all CPUs bought by other CPUs,
      while each CPU keeps its accumulated Stars, Prestige, and Popularity!
    """
    st.session_state.cafe_stage = 1
    st.session_state.day = 1
    st.session_state.promo_boost_days = 0
    st.session_state.current_order = None
    st.session_state.last_order_feedback = ""
    st.session_state.game_over = False
    st.session_state.game_over_reason = ""

    # Release all CPU buyouts (both player-owned and rival-absorbed), preserving each CPU's stars, prestige, and popularity
    default_by_id = {d["id"]: d for d in DEFAULT_COMPETITORS}
    for comp in st.session_state.competitors:
        comp["owned"] = False
        comp["absorbed_by"] = ""
        comp["promo_active"] = False
        base = default_by_id.get(comp["id"])
        if base:
            comp["daily_profit"] = base["daily_profit"]
            comp["daily_customers"] = base["daily_customers"]
            comp["prestige_bonus"] = base["prestige_bonus"]

    st.session_state.rival_news = (
        "New cafe launched! You kept your Stars & Prestige, and all 4 CPU rivals are independent again with their own Stars & Prestige!"
    )
    save_backup()


def init_state():
    saved = load_backup()
    if "stars" not in st.session_state:
        st.session_state.stars = saved.get("stars", 0)
    if "plant_df" not in st.session_state:
        records = saved.get("plant_records", [])
        if records:
            st.session_state.plant_df = pd.DataFrame(records, columns=COLUMNS)
        else:
            st.session_state.plant_df = pd.DataFrame(columns=COLUMNS)
    if "photo_store" not in st.session_state:
        st.session_state.photo_store = {}
    if "form_nonce" not in st.session_state:
        st.session_state.form_nonce = 0
    if "gps_lat" not in st.session_state:
        st.session_state.gps_lat = ""
    if "gps_lon" not in st.session_state:
        st.session_state.gps_lon = ""
    if "gps_acc" not in st.session_state:
        st.session_state.gps_acc = ""
    if "gps_state" not in st.session_state:
        st.session_state.gps_state = ""
    if "gps_county" not in st.session_state:
        st.session_state.gps_county = ""
    if "trigger_gps" not in st.session_state:
        st.session_state.trigger_gps = False

    # Tab 2 Cafe Game state
    if "cafe_stage" not in st.session_state:
        st.session_state.cafe_stage = saved.get("cafe_stage", 1)
    if "prestige" not in st.session_state:
        st.session_state.prestige = saved.get("prestige", 20)
    if "day" not in st.session_state:
        st.session_state.day = saved.get("day", 1)
    if "pantry" not in st.session_state:
        st.session_state.pantry = saved.get(
            "pantry",
            {
                "Coffee Beans": 5,
                "Oat Milk": 4,
                "Wildflower Honey": 3,
                "Botanical Matcha": 2,
                "Rare Vanilla Pod": 1,
            },
        )
    if "menu_prices" not in st.session_state:
        st.session_state.menu_prices = saved.get(
            "menu_prices",
            {
                "Field Espresso": 15,
                "Honey Oat Latte": 18,
                "Botanical Matcha Fizz": 22,
                "Velvet Vanilla Cold Brew": 26,
            },
        )
    if "active_menu" not in st.session_state:
        st.session_state.active_menu = saved.get(
            "active_menu",
            {
                "Field Espresso": True,
                "Honey Oat Latte": True,
                "Botanical Matcha Fizz": True,
                "Velvet Vanilla Cold Brew": True,
            },
        )
    if "competitors" not in st.session_state:
        loaded_comps = saved.get("competitors", [dict(c) for c in DEFAULT_COMPETITORS])
        for c in loaded_comps:
            c.setdefault("stars", 600)
            c.setdefault("prestige", 20)
            c.setdefault("absorbed_by", "")
            c.setdefault("promo_active", False)
            c.setdefault("aggression", 2)
        st.session_state.competitors = loaded_comps
    if "daily_customers" not in st.session_state:
        st.session_state.daily_customers = saved.get("daily_customers", 10)
    if "promo_boost_days" not in st.session_state:
        st.session_state.promo_boost_days = saved.get("promo_boost_days", 0)
    if "rival_news" not in st.session_state:
        st.session_state.rival_news = saved.get(
            "rival_news",
            "4 rival cafes are competing for your neighborhood's coffee drinkers! Keep prices sharp and prestige high.",
        )
    if "difficulty" not in st.session_state:
        st.session_state.difficulty = saved.get("difficulty", "Normal")
    if "game_over" not in st.session_state:
        st.session_state.game_over = saved.get("game_over", False)
    if "game_over_reason" not in st.session_state:
        st.session_state.game_over_reason = saved.get("game_over_reason", "")
    if "current_order" not in st.session_state:
        st.session_state.current_order = None
    if "last_order_feedback" not in st.session_state:
        st.session_state.last_order_feedback = ""


init_state()

# Hide zero-height helper iframes from streamlit_js_eval
st.markdown(
    """
    <style>
    iframe[height="0"] {
        display: none !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def reverse_geocode(lat: float, lon: float):
    url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=10&addressdetails=1"
    req = urllib.request.Request(url, headers={"User-Agent": "CafeGamePlantLogger/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            addr = data.get("address", {})
            state = addr.get("state", "")
            county = addr.get("county", "")
            if county.endswith(" County"):
                county = county[:-7]
            return state, county
    except Exception:
        return "", ""


# Top Header Bar
header_col1, header_col2, header_col3 = st.columns([3, 1, 1])
with header_col1:
    st.title("🌿 Botanical Field Logger & ☕ Cafe Tycoon")
with header_col2:
    st.metric("⭐ Stars Balance", f"{st.session_state.stars:,}")
with header_col3:
    st.metric("🏆 Cafe Prestige", f"{st.session_state.prestige}")

tab1, tab2 = st.tabs(["🌱 Tab 1: Plant Submissions (+100 ⭐)", "☕ Tab 2: Play Cafe Game"])

# ==============================================================================
# TAB 1: PLANT SUBMISSIONS
# ==============================================================================
with tab1:
    st.subheader("Log a Plant Observation (+100 ⭐ per report)")
    st.caption("Fill in required fields (*), capture or upload a field photo, and earn stars for your cafe!")

    gps_card = st.container(border=True)
    with gps_card:
        g_col1, g_col2 = st.columns([1, 3])
        with g_col1:
            if st.button("📍 Autofill GPS Coordinates", use_container_width=True):
                st.session_state.trigger_gps = True
        with g_col2:
            st.caption("Uses browser geolocation + reverse geocoding to populate State, County, Latitude, Longitude, and Accuracy.")

        if st.session_state.trigger_gps:
            if HAS_JS_EVAL:
                loc = get_geolocation()
                if loc and "coords" in loc:
                    coords = loc["coords"]
                    lat = round(float(coords.get("latitude", 0.0)), 6)
                    lon = round(float(coords.get("longitude", 0.0)), 6)
                    acc = round(float(coords.get("accuracy", 0.0)), 1)
                    st.session_state.gps_lat = str(lat)
                    st.session_state.gps_lon = str(lon)
                    st.session_state.gps_acc = str(acc)
                    geo_state, geo_county = reverse_geocode(lat, lon)
                    if geo_state in US_STATES_AND_COUNTIES:
                        st.session_state.gps_state = geo_state
                        if geo_county in US_STATES_AND_COUNTIES[geo_state]:
                            st.session_state.gps_county = geo_county
                    st.session_state.trigger_gps = False
                    st.success(f"GPS locked: {lat}, {lon} (±{acc} m)")
                else:
                    st.info("Waiting for location permission in your browser...")
            else:
                st.warning("`streamlit-js-eval` is not installed. Enter coordinates manually below.")
                st.session_state.trigger_gps = False

    nonce = st.session_state.form_nonce

    details_card = st.container(border=True)
    with details_card:
        st.markdown("#### 1. Species & Location Details")
        c1, c2, c3 = st.columns(3)
        with c1:
            common_name = st.text_input("Common Name *", key=f"common_name_{nonce}", placeholder="e.g., Kudzu")
            scientific_name = st.text_input("Scientific Name", key=f"sci_name_{nonce}", placeholder="e.g., Pueraria montana")
        with c2:
            plant_type = st.selectbox(
                "Plant Type *",
                ["Vine", "Herb / Forb", "Shrub", "Tree", "Grass / Sedge", "Aquatic"],
                key=f"plant_type_{nonce}",
            )
            infestation = st.selectbox(
                "Infestation Level *",
                ["Single Plant", "Scattered Patch", "Dense Monoculture", "Widespread"],
                key=f"infest_{nonce}",
            )
        with c3:
            states_list = sorted(US_STATES_AND_COUNTIES.keys())
            default_state_idx = states_list.index(st.session_state.gps_state) if st.session_state.gps_state in states_list else 0
            selected_state = st.selectbox("State *", states_list, index=default_state_idx, key=f"state_{nonce}")

            counties_list = sorted(US_STATES_AND_COUNTIES.get(selected_state, ["Unknown"]))
            default_county_idx = (
                counties_list.index(st.session_state.gps_county)
                if st.session_state.gps_county in counties_list
                else 0
            )
            selected_county = st.selectbox("County *", counties_list, index=default_county_idx, key=f"county_{nonce}")

        coord1, coord2, coord3 = st.columns(3)
        with coord1:
            lat_val = st.text_input("Latitude *", value=st.session_state.gps_lat, key=f"lat_{nonce}", placeholder="34.7304")
        with coord2:
            lon_val = st.text_input("Longitude *", value=st.session_state.gps_lon, key=f"lon_{nonce}", placeholder="-86.5861")
        with coord3:
            acc_val = st.text_input("GPS Accuracy (m)", value=st.session_state.gps_acc, key=f"acc_{nonce}", placeholder="10.0")

        notes_val = st.text_area("Field Notes", key=f"notes_{nonce}", placeholder="Habitat, companion species, phenology...")

    photo_card = st.container(border=True)
    with photo_card:
        st.markdown("#### 2. Field Photo Capture or Upload")
        p_col1, p_col2 = st.columns(2)
        with p_col1:
            uploaded_photo = st.file_uploader(
                "Upload Photo from Device",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"upload_photo_{nonce}",
            )
        with p_col2:
            camera_photo = st.camera_input(
                "Take Field Photo (Camera)",
                key=f"cam_photo_{nonce}",
            )

        active_photo = camera_photo if camera_photo is not None else uploaded_photo
        if active_photo is not None:
            st.image(active_photo, caption="Selected Specimen Photo", width=260)

    valid_lat = False
    valid_lon = False
    try:
        if lat_val.strip() != "":
            float(lat_val.strip())
            valid_lat = True
        if lon_val.strip() != "":
            float(lon_val.strip())
            valid_lon = True
    except ValueError:
        pass

    is_ready = bool(common_name.strip()) and valid_lat and valid_lon

    if not is_ready:
        st.info("Enter **Common Name**, valid **Latitude**, and valid **Longitude** to enable submission.")

    def submit_observation():
        sub_id = f"OBS-{len(st.session_state.plant_df) + 1:04d}"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        photo_obj = st.session_state.get(f"cam_photo_{nonce}") or st.session_state.get(f"upload_photo_{nonce}")
        photo_filename = ""
        if photo_obj is not None:
            ext = os.path.splitext(photo_obj.name)[1] or ".jpg"
            photo_filename = f"{sub_id}{ext}"
            st.session_state.photo_store[photo_filename] = photo_obj.getvalue()

        new_row = pd.DataFrame(
            [
                {
                    "Submission ID": sub_id,
                    "Date": timestamp,
                    "Common Name": common_name.strip(),
                    "Scientific Name": scientific_name.strip(),
                    "Plant Type": plant_type,
                    "Infestation Level": infestation,
                    "State": selected_state,
                    "County": selected_county,
                    "Latitude": float(lat_val.strip()),
                    "Longitude": float(lon_val.strip()),
                    "GPS Accuracy (m)": acc_val.strip(),
                    "Notes": notes_val.strip(),
                    "Photo Filename": photo_filename,
                }
            ]
        )
        st.session_state.plant_df = pd.concat([st.session_state.plant_df, new_row], ignore_index=True)
        st.session_state.stars += 100
        st.session_state.form_nonce += 1
        save_backup()

    st.button(
        "✅ Submit Plant Report (+100 ⭐)",
        type="primary",
        disabled=not is_ready,
        on_click=submit_observation,
        use_container_width=True,
    )

    st.divider()

    st.markdown("### 📋 Logged Observations")
    if st.session_state.plant_df.empty:
        st.info("No plant observations logged yet. Submit your first report above to earn 100 ⭐!")
    else:
        edited_df = st.data_editor(
            st.session_state.plant_df,
            num_rows="dynamic",
            use_container_width=True,
            key="plant_data_editor",
        )
        if not edited_df.equals(st.session_state.plant_df):
            st.session_state.plant_df = edited_df
            save_backup()

        map_df = st.session_state.plant_df[["Latitude", "Longitude"]].dropna().copy()
        map_df.columns = ["lat", "lon"]
        if not map_df.empty:
            st.markdown("#### 🗺️ Observation Map")
            st.map(map_df)

        if st.session_state.photo_store:
            st.markdown("#### 🖼️ Specimen Photo Gallery")
            g_cols = st.columns(4)
            for idx, (fname, img_bytes) in enumerate(st.session_state.photo_store.items()):
                with g_cols[idx % 4]:
                    st.image(img_bytes, caption=fname, use_container_width=True)

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            csv_bytes = st.session_state.plant_df.to_csv(index=False).encode("utf-8")
            zf.writestr("cafe_game_data.csv", csv_bytes)
            for fname, img_bytes in st.session_state.photo_store.items():
                zf.writestr(f"photos/{fname}", img_bytes)
        zip_buffer.seek(0)

        st.download_button(
            label="📦 Download Observations + Photos (.ZIP)",
            data=zip_buffer.getvalue(),
            file_name="cafe_game_submissions.zip",
            mime="application/zip",
            use_container_width=True,
        )


# ==============================================================================
# TAB 2: PLAY CAFE GAME
# ==============================================================================
with tab2:
    # Difficulty Selector & Start New Cafe Bar
    diff_bar1, diff_bar2, diff_bar3 = st.columns([1.4, 2.1, 1.0])
    with diff_bar1:
        selected_diff = st.radio(
            "🎚️ Game Difficulty",
            options=["Easy", "Normal", "Hard"],
            index=["Easy", "Normal", "Hard"].index(st.session_state.difficulty),
            horizontal=True,
            key="diff_radio",
        )
        if selected_diff != st.session_state.difficulty:
            st.session_state.difficulty = selected_diff
            save_backup()
            st.rerun()
    with diff_bar2:
        st.caption(f"**{st.session_state.difficulty} Mode:** {DIFFICULTY_SETTINGS[st.session_state.difficulty]['desc']}")
    with diff_bar3:
        if st.button(
            "🏪 Start New Cafe",
            help="Start over at Stage 1 & Day 1. You keep your Stars & Prestige, and all CPUs are released from buyouts while keeping their own Stars & Prestige!",
            use_container_width=True,
        ):
            start_new_cafe()
            st.rerun()

    # Check Game-Over Bankruptcy Screen
    if st.session_state.game_over:
        st.error("💀 **GAME OVER — BANKRUPTCY & HOSTILE TAKEOVER!**")
        with st.container(border=True):
            st.markdown(f"### {st.session_state.game_over_reason}")
            st.write(
                f"You survived **{st.session_state.day} days** on **{st.session_state.difficulty}** difficulty. "
                "When you start a new cafe, you keep your **Stars** and **Prestige**, while all bought-out CPUs are released "
                "(and each CPU keeps its own **Stars** and **Prestige** too!)."
            )
            if st.button("🏪 Start New Cafe (Keep Stars & Prestige)", type="primary", use_container_width=True):
                start_new_cafe()
                st.rerun()
        st.stop()

    CAFE_STAGES = {
        1: {
            "name": "Stage 1: Sidewalk Botanical Cart",
            "story": "You start with a folding cart outside the herbarium, serving field researchers between surveys.",
            "image": "images/cafe_1.png",
            "emoji": "🛒🌱",
            "upgrade_cost": 300,
            "base_customers": 12,
        },
        2: {
            "name": "Stage 2: Greenhouse Corner Cafe",
            "story": "Word spreads among local naturalists! Your sunny corner shop is surrounded by lush ferns and pour-over stations.",
            "image": "images/cafe_2.png",
            "emoji": "🏡🌿",
            "upgrade_cost": 800,
            "base_customers": 24,
        },
        3: {
            "name": "Stage 3: Conservatory Roastery",
            "story": "With custom brass roasters and rare botanical syrups, your cafe is the hub of the regional ecology society.",
            "image": "images/cafe_3.png",
            "emoji": "🏛️☕",
            "upgrade_cost": 1800,
            "base_customers": 40,
        },
        4: {
            "name": "Stage 4: Grand Botanical Flagship",
            "story": "A world-renowned destination where Master Botanists gather over signature infusions and rare single-origin roasts.",
            "image": "images/cafe_4.png",
            "emoji": "👑🌺",
            "upgrade_cost": None,
            "base_customers": 62,
        },
    }

    stage_info = CAFE_STAGES[st.session_state.cafe_stage]
    active_drinks = [d for d, is_on in st.session_state.active_menu.items() if is_on]
    threat_info = calculate_rival_threat(
        st.session_state.competitors,
        st.session_state.prestige,
        st.session_state.promo_boost_days,
        st.session_state.difficulty,
    )
    player_buyout_val = get_player_buyout_valuation(
        st.session_state.cafe_stage,
        st.session_state.prestige,
        st.session_state.stars,
    )

    # Top Cafe Overview & Upgrade Banner
    top_c1, top_c2 = st.columns([1, 2])
    with top_c1:
        if os.path.exists(stage_info["image"]):
            st.image(stage_info["image"], use_container_width=True)
        else:
            st.markdown(
                f"""
                <div style="border:2px solid #4CAF50; border-radius:12px; padding:24px; text-align:center; background:#1b2620;">
                    <div style="font-size:56px;">{stage_info['emoji']}</div>
                    <div style="font-weight:bold; margin-top:8px;">{stage_info['name']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with top_c2:
        st.subheader(f"Day {st.session_state.day} — {stage_info['name']}")
        st.write(stage_info["story"])

        owned_rivals = [c for c in st.session_state.competitors if c["owned"]]
        passive_profit = sum(c["daily_profit"] for c in owned_rivals)
        passive_cust = sum(c["daily_customers"] for c in owned_rivals)
        gross_customers = stage_info["base_customers"] + passive_cust + (st.session_state.prestige // 4)
        stolen_customers = threat_info["stolen_customers"]
        net_customers = max(1, gross_customers - stolen_customers)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("📅 Current Day", st.session_state.day)
        m2.metric(
            "👥 Net Daily Traffic",
            f"{net_customers}",
            delta=f"-{stolen_customers} poached by rivals" if stolen_customers > 0 else "No rivals poaching!",
            delta_color="inverse" if stolen_customers > 0 else "normal",
        )
        m3.metric("⚠️ Rival Threat", threat_info["threat_level"])
        m4.metric("🛡️ Your Buyout Defense", f"{player_buyout_val:,} ⭐")

        # Live Rival Threat Alert Banner
        if threat_info["unowned_count"] > 0:
            st.warning(f"📰 **Market Alert:** {st.session_state.rival_news}")
        else:
            st.success("👑 **Total Monopoly!** You have acquired all CPU competitors and control the entire coffee market!")

        b_col1, b_col2, b_col3 = st.columns(3)
        with b_col1:
            if stage_info["upgrade_cost"] is not None:
                up_cost = stage_info["upgrade_cost"]
                if st.button(
                    f"⬆️ Upgrade Cafe ({up_cost} ⭐)",
                    disabled=st.session_state.stars < up_cost,
                    use_container_width=True,
                ):
                    st.session_state.stars -= up_cost
                    st.session_state.cafe_stage += 1
                    st.session_state.prestige += 15
                    save_backup()
                    st.rerun()
            else:
                st.success("🌟 Max Stage!")

        with b_col2:
            promo_cost = 120
            promo_label = (
                f"📣 Ad Blitz Active ({st.session_state.promo_boost_days}d left)"
                if st.session_state.promo_boost_days > 0
                else f"📣 Run Ad Blitz ({promo_cost} ⭐)"
            )
            if st.button(
                promo_label,
                disabled=st.session_state.stars < promo_cost or st.session_state.promo_boost_days > 0,
                use_container_width=True,
                help="Cuts rival customer poaching in half and boosts Prestige for 3 days!",
            ):
                st.session_state.stars -= promo_cost
                st.session_state.promo_boost_days = 3
                st.session_state.prestige += 5
                save_backup()
                st.rerun()

        with b_col3:
            if st.button("🌙 End Day & Simulate Market", type="primary", use_container_width=True):
                diff_cfg = DIFFICULTY_SETTINGS[st.session_state.difficulty]

                # 1. Player daily sales from net_customers
                if not active_drinks:
                    menu_sales = 0
                else:
                    weights = [
                        get_demand_weight(
                            d,
                            st.session_state.menu_prices[d],
                            rival_pressure=threat_info["pressure_ratio"],
                        )
                        for d in active_drinks
                    ]
                    total_weight = sum(weights)
                    avg_buy_rate = min(1.0, (total_weight / len(active_drinks)) / 2.1)
                    buying_customers = max(1, int(net_customers * avg_buy_rate))
                    chosen_drinks = random.choices(active_drinks, weights=weights, k=buying_customers)
                    menu_sales = sum(st.session_state.menu_prices[d] for d in chosen_drinks)

                day_earnings = menu_sales + passive_profit
                st.session_state.stars += day_earnings

                # 2. Prestige drain if rivals dominate
                p_drain = threat_info["prestige_drain"]
                if p_drain > 0:
                    st.session_state.prestige = max(0, st.session_state.prestige - p_drain)

                if st.session_state.promo_boost_days > 0:
                    st.session_state.promo_boost_days -= 1

                # 3. Active CPU Competitors grow popularity, prestige, and accumulate stars
                news_events = []
                active_rivals = get_active_rivals(st.session_state.competitors)
                avg_player_price = (
                    sum(st.session_state.menu_prices[d] for d in active_drinks) / len(active_drinks)
                    if active_drinks
                    else 35
                )
                price_opening = max(0, int((avg_player_price - 19) * 3))

                for comp in active_rivals:
                    growth = int(round((random.randint(6, 22) * comp.get("aggression", 1) + price_opening) * diff_cfg["growth_mult"]))
                    comp["popularity"] = max(40, int(comp["popularity"]) + growth)
                    comp["prestige"] = int(comp.get("prestige", 20)) + max(1, growth // 10)

                    rival_income = int(round((comp["daily_profit"] + comp["popularity"] // 8) * diff_cfg["rival_income_mult"]))
                    comp["stars"] = int(comp.get("stars", 500)) + rival_income

                    if random.random() < diff_cfg["promo_chance"]:
                        comp["promo_active"] = True
                        news_events.append(f"{comp['name']} launched a flash promo!")
                    else:
                        comp["promo_active"] = False

                # 4. Rival-vs-Rival Buyouts! (Stronger rivals can buy out weaker rivals)
                active_rivals = get_active_rivals(st.session_state.competitors)
                if len(active_rivals) >= 2:
                    sorted_rivals = sorted(active_rivals, key=lambda x: x["stars"], reverse=True)
                    buyer = sorted_rivals[0]
                    for target in reversed(sorted_rivals[1:]):
                        target_cost = get_competitor_price(target)
                        if buyer["stars"] >= target_cost and random.random() < 0.35:
                            buyer["stars"] -= target_cost
                            target["absorbed_by"] = buyer["name"]
                            target["promo_active"] = False
                            buyer["popularity"] += int(target["popularity"] * 0.85)
                            buyer["prestige"] = int(buyer.get("prestige", 20)) + int(target.get("prestige", 15) * 0.5)
                            buyer["daily_profit"] += target["daily_profit"]
                            buyer["daily_customers"] += target["daily_customers"]
                            buyer["prestige_bonus"] += target["prestige_bonus"]
                            news_events.append(
                                f"🏢 MERGER ALERT: {buyer['name']} bought out {target['name']} for {target_cost:,} ⭐ and absorbed their market share!"
                            )
                            break

                # 5. Hostile Takeover Check against Player! (20% chance if rival has enough Stars)
                current_player_val = get_player_buyout_valuation(
                    st.session_state.cafe_stage,
                    st.session_state.prestige,
                    st.session_state.stars,
                )
                for comp in get_active_rivals(st.session_state.competitors):
                    if comp["stars"] >= current_player_val:
                        if random.random() < 0.20:
                            st.session_state.game_over = True
                            st.session_state.game_over_reason = (
                                f"**{comp['name']}** amassed **{comp['stars']:,} ⭐** (exceeding your cafe's "
                                f"**{current_player_val:,} ⭐** valuation), triggered the 20% hostile takeover roll, "
                                "and forced your cafe into **bankruptcy**!"
                            )
                            save_backup()
                            st.rerun()
                        else:
                            news_events.append(
                                f"⚠️ TAKEOVER WARNING: {comp['name']} ({comp['stars']:,} ⭐) has enough Stars to buy you out ({current_player_val:,} ⭐)—20% daily takeover risk!"
                            )

                if news_events:
                    st.session_state.rival_news = " | ".join(news_events)
                elif len(get_active_rivals(st.session_state.competitors)) > 0:
                    st.session_state.rival_news = (
                        f"Rivals poached {stolen_customers} customers today"
                        + (f" and drained -{p_drain} Prestige!" if p_drain > 0 else ".")
                    )

                st.session_state.day += 1
                save_backup()
                st.toast(f"Day {st.session_state.day - 1} complete! Net earnings: +{day_earnings} ⭐")
                st.rerun()

    st.divider()

    # Sub-sections inside Tab 2
    sub_serve, sub_menu, sub_shop, sub_rivals = st.tabs(
        [
            "🎯 Serve Customers (Mini-Game)",
            "📋 Menu & Pricing (Hidden Sweet Spot)",
            "🛒 Pantry & Ingredient Shop",
            "⚔️ CPU Competitors & Market Threat",
        ]
    )

    # --------------------------------------------------------------------------
    # 1. SERVE CUSTOMERS MINI-GAME
    # --------------------------------------------------------------------------
    with sub_serve:
        st.markdown("### 🎯 Customer Drink-Brewing Mini-Game")
        st.caption(
            "Customers **only order drinks listed on your menu**. Serving customers boosts your **Prestige** and **Stars**, raising your buyout valuation so rivals can't take you over!"
        )

        if not active_drinks:
            st.error("Your menu is empty! Turn on at least one drink in **Menu & Pricing** so customers have something to order.")
        else:
            if st.session_state.current_order is None:
                if st.button("🔔 Invite Next Customer", type="primary"):
                    tiers = [
                        {"tier": "Regular", "mult": 1.0, "prestige_win": 3, "prestige_loss": 4, "extra_step": False},
                        {"tier": "VIP", "mult": 1.5, "prestige_win": 6, "prestige_loss": 8, "extra_step": True},
                        {"tier": "Master Botanist", "mult": 2.2, "prestige_win": 12, "prestige_loss": 15, "extra_step": True},
                    ]
                    weights_tier = [0.55, 0.30, 0.15] if st.session_state.prestige >= 30 else [0.75, 0.20, 0.05]
                    chosen_tier = random.choices(tiers, weights=weights_tier, k=1)[0]

                    drink_weights = [
                        get_demand_weight(
                            d,
                            st.session_state.menu_prices[d],
                            rival_pressure=threat_info["pressure_ratio"],
                        )
                        for d in active_drinks
                    ]
                    drink_name = random.choices(active_drinks, weights=drink_weights, k=1)[0]

                    steps = list(RECIPES[drink_name]["steps"])
                    if chosen_tier["extra_step"]:
                        steps.append("Garnish with Fresh Botanical Sprig")

                    st.session_state.current_order = {
                        "tier": chosen_tier["tier"],
                        "mult": chosen_tier["mult"],
                        "prestige_win": chosen_tier["prestige_win"],
                        "prestige_loss": chosen_tier["prestige_loss"],
                        "drink": drink_name,
                        "steps": steps,
                    }
                    st.session_state.last_order_feedback = ""
                    st.rerun()

        if st.session_state.last_order_feedback:
            st.info(st.session_state.last_order_feedback)

        order = st.session_state.current_order
        if order is not None:
            drink = order["drink"]
            if drink not in active_drinks:
                st.session_state.current_order = None
                st.rerun()

            recipe = RECIPES[drink]
            req_ings = recipe["ingredients"]
            has_ingredients = all(st.session_state.pantry.get(k, 0) >= v for k, v in req_ings.items())

            with st.container(border=True):
                st.markdown(f"#### Customer Tier: **{order['tier']}** | Requested Menu Drink: **{drink}**")
                st.write(
                    "Required Ingredients: "
                    + ", ".join([f"**{k}** x{v} (In Pantry: {st.session_state.pantry.get(k, 0)})" for k, v in req_ings.items()])
                )

                all_possible_steps = [
                    "Grind Dark Roast",
                    "Tamp Puck",
                    "Pull 25s Shot",
                    "Pull Espresso",
                    "Swirl Wildflower Honey",
                    "Steam Silky Oat Milk",
                    "Sift Matcha",
                    "Whisk Microfoam",
                    "Pour Over Sparkling Ice",
                    "Infuse Vanilla Bean",
                    "Strain Cold Brew",
                    "Float Velvet Cream",
                    "Garnish with Fresh Botanical Sprig",
                ]
                pool = list(dict.fromkeys(order["steps"] + random.sample(all_possible_steps, 4)))
                random.Random(drink + order["tier"]).shuffle(pool)

                chosen_steps = st.multiselect(
                    f"Select the {len(order['steps'])} preparation steps in the exact order:",
                    options=pool,
                    key="brew_steps_select",
                )

                act1, act2 = st.columns(2)
                with act1:
                    if st.button(
                        "☕ Brew & Serve Order",
                        type="primary",
                        disabled=not has_ingredients,
                        use_container_width=True,
                    ):
                        for k, v in req_ings.items():
                            st.session_state.pantry[k] -= v

                        if chosen_steps == order["steps"]:
                            menu_price = st.session_state.menu_prices[drink]
                            hidden_sweet = get_hidden_sweet_spot(drink)
                            diff = menu_price - hidden_sweet
                            if diff <= -4:
                                price_mult = 1.25
                                mood = "🤑 Bargain deal! They chose you over the rivals and tipped big!"
                            elif abs(diff) <= 3:
                                price_mult = 1.15
                                mood = "😍 Huge hit! Customers love this menu price!"
                            elif diff <= 7:
                                price_mult = 0.85
                                mood = "🤔 A bit steep—some guests are eyeing rival cafes."
                            else:
                                price_mult = 0.50
                                mood = "😡 Way too expensive! Rivals are stealing your regulars!"

                            earned = max(5, int(menu_price * order["mult"] * price_mult))
                            st.session_state.stars += earned
                            st.session_state.prestige += order["prestige_win"]
                            st.session_state.last_order_feedback = (
                                f"✅ Success! Served **{drink}** to **{order['tier']}** for **+{earned} ⭐** "
                                f"and **+{order['prestige_win']} Prestige**. ({mood})"
                            )
                        else:
                            unowned = get_active_rivals(st.session_state.competitors)
                            rival_msg = ""
                            if unowned:
                                lucky_rival = random.choice(unowned)
                                lucky_rival["popularity"] += 25
                                lucky_rival["prestige"] = int(lucky_rival.get("prestige", 20)) + 2
                                lucky_rival["stars"] = int(lucky_rival.get("stars", 500)) + 40
                                rival_msg = f" Angry guest walked over to **{lucky_rival['name']}** (+25 rival popularity)!"

                            st.session_state.prestige = max(0, st.session_state.prestige - order["prestige_loss"])
                            st.session_state.last_order_feedback = (
                                f"❌ Ruined recipe! Required: {' → '.join(order['steps'])}. "
                                f"Lost **-{order['prestige_loss']} Prestige**.{rival_msg}"
                            )

                        st.session_state.current_order = None
                        save_backup()
                        st.rerun()

                with act2:
                    if st.button("🚪 Turn Customer Away", use_container_width=True):
                        unowned = get_active_rivals(st.session_state.competitors)
                        rival_msg = ""
                        if unowned:
                            lucky_rival = random.choice(unowned)
                            lucky_rival["popularity"] += 20
                            lucky_rival["prestige"] = int(lucky_rival.get("prestige", 20)) + 1
                            lucky_rival["stars"] = int(lucky_rival.get("stars", 500)) + 30
                            rival_msg = f" They went straight to **{lucky_rival['name']}** (+20 rival popularity)!"

                        st.session_state.prestige = max(0, st.session_state.prestige - order["prestige_loss"])
                        st.session_state.last_order_feedback = (
                            f"😞 Customer left unserved! Lost **-{order['prestige_loss']} Prestige**.{rival_msg}"
                        )
                        st.session_state.current_order = None
                        save_backup()
                        st.rerun()

                if not has_ingredients:
                    st.warning("Out of required ingredients! Restock in the **Pantry & Ingredient Shop** or turn the customer away.")

    # --------------------------------------------------------------------------
    # 2. MENU & PRICING (HIDDEN SWEET SPOT + ACTIVE MENU CONTROL)
    # --------------------------------------------------------------------------
    with sub_menu:
        st.markdown("### 📋 Cafe Menu & Pricing (Hidden Sweet Spot)")
        st.caption(
            "Only drinks checked **On Menu** can be ordered by customers. "
            "Competitive pricing protects your foot traffic from CPU rivals—while the exact sweet spot stays **hidden**!"
        )

        active_weights = {
            d: get_demand_weight(
                d,
                st.session_state.menu_prices[d],
                rival_pressure=threat_info["pressure_ratio"],
            )
            for d, is_on in st.session_state.active_menu.items()
            if is_on
        }
        total_active_weight = sum(active_weights.values())

        for drink, recipe in RECIPES.items():
            req_ings = recipe["ingredients"]
            ing_cost = sum(
                math.ceil(INGREDIENT_SHOP[i]["cost"] / INGREDIENT_SHOP[i]["bundle"]) * qty
                for i, qty in req_ings.items()
            )
            hidden_sweet = get_hidden_sweet_spot(drink)

            with st.container(border=True):
                mc0, mc1, mc2, mc3 = st.columns([1.2, 2, 2, 2])
                with mc0:
                    is_on = st.checkbox(
                        "On Menu",
                        value=bool(st.session_state.active_menu.get(drink, True)),
                        key=f"on_menu_{drink}",
                    )
                    if is_on != st.session_state.active_menu.get(drink, True):
                        st.session_state.active_menu[drink] = is_on
                        save_backup()
                        st.rerun()

                with mc1:
                    st.markdown(f"**{drink}**")
                    st.caption(f"Ingredient Cost: ~{ing_cost} ⭐ | Uses: {', '.join(req_ings.keys())}")
                    if is_on and total_active_weight > 0:
                        share_pct = int(round((active_weights[drink] / total_active_weight) * 100))
                        st.caption(f"📊 Customer Order Share: **~{share_pct}%**")
                    else:
                        st.caption("🚫 Off Menu (0% orders)")

                with mc2:
                    new_price = st.slider(
                        f"Set Menu Price (⭐) — {drink}",
                        min_value=5,
                        max_value=45,
                        value=int(st.session_state.menu_prices[drink]),
                        disabled=not is_on,
                        key=f"price_slider_{drink}",
                    )
                    if new_price != st.session_state.menu_prices[drink]:
                        st.session_state.menu_prices[drink] = new_price
                        save_backup()
                        st.rerun()

                with mc3:
                    if not is_on:
                        st.info("⏸️ **Off Menu** — Customers cannot order this drink.")
                    else:
                        diff = new_price - hidden_sweet
                        if diff <= -4:
                            st.success("🤑 **Bargain!** Pulls customers away from rivals.")
                        elif abs(diff) <= 3:
                            st.info("😍 **Huge hit!** High order frequency & profit.")
                        elif diff <= 7:
                            st.warning("🤔 **Steep!** Rivals are luring away price-sensitive guests.")
                        else:
                            st.error("😡 **Too expensive!** Customers are defecting to rivals.")

    # --------------------------------------------------------------------------
    # 3. PANTRY & INGREDIENT SHOP
    # --------------------------------------------------------------------------
    with sub_shop:
        st.markdown("### 🛒 Pantry & Ingredient Shop")
        st.caption("Stock up on fresh ingredients to brew drinks and keep customers from walking out to competitors.")

        shop_cols = st.columns(len(INGREDIENT_SHOP))
        for idx, (item_name, info) in enumerate(INGREDIENT_SHOP.items()):
            with shop_cols[idx]:
                with st.container(border=True):
                    st.markdown(f"**{item_name}**")
                    st.write(f"In Pantry: **{st.session_state.pantry.get(item_name, 0)}**")
                    st.caption(f"Bundle: +{info['bundle']} units")
                    if st.button(
                        f"Buy ({info['cost']} ⭐)",
                        key=f"buy_ing_{item_name}",
                        disabled=st.session_state.stars < info["cost"],
                        use_container_width=True,
                    ):
                        st.session_state.stars -= info["cost"]
                        st.session_state.pantry[item_name] = st.session_state.pantry.get(item_name, 0) + info["bundle"]
                        save_backup()
                        st.rerun()

    # --------------------------------------------------------------------------
    # 4. CPU COMPETITORS & MARKET THREAT
    # --------------------------------------------------------------------------
    with sub_rivals:
        st.markdown("### ⚔️ CPU Competitors & Hostile Takeover Watch")
        st.caption(
            f"Rivals earn **Stars** and **Prestige** each day, **buy out weaker rivals** to form mega-chains, and if a rival reaches your "
            f"cafe's buyout valuation (**{player_buyout_val:,} ⭐**), there is a **20% chance each day** they buy you out and trigger **Game-Over Bankruptcy**! "
            "Each rival's buyout price is **`2000 + int(popularity)`**. If you click **Start New Cafe**, you keep your Stars & Prestige, and all bought-out CPUs are released while keeping their own Stars & Prestige!"
        )

        t1, t2, t3, t4 = st.columns(4)
        t1.metric("🔥 Active Rival Popularity", f"{threat_info['total_rival_pop']:,}")
        t2.metric("🏃 Customers Poached / Day", f"-{threat_info['stolen_customers']}")
        t3.metric("📉 Daily Prestige Drain", f"-{threat_info['prestige_drain']} / day")
        t4.metric("🛡️ Your Takeover Threshold", f"{player_buyout_val:,} ⭐")

        r_cols = st.columns(2)
        for idx, comp in enumerate(st.session_state.competitors):
            buyout_price = get_competitor_price(comp)
            rival_stars = int(comp.get("stars", 500))
            rival_prestige = int(comp.get("prestige", 20))
            can_buy_player = rival_stars >= player_buyout_val
            poach_share = int(
                round(
                    int(comp["popularity"])
                    / 110.0
                    * (1.35 if comp.get("promo_active") else 1.0)
                    * DIFFICULTY_SETTINGS[st.session_state.difficulty]["poach_mult"]
                )
            )
            with r_cols[idx % 2]:
                with st.container(border=True):
                    ic1, ic2 = st.columns([1, 2])
                    with ic1:
                        if os.path.exists(comp["image"]):
                            st.image(comp["image"], use_container_width=True)
                        else:
                            st.markdown(
                                f"""
                                <div style="border:1px solid #888; border-radius:10px; padding:18px; text-align:center; background:#222;">
                                    <div style="font-size:42px;">{comp['emoji']}</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                    with ic2:
                        st.markdown(f"#### {comp['name']}")
                        st.caption(comp["tagline"])
                        if comp["owned"]:
                            st.success(
                                f"✅ **Owned by You!** Generating **+{comp['daily_profit']} ⭐/day** & **+{comp['daily_customers']} guests/day** "
                                f"(Stars: **{rival_stars:,} ⭐** | Prestige: **{rival_prestige}**)."
                            )
                        elif comp.get("absorbed_by"):
                            st.info(
                                f"🏢 **Bought out by {comp['absorbed_by']}!** Their popularity & profits were merged into {comp['absorbed_by']} "
                                f"(Stars: **{rival_stars:,} ⭐** | Prestige: **{rival_prestige}**)."
                            )
                        else:
                            promo_badge = " 🚨 **FLASH PROMO!**" if comp.get("promo_active") else ""
                            st.write(
                                f"🔥 Pop: **{int(comp['popularity'])}** | "
                                f"⭐ Stars: **{rival_stars:,}** | "
                                f"🏆 Prestige: **{rival_prestige}** | "
                                f"🏃 Poaching: **~{poach_share}/day**{promo_badge}"
                            )
                            if can_buy_player:
                                st.error(
                                    f"🚨 **TAKEOVER DANGER!** {comp['name']} has enough Stars ({rival_stars:,} ⭐ ≥ {player_buyout_val:,} ⭐) — **20% chance** to buy you out each day!"
                                )
                            else:
                                st.caption(
                                    f"If acquired: +{comp['daily_profit']} ⭐/day, +{comp['daily_customers']} guests/day, +{comp['prestige_bonus']} Prestige"
                                )

                            if st.button(
                                f"🤝 Buy Out {comp['name']} ({buyout_price:,} ⭐)",
                                key=f"buyout_{comp['id']}",
                                disabled=st.session_state.stars < buyout_price,
                                use_container_width=True,
                            ):
                                st.session_state.stars -= buyout_price
                                comp["owned"] = True
                                comp["promo_active"] = False
                                st.session_state.prestige += comp["prestige_bonus"]
                                save_backup()
                                st.balloons()
                                st.rerun()