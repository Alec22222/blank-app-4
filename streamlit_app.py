import io
import json
import os
import random
import urllib.request
import uuid
import zipfile
from datetime import datetime

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Cafe Game", page_icon="☕", layout="wide")

# --- OPTIONAL JS GEOLOCATION SUPPORT ---
try:
    from streamlit_js_eval import get_geolocation
    HAS_JS_EVAL = True
except ImportError:
    HAS_JS_EVAL = False

# Zero-height hidden iframe styling so streamlit-js-eval doesn't shift mobile layout
st.markdown(
    """
    <style>
    iframe[title="streamlit_js_eval.streamlit_js_eval"] {
        height: 0px !important;
        min-height: 0px !important;
        visibility: hidden !important;
        position: absolute !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- LOAD US STATES & COUNTIES ---
FALLBACK_US_COUNTIES = {
    "Alabama": ["Autauga", "Baldwin", "Calhoun", "Cullman", "Jefferson", "Lauderdale", "Lee", "Limestone", "Madison", "Mobile", "Montgomery", "Morgan", "Shelby", "Tuscaloosa"],
    "California": ["Alameda", "Contra Costa", "Fresno", "Los Angeles", "Orange", "Riverside", "Sacramento", "San Bernardino", "San Diego", "San Francisco", "Santa Clara"],
    "Florida": ["Alachua", "Brevard", "Broward", "Duval", "Hillsborough", "Lee", "Miami-Dade", "Orange", "Palm Beach", "Pinellas", "Polk", "Volusia"],
    "Georgia": ["Bibb", "Chatham", "Cherokee", "Cobb", "DeKalb", "Fulton", "Gwinnett", "Hall", "Muscogee", "Richmond"],
    "Tennessee": ["Blount", "Davidson", "Hamilton", "Knox", "Montgomery", "Rutherford", "Shelby", "Sullivan", "Sumner", "Williamson"],
    "Texas": ["Bexar", "Collin", "Dallas", "Denton", "El Paso", "Fort Bend", "Harris", "Hidalgo", "Tarrant", "Travis", "Williamson"],
}

def load_us_counties():
    if os.path.exists("us_counties.json"):
        try:
            with open("us_counties.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
    try:
        from us_counties import US_COUNTIES
        if isinstance(US_COUNTIES, dict) and US_COUNTIES:
            return US_COUNTIES
    except Exception:
        pass
    return FALLBACK_US_COUNTIES

US_COUNTIES = load_us_counties()

# --- PLANT SPECIES DICTIONARY (COMMON -> SCIENTIFIC) ---
PLANT_SPECIES = {
    "Chinese privet": "Ligustrum sinense",
    "Kudzu": "Pueraria montana",
    "Japanese honeysuckle": "Lonicera japonica",
    "English ivy": "Hedera helix",
    "Cogongrass": "Imperata cylindrica",
    "Autumn olive": "Elaeagnus umbellata",
    "Multiflora rose": "Rosa multiflora",
    "Tree of heaven": "Ailanthus altissima",
    "Japanese stiltgrass": "Microstegium vimineum",
    "Bradford pear": "Pyrus calleryana",
    "Mimosa": "Albizia julibrissin",
    "Chinese tallow": "Triadica sebifera",
    "Garlic mustard": "Alliaria petiolata",
    "Purple loosestrife": "Lythrum salicaria",
    "Other / Custom": "",
}

# --- CAFE ASSETS & DATA ---
CAFE_STAGES = [
    {"level": 1, "name": "Sidewalk Coffee Cart", "cost": 0, "prestige_bonus": 0, "img": "images/cafe_1.png", "emoji": "🛒"},
    {"level": 2, "name": "Cozy Corner Bistro", "cost": 400, "prestige_bonus": 15, "img": "images/cafe_2.png", "emoji": "🏡"},
    {"level": 3, "name": "Botanical Roastery", "cost": 1000, "prestige_bonus": 35, "img": "images/cafe_3.png", "emoji": "🌿"},
    {"level": 4, "name": "Grand Heritage Coffeehouse", "cost": 2200, "prestige_bonus": 70, "img": "images/cafe_4.png", "emoji": "🏛️"},
]

INGREDIENTS_CATALOG = {
    "House Espresso Beans": {"cost": 15, "value": 6},
    "Oat & Whole Milk": {"cost": 10, "value": 4},
    "Wildflower Honey": {"cost": 20, "value": 8},
    "Botanical Lavender Syrup": {"cost": 25, "value": 10},
    "Matcha Reserve Powder": {"cost": 30, "value": 12},
    "Artisan Croissant Pastry": {"cost": 25, "value": 10},
}

RECIPES = [
    {"name": "Classic Latte", "ingredients": ["House Espresso Beans", "Oat & Whole Milk"], "steps": ["Grind Beans", "Pull Espresso", "Steam Milk", "Pour Art"], "tier": "Regular"},
    {"name": "Honey Lavender Brew", "ingredients": ["House Espresso Beans", "Oat & Whole Milk", "Wildflower Honey", "Botanical Lavender Syrup"], "steps": ["Grind Beans", "Infuse Lavender", "Pull Espresso", "Drizzle Honey", "Froth & Top"], "tier": "VIP"},
    {"name": "Botanist Ceremonial Matcha", "ingredients": ["Matcha Reserve Powder", "Oat & Whole Milk", "Wildflower Honey", "Artisan Croissant Pastry"], "steps": ["Sift Matcha", "Whisk Hot Water", "Steam Milk", "Add Honey", "Plate Pastry"], "tier": "Master Botanist"},
]

STORY_CHAPTERS = [
    (0, "Chapter 1: A Humble Cart", "You opened a small sidewalk coffee stand funded by local plant conservation grants. Every invasive plant report earns 100 ⭐ to grow your cafe!"),
    (25, "Chapter 2: Neighborhood Buzz", "Word is spreading about your botanical brews. Local rivals are starting to notice your growing prestige."),
    (60, "Chapter 3: The Botanist's Haven", "VIPs and Master Botanists seek out your specialty drinks. Outsmart the rival cafes and buy them out!"),
    (120, "Chapter 4: Cafe Empire", "Your cafes dominate the town. Acquire every competitor to complete your botanical coffee legacy!"),
]

# --- INITIALIZE SESSION STATE ---
def init_state():
    # Default 400 stars when empty so user can play even if GPS is blocked on mobile
    if "stars" not in st.session_state:
        st.session_state.stars = 400
    if "prestige" not in st.session_state:
        st.session_state.prestige = 20
    if "customers" not in st.session_state:
        st.session_state.customers = 25
    if "cafe_stage" not in st.session_state:
        st.session_state.cafe_stage = 1
    if "day" not in st.session_state:
        st.session_state.day = 1

    # Tab 1 Plant Submission State
    if "pandas_data" not in st.session_state:
        st.session_state.pandas_data = []
    if "photo_store" not in st.session_state:
        st.session_state.photo_store = {}
    if "gps_lat" not in st.session_state:
        st.session_state.gps_lat = 34.7304
    if "gps_lon" not in st.session_state:
        st.session_state.gps_lon = -86.5861
    if "gps_state" not in st.session_state:
        st.session_state.gps_state = "Alabama"
    if "gps_county" not in st.session_state:
        st.session_state.gps_county = "Madison"
    if "fetch_gps" not in st.session_state:
        st.session_state.fetch_gps = False
    if "camera_facing" not in st.session_state:
        st.session_state.camera_facing = "Rear"
    if "photo_widget_key" not in st.session_state:
        st.session_state.photo_widget_key = 0

    # Tab 2 Cafe Gameplay State
    if "inventory" not in st.session_state:
        st.session_state.inventory = {k: 3 for k in INGREDIENTS_CATALOG}
    if "menu_items" not in st.session_state:
        # Base best buy price is 15 + ingredient values, hidden from player!
        st.session_state.menu_items = [
            {"name": "House Espresso", "ingredients": ["House Espresso Beans"], "price": 20, "sales": 0, "last_feedback": "Not tested yet"},
            {"name": "Honey Oat Latte", "ingredients": ["House Espresso Beans", "Oat & Whole Milk", "Wildflower Honey"], "price": 32, "sales": 0, "last_feedback": "Not tested yet"},
        ]
    if "current_order" not in st.session_state:
        st.session_state.current_order = random.choice(RECIPES)
    if "brew_progress" not in st.session_state:
        st.session_state.brew_progress = []
    if "cafe_log" not in st.session_state:
        st.session_state.cafe_log = "Welcome to your cafe! Craft menu items, serve customers, and buy out rival cafes."

    # 4 CPU Competitors
    if "competitors" not in st.session_state:
        st.session_state.competitors = [
            {"name": "Bean There", "prestige": 15, "customers": 20, "quality": 1.0, "price": 2000, "profit": 130, "owned": False, "img": "images/rival_1.png", "emoji": "🏪"},
            {"name": "Daily Grind", "prestige": 30, "customers": 35, "quality": 1.2, "price": 2000, "profit": 230, "owned": False, "img": "images/rival_2.png", "emoji": "🏬"},
            {"name": "Roast & Toast", "prestige": 50, "customers": 55, "quality": 1.4, "price": 2000, "profit": 370, "owned": False, "img": "images/rival_3.png", "emoji": "🥐"},
            {"name": "Velvet Espresso", "prestige": 75, "customers": 80, "quality": 1.6, "price": 2000, "profit": 560, "owned": False, "img": "images/rival_4.png", "emoji": "👑"},
        ]

init_state()

# --- HELPER FUNCTIONS ---
def reverse_geocode(lat, lon):
    try:
        url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=10&addressdetails=1"
        req = urllib.request.Request(url, headers={"User-Agent": "CafeGameBotanyApp/1.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            addr = data.get("address", {})
            state = addr.get("state", "")
            county = addr.get("county", "").replace(" County", "").strip()
            return state, county
    except Exception:
        return "", ""

def render_picture(img_path, fallback_emoji, caption):
    if os.path.exists(img_path):
        st.image(img_path, caption=caption, use_container_width=True)
    else:
        st.markdown(
            f"""
            <div style="background: linear-gradient(135deg, #f5ebe0, #e3d5ca); border-radius: 12px;
                        padding: 22px; text-align: center; border: 1px solid #d5bdaf; margin-bottom: 8px;">
                <div style="font-size: 46px; line-height: 1.2;">{fallback_emoji}</div>
                <div style="font-size: 13px; font-weight: 600; color: #5e503f; margin-top: 6px;">{caption}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

def calc_hidden_sweet_spot(ingredient_list):
    # Base best buy price is 15 + sum of ingredient values (kept hidden from player)
    return 15 + sum(INGREDIENTS_CATALOG[i]["value"] for i in ingredient_list if i in INGREDIENTS_CATALOG)

def calc_buy_probability(price, sweet_spot):
    if price <= sweet_spot:
        return min(0.98, 0.85 + (sweet_spot - price) * 0.01)
    diff = price - sweet_spot
    return max(0.05, round(0.85 - (diff * 0.045), 2))

def simulate_market_day():
    st.session_state.day += 1
    own_profit = int((st.session_state.customers * 4) + (st.session_state.prestige * 2))
    rival_takeover_profit = 0
    bonus_customers = 0

    for comp in st.session_state.competitors:
        if comp["owned"]:
            rival_takeover_profit += comp["profit"]
            bonus_customers += max(2, comp["customers"] // 8)
            continue

        rival_score = comp["prestige"] * comp["quality"]
        if rival_score > st.session_state.prestige:
            gained = random.randint(1, 5)
            comp["customers"] += gained
            comp["prestige"] += random.randint(0, 2)
            comp["profit"] = int((comp["customers"] * 5) * comp["quality"])
            comp["price"] += gained * 50
        else:
            lost = random.randint(1, 4)
            comp["customers"] = max(5, comp["customers"] - lost)
            comp["prestige"] = max(5, comp["prestige"] - random.randint(0, 1))
            comp["profit"] = int((comp["customers"] * 5) * comp["quality"])
            comp["price"] = max(500, comp["price"] - (lost * 45))

    total_stars = own_profit + rival_takeover_profit
    st.session_state.stars += total_stars
    st.session_state.customers += bonus_customers + random.randint(0, 2)
    st.session_state.cafe_log = (
        f"Day {st.session_state.day}: Earned **{own_profit:,} ⭐** from your cafe "
        f"+ **{rival_takeover_profit:,} ⭐** from bought-out rivals (+{bonus_customers} bonus customers)!"
    )

# --- TOP HEADER BAR ---
h1, h2, h3, h4 = st.columns(4)
h1.metric("⭐ Stars", f"{st.session_state.stars:,}")
h2.metric("🏆 Prestige", st.session_state.prestige)
h3.metric("👥 Customers", st.session_state.customers)
h4.metric("📅 Day", st.session_state.day)

tab1, tab2 = st.tabs(["🌿 Plant Submissions (+100 ⭐)", "☕ Play Cafe Game"])

# ==============================================================================
# TAB 1: PLANT SUBMISSIONS (EDDMapS / Bugwood Style + Photo + GPS + ZIP Export)
# ==============================================================================
with tab1:
    st.header("🌿 Invasive Plant Observation Logger")
    st.caption("Submit verified plant photos and coordinates to earn **+100 ⭐** per entry for your cafe!")

    # Handle GPS Fetch Trigger
    if st.session_state.fetch_gps and HAS_JS_EVAL:
        loc = get_geolocation()
        if loc and "coords" in loc:
            lat = round(loc["coords"]["latitude"], 6)
            lon = round(loc["coords"]["longitude"], 6)
            st.session_state.gps_lat = lat
            st.session_state.gps_lon = lon
            detected_state, detected_county = reverse_geocode(lat, lon)
            if detected_state in US_COUNTIES:
                st.session_state.gps_state = detected_state
                if detected_county in US_COUNTIES[detected_state]:
                    st.session_state.gps_county = detected_county
                else:
                    st.session_state.gps_county = US_COUNTIES[detected_state][0]
            st.session_state.fetch_gps = False
            st.success(f"📍 GPS updated: {lat}, {lon}")

    with st.container(border=True):
        st.subheader("1. Species & Reporter Details")
        r1, r2, r3 = st.columns(3)
        with r1:
            reporter_name = st.text_input("Reporter Name *", value="Field Botanist")
            organization = st.selectbox("Affiliation", ["Citizen Scientist", "County Government", "University Extension", "State Forestry"])
        with r2:
            common_choice = st.selectbox("Common Name *", list(PLANT_SPECIES.keys()))
            if common_choice == "Other / Custom":
                common_name = st.text_input("Enter Custom Common Name *")
                scientific_name = st.text_input("Enter Scientific Name *")
            else:
                common_name = common_choice
                scientific_name = PLANT_SPECIES[common_choice]
                st.markdown(f"**Scientific Name:** :green-badge[{scientific_name}]")
        with r3:
            obs_status = st.selectbox("Status", ["Detected", "Treated", "Eradicated"])
            obs_date = st.date_input("Observation Date", value=datetime.now())

    with st.container(border=True):
        st.subheader("2. Location & GPS Coordinates")
        g1, g2, g3, g4 = st.columns([1.2, 1.2, 1.3, 1.3])
        with g1:
            latitude = st.number_input("Latitude *", value=float(st.session_state.gps_lat), format="%.6f")
        with g2:
            longitude = st.number_input("Longitude *", value=float(st.session_state.gps_lon), format="%.6f")
        with g3:
            state_list = sorted(US_COUNTIES.keys())
            default_state_idx = state_list.index(st.session_state.gps_state) if st.session_state.gps_state in state_list else 0
            selected_state = st.selectbox("State *", state_list, index=default_state_idx)
        with g4:
            county_list = US_COUNTIES.get(selected_state, ["Unknown"])
            default_county_idx = county_list.index(st.session_state.gps_county) if st.session_state.gps_county in county_list else 0
            selected_county = st.selectbox("County *", county_list, index=default_county_idx)

        btn_gps1, btn_gps2 = st.columns([1, 3])
        with btn_gps1:
            if st.button("📍 Autofill GPS Location", use_container_width=True):
                if HAS_JS_EVAL:
                    st.session_state.fetch_gps = True
                    st.rerun()
                else:
                    st.warning("GPS browser module unavailable—enter coordinates manually or use default.")
        with btn_gps2:
            st.caption("If mobile GPS is blocked, your cafe starts with 400 ⭐ and you can adjust coordinates manually.")

    with st.container(border=True):
        st.subheader("3. Plant Photo Evidence *")
        p1, p2 = st.columns(2)
        wk = st.session_state.photo_widget_key
        with p1:
            uploaded_photo = st.file_uploader(
                "Upload Plant Photo (JPG/PNG)",
                type=["jpg", "jpeg", "png"],
                key=f"uploader_{wk}",
            )
        with p2:
            cam_col1, cam_col2 = st.columns([2, 1])
            with cam_col2:
                st.session_state.camera_facing = st.radio(
                    "Camera Lens",
                    ["Rear", "Front"],
                    horizontal=True,
                    key=f"lens_{wk}",
                )
            with cam_col1:
                camera_photo = st.camera_input(
                    f"Take Photo ({st.session_state.camera_facing} Camera)",
                    key=f"cam_{wk}",
                )

        active_photo = camera_photo if camera_photo is not None else uploaded_photo
        if active_photo is not None:
            st.image(active_photo, caption="Ready to attach to observation", width=260)

    # Validate required fields before enabling submit
    form_valid = bool(reporter_name.strip() and common_name.strip() and scientific_name.strip() and active_photo is not None)

    if st.button("✅ Submit Observation (+100 ⭐)", type="primary", disabled=not form_valid, use_container_width=True):
        entry_id = str(uuid.uuid4())[:8]
        photo_filename = f"{entry_id}_{scientific_name.replace(' ', '_')}.jpg"
        st.session_state.photo_store[photo_filename] = active_photo.getvalue()

        new_row = {
            "UUID": entry_id,
            "Reporter": reporter_name.strip(),
            "Affiliation": organization,
            "ScientificName": scientific_name.strip(),
            "CommonName": common_name.strip(),
            "RecordBasis": "Still Image",
            "Status": obs_status,
            "Date": obs_date.strftime("%m/%d/%Y"),
            "Country": "USA",
            "State": selected_state,
            "County": selected_county,
            "Latitude": latitude,
            "Longitude": longitude,
            "Datum": "WGS84",
            "PhotoFile": photo_filename,
        }
        st.session_state.pandas_data.append(new_row)
        st.session_state.stars += 100
        st.session_state.prestige += 2
        st.session_state.photo_widget_key += 1
        st.success(f"🎉 Observation logged! Earned **+100 ⭐** and **+2 Prestige**!")
        st.rerun()

    if not form_valid:
        st.info("Fill in all required fields (*) and capture or upload a photo to unlock Submit.")

    # --- SAVED OBSERVATIONS TABLE, MAP & ZIP EXPORT ---
    if st.session_state.pandas_data:
        st.divider()
        st.subheader("📋 Logged Observations & Export")
        df = pd.DataFrame(st.session_state.pandas_data)
        edited_df = st.data_editor(
            df,
            num_rows="dynamic",
            disabled=["UUID", "ScientificName", "CommonName", "PhotoFile"],
            use_container_width=True,
            key="obs_editor",
        )
        # Sync deletions back to session state
        if len(edited_df) != len(df):
            st.session_state.pandas_data = edited_df.to_dict("records")
            st.rerun()

        map_df = edited_df[["Latitude", "Longitude"]].rename(columns={"Latitude": "lat", "Longitude": "lon"}).dropna()
        if not map_df.empty:
            st.map(map_df)

        # Build ZIP containing CSV + photos
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            csv_bytes = edited_df.to_csv(index=False).encode("utf-8")
            zf.writestr("cafe_game_data.csv", csv_bytes)
            for fname, img_bytes in st.session_state.photo_store.items():
                if fname in edited_df["PhotoFile"].values:
                    zf.writestr(f"images/{fname}", img_bytes)

        c_dl1, c_dl2 = st.columns(2)
        with c_dl1:
            st.download_button(
                "📥 Download CSV Only",
                data=edited_df.to_csv(index=False).encode("utf-8"),
                file_name="cafe_game_data.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with c_dl2:
            st.download_button(
                "📦 Download ZIP (CSV + Photos)",
                data=zip_buf.getvalue(),
                file_name="cafe_game_submissions.zip",
                mime="application/zip",
                type="primary",
                use_container_width=True,
            )

# ==============================================================================
# TAB 2: PLAY CAFE GAME (Story, Upgrades, Brewing, Hidden Sweet-Spot Menu, 4 CPUs)
# ==============================================================================
with tab2:
    st.header("☕ Cafe Empire & Rival Showdown")
    st.info(st.session_state.cafe_log)

    # Current Story Chapter Banner
    current_story = STORY_CHAPTERS[0]
    for req_p, title, body in STORY_CHAPTERS:
        if st.session_state.prestige >= req_p:
            current_story = (req_p, title, body)
    with st.expander(f"📖 {current_story[1]}", expanded=True):
        st.write(current_story[2])

    # --- SECTION A: YOUR CAFE & STAGE UPGRADES ---
    st.subheader("🏠 Your Cafe & Upgrades")
    cur_stage = CAFE_STAGES[st.session_state.cafe_stage - 1]
    c_img, c_info = st.columns([1.2, 2])
    with c_img:
        render_picture(cur_stage["img"], cur_stage["emoji"], f"Stage {cur_stage['level']}: {cur_stage['name']}")
    with c_info:
        st.markdown(f"### {cur_stage['name']} (Level {cur_stage['level']}/4)")
        st.write(f"Daily Base Revenue: **~{(st.session_state.customers * 4) + (st.session_state.prestige * 2):,} ⭐/day**")

        if st.button("▶️ Open Cafe (Advance Day & Collect Profits)", type="primary", use_container_width=True):
            simulate_market_day()
            st.rerun()

        if st.session_state.cafe_stage < len(CAFE_STAGES):
            nxt = CAFE_STAGES[st.session_state.cafe_stage]
            if st.button(
                f"⬆️ Upgrade to {nxt['name']} ({nxt['cost']} ⭐ | +{nxt['prestige_bonus']} Prestige)",
                disabled=st.session_state.stars < nxt["cost"],
                use_container_width=True,
            ):
                st.session_state.stars -= nxt["cost"]
                st.session_state.cafe_stage += 1
                st.session_state.prestige += nxt["prestige_bonus"]
                st.session_state.cafe_log = f"🎊 Upgraded to {nxt['name']}! Prestige +{nxt['prestige_bonus']}!"
                st.rerun()
        else:
            st.success("🌟 Max Cafe Level Reached!")

    st.divider()

    # --- SECTION B: DRINK BREWING MINI-GAME & INGREDIENT SHOP ---
    col_brew, col_shop = st.columns([1.3, 1])

    with col_brew:
        st.subheader("🍹 Serve Customer Mini-Game")
        order = st.session_state.current_order
        with st.container(border=True):
            st.markdown(f"**Customer Tier:** `{order['tier']}` | **Order:** **{order['name']}**")
            st.write("Required Ingredients:", ", ".join(order["ingredients"]))

            has_all_ing = all(st.session_state.inventory.get(ing, 0) > 0 for ing in order["ingredients"])
            step_idx = len(st.session_state.brew_progress)
            total_steps = len(order["steps"])

            st.progress(step_idx / total_steps, text=f"Step {step_idx} of {total_steps}")

            if step_idx < total_steps:
                needed_step = order["steps"][step_idx]
                st.write(f"Next Action: **{needed_step}**")
                btn_cols = st.columns(len(order["steps"]))
                for idx, step_name in enumerate(order["steps"]):
                    with btn_cols[idx]:
                        if st.button(step_name, key=f"step_{idx}", disabled=not has_all_ing, use_container_width=True):
                            if step_name == needed_step:
                                st.session_state.brew_progress.append(step_name)
                                if len(st.session_state.brew_progress) == total_steps:
                                    # Consume ingredients & reward based on tier
                                    for ing in order["ingredients"]:
                                        st.session_state.inventory[ing] -= 1
                                    tier_bonus = {"Regular": 60, "VIP": 130, "Master Botanist": 240}[order["tier"]]
                                    prestige_gain = {"Regular": 2, "VIP": 5, "Master Botanist": 10}[order["tier"]]
                                    st.session_state.stars += tier_bonus
                                    st.session_state.prestige += prestige_gain
                                    st.session_state.customers += 2
                                    st.session_state.brew_progress = []
                                    st.session_state.current_order = random.choice(RECIPES)
                                    st.session_state.cafe_log = f"✅ Served {order['name']} to {order['tier']}! (+{tier_bonus} ⭐, +{prestige_gain} Prestige)"
                                st.rerun()
                            else:
                                # Wrong order step -> lose prestige!
                                st.session_state.prestige = max(0, st.session_state.prestige - 3)
                                st.session_state.brew_progress = []
                                st.session_state.cafe_log = "❌ Ruined the recipe! Lost -3 Prestige."
                                st.rerun()
            if not has_all_ing:
                st.warning("Out of required ingredients! Restock in the shop on the right.")

            if st.button("🚪 Send Customer Away (-4 Prestige)", use_container_width=True):
                st.session_state.prestige = max(0, st.session_state.prestige - 4)
                st.session_state.brew_progress = []
                st.session_state.current_order = random.choice(RECIPES)
                st.session_state.cafe_log = "😞 Sent a customer away! Lost -4 Prestige."
                st.rerun()

    with col_shop:
        st.subheader("🛒 Ingredient Shop")
        with st.container(border=True):
            for item_name, info in INGREDIENTS_CATALOG.items():
                sc1, sc2, sc3 = st.columns([2.2, 1, 1.2])
                sc1.write(f"**{item_name}**")
                sc2.write(f"Stock: `{st.session_state.inventory[item_name]}`")
                with sc3:
                    if st.button(f"+1 ({info['cost']}⭐)", key=f"buy_ing_{item_name}", disabled=st.session_state.stars < info["cost"]):
                        st.session_state.stars -= info["cost"]
                        st.session_state.inventory[item_name] += 1
                        st.rerun()

    st.divider()

    # --- SECTION C: MENU BUILDER & PRICING (HIDDEN SWEET SPOT) ---
    st.subheader("📋 Cafe Menu & Secret Price Testing")
    st.caption("Set your prices wisely! Customers won't tell you the exact sweet spot—watch their reactions when you test sales.")

    with st.expander("➕ Create New Menu Item"):
        new_dish_name = st.text_input("Menu Item Name", placeholder="e.g., Lavender Matcha Latte")
        chosen_ings = st.multiselect("Select Ingredients", list(INGREDIENTS_CATALOG.keys()))
        start_price = st.number_input("Initial Menu Price (⭐)", min_value=5, max_value=200, value=25)
        if st.button("Add to Menu", disabled=not (new_dish_name.strip() and chosen_ings)):
            st.session_state.menu_items.append({
                "name": new_dish_name.strip(),
                "ingredients": chosen_ings,
                "price": int(start_price),
                "sales": 0,
                "last_feedback": "New item—test your price!",
            })
            st.rerun()

    m_cols = st.columns(2)
    for idx, dish in enumerate(st.session_state.menu_items):
        with m_cols[idx % 2]:
            with st.container(border=True):
                st.markdown(f"#### {dish['name']}")
                ing_cost = sum(INGREDIENTS_CATALOG[i]["cost"] for i in dish["ingredients"] if i in INGREDIENTS_CATALOG)
                st.write(f"Ingredients: {', '.join(dish['ingredients'])} (Supply Cost: **{ing_cost} ⭐**)")

                new_price = st.slider(
                    "Set Menu Price (⭐)",
                    min_value=5,
                    max_value=120,
                    value=dish["price"],
                    key=f"menu_price_{idx}",
                )
                dish["price"] = new_price

                # Sweet spot stays completely hidden; only customer reaction & sales are revealed
                sweet_spot = calc_hidden_sweet_spot(dish["ingredients"])
                buy_prob = calc_buy_probability(new_price, sweet_spot)

                st.write(f"Customer Reaction: **{dish['last_feedback']}** | Total Sold: `{dish['sales']}`")

                if st.button(f"📣 Offer {dish['name']} to Crowd", key=f"sell_menu_{idx}", use_container_width=True):
                    crowd = max(3, st.session_state.customers // 5)
                    buyers = sum(1 for _ in range(crowd) if random.random() < buy_prob)
                    revenue = buyers * new_price
                    st.session_state.stars += revenue
                    dish["sales"] += buyers

                    if buyers == 0:
                        dish["last_feedback"] = "😡 Way too expensive! Nobody bought it."
                    elif buyers < crowd * 0.4:
                        dish["last_feedback"] = "🤔 Hesitant crowd—price feels a bit steep."
                    elif new_price < sweet_spot - 5:
                        dish["last_feedback"] = "🤑 Sold fast! Customers think it's a bargain—could charge more?"
                    else:
                        dish["last_feedback"] = "😍 Huge hit! Customers loved the value!"

                    st.session_state.cafe_log = f"Menu Rush ({dish['name']}): Sold {buyers}/{crowd} orders for **+{revenue:,} ⭐**!"
                    st.rerun()

    st.divider()

    # --- SECTION D: 4 CPU COMPETITORS & TAKEOVER SYSTEM ---
    st.subheader("⚔️ 4 CPU Competitors (Buy Out to Claim Their Profits)")
    st.caption("Rivals compete with you for customers! Their buyout price starts at **2,000 ⭐** and rises or falls based on how well they do.")

    r_cols = st.columns(2)
    for idx, comp in enumerate(st.session_state.competitors):
        with r_cols[idx % 2]:
            with st.container(border=True):
                rc1, rc2 = st.columns([1, 1.6])
                with rc1:
                    render_picture(comp["img"], comp["emoji"], comp["name"])
                with rc2:
                    st.markdown(f"### {comp['name']}")
                    if comp["owned"]:
                        st.success(
                            f"🏆 **OWNED!** Paying you **+{comp['profit']:,} ⭐/day** "
                            f"and sending **+{max(2, comp['customers'] // 8)} customers/day**!"
                        )
                    else:
                        diff = comp["price"] - 2000
                        trend = f"📈 +{diff:,}" if diff > 0 else (f"📉 {diff:,}" if diff < 0 else "➖ Base 2,000")
                        st.write(f"⭐ **Prestige:** {comp['prestige']} | ✨ **Quality:** {comp['quality']}x")
                        st.write(f"👥 **Customers:** {comp['customers']} | 💵 **Daily Profit:** {comp['profit']:,} ⭐")
                        st.write(f"🏷️ **Buyout Price:** **{comp['price']:,} ⭐** ({trend})")

                        can_buy = st.session_state.stars >= comp["price"]
                        if st.button(
                            f"Buy Out {comp['name']} ({comp['price']:,} ⭐)",
                            key=f"buy_rival_{idx}",
                            disabled=not can_buy,
                            use_container_width=True,
                        ):
                            st.session_state.stars -= comp["price"]
                            comp["owned"] = True
                            # Takeover advantage: absorb all customers, half prestige, and all future daily profits
                            st.session_state.customers += comp["customers"]
                            st.session_state.prestige += comp["prestige"] // 2
                            st.session_state.cafe_log = (
                                f"🎉 Acquired **{comp['name']}**! Absorbed +{comp['customers']} customers "
                                f"and claimed **+{comp['profit']:,} ⭐/day** in ongoing profits!"
                            )
                            st.rerun()