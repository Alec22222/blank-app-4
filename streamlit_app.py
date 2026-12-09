import streamlit as st
import pandas as pd
import random
import io
import zipfile
from datetime import datetime

try:
    from streamlit_js_eval import get_geolocation, streamlit_js_eval
    HAS_JS_EVAL = True
except ImportError:
    HAS_JS_EVAL = False

try:
    from us_counties import US_COUNTIES
except ImportError:
    US_COUNTIES = {
        "Alabama": ["Madison", "Limestone", "Morgan", "Jefferson", "Mobile", "Baldwin"],
        "Georgia": ["Fulton", "DeKalb", "Cobb", "Gwinnett", "Chatham"],
        "Tennessee": ["Davidson", "Shelby", "Knox", "Hamilton", "Rutherford"],
        "California": ["Los Angeles", "San Diego", "Orange", "Santa Clara", "Alameda"],
        "Texas": ["Harris", "Dallas", "Tarrant", "Bexar", "Travis"],
        "Florida": ["Miami-Dade", "Broward", "Palm Beach", "Hillsborough", "Orange"],
    }

st.set_page_config(page_title="Botanical Cafe Empire", page_icon="🌿", layout="wide")

# --- PLANT DATABASE FOR TAB 1 ---
PLANT_SPECIES = {
    "Chinese Privet": "Ligustrum sinense",
    "Kudzu": "Pueraria montana",
    "Japanese Honeysuckle": "Lonicera japonica",
    "English Ivy": "Hedera helix",
    "Bradford Pear": "Pyrus calleryana",
    "Multiflora Rose": "Rosa multiflora",
    "Autumn Olive": "Elaeagnus umbellata",
    "Tree of Heaven": "Ailanthus altissima",
    "Wild Bergamot": "Monarda fistulosa",
    "Purple Coneflower": "Echinacea purpurea",
    "Other / Custom": "Species undetermined",
}

# --- CAFE DEFAULT DATA FOR TAB 2 ---
DEFAULT_INGREDIENTS = {
    "Coffee Beans": {"cost": 3, "stock": 12, "emoji": "🫘"},
    "Matcha Powder": {"cost": 5, "stock": 8, "emoji": "🍵"},
    "Wild Honey": {"cost": 4, "stock": 10, "emoji": "🍯"},
    "Lavender Buds": {"cost": 4, "stock": 8, "emoji": "🪻"},
    "Oat Milk": {"cost": 2, "stock": 12, "emoji": "🥛"},
    "Berry Syrup": {"cost": 3, "stock": 8, "emoji": "🫐"},
    "Mint Leaves": {"cost": 2, "stock": 10, "emoji": "🌿"},
    "Cinnamon": {"cost": 2, "stock": 10, "emoji": "🪵"},
}

DEFAULT_MENU = [
    {
        "name": "Forest Espresso",
        "ingredients": {"Coffee Beans": 1},
        "price": 20,
        "hidden_sweet_spot": 18,
    },
    {
        "name": "Honey Matcha Latte",
        "ingredients": {"Matcha Powder": 1, "Wild Honey": 1, "Oat Milk": 1},
        "price": 20,
        "hidden_sweet_spot": 26,
    },
    {
        "name": "Lavender Mist Tea",
        "ingredients": {"Lavender Buds": 1, "Wild Honey": 1},
        "price": 20,
        "hidden_sweet_spot": 22,
    },
]

DEFAULT_CPUS = [
    {"name": "Bean & Sprout Co.", "stars": 1800, "prestige": 12, "popularity": 55, "owner": "CPU"},
    {"name": "Velvet Roast", "stars": 2200, "prestige": 18, "popularity": 65, "owner": "CPU"},
    {"name": "Flora Brews", "stars": 1500, "prestige": 10, "popularity": 48, "owner": "CPU"},
    {"name": "Apex Coffee Lab", "stars": 2600, "prestige": 24, "popularity": 72, "owner": "CPU"},
]

CUSTOMER_NAMES = [
    ("🦊 Pip the Botanist", "Loves earthy & floral flavors!"),
    ("🦉 Prof. Hoot", "Appreciates bold, cozy brews."),
    ("🐿️ Hazel the Hiker", "Always hungry after a long trail walk!"),
    ("🦔 Bramble", "Looking for a sweet treat today."),
    ("🦌 Fern", "Enjoys smooth, comforting drinks."),
    ("🐝 Clover", "Has a big sweet tooth!"),
]

BREW_STYLES = {
    "❄️ Iced Shake": {"mult": 1.05, "desc": "Crisp & refreshing chill"},
    "🔥 Cozy Steamed": {"mult": 1.15, "desc": "Warm, rich & aromatic"},
    "✨ Artisan Froth": {"mult": 1.25, "desc": "Velvety micro-foam finish"},
}


def init_state():
    if "stars" not in st.session_state:
        st.session_state.stars = 400
    if "prestige" not in st.session_state:
        st.session_state.prestige = 10
    if "stage" not in st.session_state:
        st.session_state.stage = 1
    if "day" not in st.session_state:
        st.session_state.day = 1
    if "streak" not in st.session_state:
        st.session_state.streak = 0
    if "pantry" not in st.session_state:
        st.session_state.pantry = {k: dict(v) for k, v in DEFAULT_INGREDIENTS.items()}
    if "menu" not in st.session_state:
        st.session_state.menu = [
            {
                "name": m["name"],
                "ingredients": dict(m["ingredients"]),
                "price": m["price"],
                "hidden_sweet_spot": m["hidden_sweet_spot"],
            }
            for m in DEFAULT_MENU
        ]
    if "cpus" not in st.session_state:
        st.session_state.cpus = [dict(c) for c in DEFAULT_CPUS]
    # Tab 1 Botanical / EDDMapS Submission Data & Photos
    if "df" not in st.session_state:
        st.session_state.df = pd.DataFrame(
            columns=[
                "UUID",
                "Common Name",
                "Scientific Name",
                "Status",
                "Date",
                "State",
                "County",
                "Latitude",
                "Longitude",
                "Accuracy (m)",
                "Photo File",
                "Stars Earned",
            ]
        )
    if "saved_photos" not in st.session_state:
        st.session_state.saved_photos = {}
    if "cam_counter" not in st.session_state:
        st.session_state.cam_counter = 0
    if "gps_lat" not in st.session_state:
        st.session_state.gps_lat = 34.6993
    if "gps_lon" not in st.session_state:
        st.session_state.gps_lon = -86.7483
    if "gps_acc" not in st.session_state:
        st.session_state.gps_acc = 10.0
    if "last_order_feedback" not in st.session_state:
        st.session_state.last_order_feedback = ""
    if "difficulty" not in st.session_state:
        st.session_state.difficulty = "Normal"
    # Interactive Cooking Mini-Game States (Tab 2)
    if "current_customer" not in st.session_state:
        st.session_state.current_customer = None
    if "mixing_bowl" not in st.session_state:
        st.session_state.mixing_bowl = []
    if "brew_heat" not in st.session_state:
        st.session_state.brew_heat = 50
    if "brew_style" not in st.session_state:
        st.session_state.brew_style = "🔥 Cozy Steamed"


def spawn_customer():
    if not st.session_state.menu:
        return None
    cust_name, cust_bio = random.choice(CUSTOMER_NAMES)
    wanted_item = random.choice(st.session_state.menu)
    target_temp = random.choice([25, 45, 65, 80, 90])
    target_style = random.choice(list(BREW_STYLES.keys()))
    return {
        "customer": cust_name,
        "bio": cust_bio,
        "item_name": wanted_item["name"],
        "recipe": dict(wanted_item["ingredients"]),
        "price": wanted_item["price"],
        "hidden_sweet_spot": wanted_item["hidden_sweet_spot"],
        "target_temp": target_temp,
        "target_style": target_style,
    }


def compute_hidden_sweet_spot(ingredients_dict):
    base_value = 15
    total_ing_cost = sum(
        st.session_state.pantry.get(ing, {"cost": 3})["cost"] * qty
        for ing, qty in ingredients_dict.items()
    )
    return max(8, base_value + total_ing_cost + random.randint(-2, 3))


def get_reaction_message(price, sweet_spot, cook_quality):
    diff = price - sweet_spot
    if cook_quality == "Disaster":
        return "💥 Oops! Wrong ingredients or burnt brew—the customer couldn't drink it!"
    if abs(diff) <= 2 and cook_quality == "Masterpiece":
        return "🌟 MASTERPIECE & BIG HIT! People loved this drink and this price!"
    elif abs(diff) <= 2:
        return "🔥 Big hit! People loved this price!"
    elif diff < -5:
        return "⚡ Sold out fast — customers thought it was a steal!"
    elif diff < -2:
        return "😊 Great value! Customers were very happy with the price."
    elif diff <= 5:
        return "🤔 A bit pricey, though they enjoyed the drink!"
    else:
        return "😬 Too expensive! Customers hesitated at that price."


def calculate_order_probability(price, sweet_spot, cook_bonus):
    diff = price - sweet_spot
    if diff <= -4:
        base_prob = 0.95
    elif abs(diff) <= 2:
        base_prob = 0.90
    elif diff <= 5:
        base_prob = 0.60
    elif diff <= 9:
        base_prob = 0.30
    else:
        base_prob = 0.10
    return min(0.99, max(0.05, base_prob + cook_bonus))


def start_new_cafe():
    st.session_state.stage = 1
    st.session_state.day = 1
    st.session_state.streak = 0
    st.session_state.mixing_bowl = []
    st.session_state.current_customer = spawn_customer()
    st.session_state.last_order_feedback = (
        "🏪 Opened a brand-new cafe! Stage 1, Day 1 — all Stars, Prestige, Pantry, and Menu carried over."
    )
    for cpu in st.session_state.cpus:
        cpu["owner"] = "CPU"


def calculate_cpu_buyout_price(cpu):
    base = 2000
    perf_bonus = int(cpu["stars"] * 0.25 + cpu["prestige"] * 30 + cpu["popularity"] * 10)
    return base + perf_bonus


def simulate_cpu_day():
    diff_mult = {"Easy": 0.75, "Normal": 1.0, "Hard": 1.35}[st.session_state.difficulty]
    for cpu in st.session_state.cpus:
        if cpu["owner"] == "Player":
            dividend = int(cpu["prestige"] * 4 + cpu["popularity"] * 1.5)
            st.session_state.stars += dividend
        else:
            earned = int(random.randint(60, 140) * diff_mult * (1 + cpu["popularity"] / 100))
            cpu["stars"] += earned
            if random.random() < 0.45 * diff_mult:
                cpu["prestige"] += 1
            cpu["popularity"] = min(100, max(10, cpu["popularity"] + random.randint(-2, 4)))


def build_zip_bundle(df, photos_dict):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("cafe_game_data.csv", df.to_csv(index=False))
        for fname, img_bytes in photos_dict.items():
            zf.writestr(f"photos/{fname}", img_bytes)
    buf.seek(0)
    return buf.getvalue()


init_state()
if st.session_state.current_customer is None and st.session_state.menu:
    st.session_state.current_customer = spawn_customer()

# --- TOP HUD ---
st.title("🌿 Botanical Cafe Empire")
hud1, hud2, hud3, hud4, hud5, hud6 = st.columns(6)
hud1.metric("⭐ Stars", f"{st.session_state.stars:,}")
hud2.metric("🏆 Prestige", st.session_state.prestige)
hud3.metric("🔥 Streak", f"{st.session_state.streak}x")
hud4.metric("🏪 Stage", st.session_state.stage)
hud5.metric("📅 Day", st.session_state.day)
hud6.selectbox("Difficulty", ["Easy", "Normal", "Hard"], key="difficulty")

if st.session_state.stars <= 0 and st.session_state.prestige <= 0:
    st.error("💔 Your cafe ran out of Stars and Prestige!")
    if st.button("🏪 Start New Cafe (Keep Pantry & Menu)", type="primary"):
        start_new_cafe()
        st.rerun()

tab1, tab2 = st.tabs(["🌱 Tab 1: Plant Sightings & Field Log", "☕ Tab 2: Cafe Kitchen & Rivals"])

# ==========================================
# TAB 1: RESTORED PLANT SUBMISSION, CAMERA, GPS, STATE/COUNTY & TABLE
# ==========================================
with tab1:
    st.subheader("🌿 Plant Sighting Submission & Field Log")
    st.caption("Capture or upload plant sightings, autofill GPS coordinates, and earn ⭐ Stars for your cafe!")

    # --- GPS AUTOFILL CONTROLS ---
    gps_c1, gps_c2, gps_c3 = st.columns([1.2, 1.4, 1.4])
    with gps_c1:
        if HAS_JS_EVAL:
            if st.button("📍 Get Live GPS Coordinates", use_container_width=True):
                loc = get_geolocation()
                if loc and "coords" in loc:
                    st.session_state.gps_lat = float(loc["coords"]["latitude"])
                    st.session_state.gps_lon = float(loc["coords"]["longitude"])
                    st.session_state.gps_acc = float(loc["coords"].get("accuracy", 10.0))
                    st.success("GPS coordinates updated!")
                else:
                    st.warning("Waiting for browser location permission...")
        else:
            st.info("`streamlit-js-eval` not active; enter coordinates manually below.")

    with gps_c2:
        lat_val = st.number_input(
            "Latitude",
            value=float(st.session_state.gps_lat),
            format="%.6f",
            key="lat_input_box",
        )
        st.session_state.gps_lat = lat_val

    with gps_c3:
        lon_val = st.number_input(
            "Longitude",
            value=float(st.session_state.gps_lon),
            format="%.6f",
            key="lon_input_box",
        )
        st.session_state.gps_lon = lon_val

    # --- PLANT SELECTION & LOCATION DROPDOWNS ---
    sel_c1, sel_c2, sel_c3, sel_c4 = st.columns(4)
    with sel_c1:
        common_name = st.selectbox("Plant Common Name", list(PLANT_SPECIES.keys()))
        if common_name == "Other / Custom":
            custom_common = st.text_input("Enter Custom Common Name", placeholder="e.g., Sweetgum")
            custom_sci = st.text_input("Enter Scientific Name", placeholder="e.g., Liquidambar styraciflua")
            final_common = custom_common.strip()
            final_sci = custom_sci.strip() if custom_sci.strip() else "Species undetermined"
        else:
            final_common = common_name
            final_sci = PLANT_SPECIES[common_name]
            st.caption(f"Scientific Name: *{final_sci}*")

    with sel_c2:
        detection_status = st.selectbox("Detection Status", ["Detected", "Undetected", "Treated / Managed"])

    with sel_c3:
        state_list = sorted(list(US_COUNTIES.keys()))
        default_state_idx = state_list.index("Alabama") if "Alabama" in state_list else 0
        selected_state = st.selectbox("State", state_list, index=default_state_idx)

    with sel_c4:
        counties_for_state = US_COUNTIES.get(selected_state, ["Unknown"])
        default_county_idx = counties_for_state.index("Madison") if "Madison" in counties_for_state else 0
        selected_county = st.selectbox("County", counties_for_state, index=default_county_idx)

    # --- CAMERA INPUT (DEFAULT) OR FILE UPLOAD ---
    cam_mode = st.radio(
        "Photo Source",
        ["📷 Built-in Camera", "📁 Upload Image File"],
        horizontal=True,
    )

    captured_file = None
    if cam_mode == "📷 Built-in Camera":
        captured_file = st.camera_input(
            "Take Plant Photo",
            key=f"plant_camera_{st.session_state.cam_counter}",
        )
    else:
        captured_file = st.file_uploader(
            "Upload Plant Photo",
            type=["png", "jpg", "jpeg"],
            key=f"plant_uploader_{st.session_state.cam_counter}",
        )

    # Submit button disabled when plant name is empty
    can_submit = bool(final_common)
    if st.button("🌿 Submit Plant Sighting (+100 ⭐)", type="primary", disabled=not can_submit):
        new_uuid = len(st.session_state.df) + 1
        photo_filename = ""
        reward = 100

        if captured_file is not None:
            img_bytes = captured_file.getvalue()
            ext = "jpg" if "jpeg" in (captured_file.type or "jpeg") else "png"
            photo_filename = f"sighting_{new_uuid}_{final_common.replace(' ', '_')}.{ext}"
            st.session_state.saved_photos[photo_filename] = img_bytes
            reward += 25

        st.session_state.stars += reward

        new_record = pd.DataFrame(
            [
                {
                    "UUID": new_uuid,
                    "Common Name": final_common,
                    "Scientific Name": final_sci,
                    "Status": detection_status,
                    "Date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "State": selected_state,
                    "County": selected_county,
                    "Latitude": round(st.session_state.gps_lat, 6),
                    "Longitude": round(st.session_state.gps_lon, 6),
                    "Accuracy (m)": round(st.session_state.gps_acc, 1),
                    "Photo File": photo_filename if photo_filename else "None",
                    "Stars Earned": reward,
                }
            ]
        )

        st.session_state.df = pd.concat([st.session_state.df, new_record], ignore_index=True)
        # Increment camera counter so the captured photo widget auto-clears after submission
        st.session_state.cam_counter += 1
        st.success(f"Saved **{final_common}** (*{final_sci}*) and earned **+{reward} ⭐**!")
        st.rerun()

    st.divider()

    # --- SAVED RECORDS DATA EDITOR (DELETE ROWS ALLOWED, CELL EDITING LOCKED) & MAP ---
    st.markdown("### 📊 Saved Plant Sightings Log")
    if st.session_state.df.empty:
        st.info("No plant sightings logged yet. Submit one above to earn ⭐ Stars!")
    else:
        edited_df = st.data_editor(
            st.session_state.df,
            num_rows="dynamic",
            disabled=list(st.session_state.df.columns),
            use_container_width=True,
            key="sightings_editor",
        )
        if len(edited_df) != len(st.session_state.df):
            st.session_state.df = edited_df.reset_index(drop=True)
            st.rerun()

        # Map of logged coordinates
        map_df = st.session_state.df[["Latitude", "Longitude"]].dropna().rename(
            columns={"Latitude": "lat", "Longitude": "lon"}
        )
        if not map_df.empty:
            st.map(map_df)

        # CSV & ZIP Downloads
        dl_c1, dl_c2 = st.columns(2)
        with dl_c1:
            csv_data = st.session_state.df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Download CSV (cafe_game_data.csv)",
                data=csv_data,
                file_name="cafe_game_data.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with dl_c2:
            zip_data = build_zip_bundle(st.session_state.df, st.session_state.saved_photos)
            st.download_button(
                label="📦 Download CSV + Photos Bundle (.zip)",
                data=zip_data,
                file_name="cafe_game_bundle.zip",
                mime="application/zip",
                use_container_width=True,
            )

# ==========================================
# TAB 2: INTERACTIVE COOKING MINI-GAME & RIVALS
# ==========================================
with tab2:
    top_bar1, top_bar2 = st.columns([3, 1])
    with top_bar1:
        st.subheader("👨‍🍳 Interactive Brew Station & Cafe Management")
    with top_bar2:
        if st.button("🏪 Start New Cafe", use_container_width=True):
            start_new_cafe()
            st.rerun()

    if st.session_state.last_order_feedback:
        st.info(st.session_state.last_order_feedback)

    # --- SECTION 1: INTERACTIVE COOKING MINI-GAME ---
    st.markdown("### 🎮 Live Customer Order & Brew Mini-Game")

    if not st.session_state.menu:
        st.warning("Your menu is empty! Add a drink below to open your kitchen.")
    else:
        if st.session_state.current_customer is None:
            st.session_state.current_customer = spawn_customer()

        ticket = st.session_state.current_customer
        matching_menu = next((m for m in st.session_state.menu if m["name"] == ticket["item_name"]), None)
        if matching_menu is None:
            st.session_state.current_customer = spawn_customer()
            ticket = st.session_state.current_customer
        else:
            ticket["price"] = matching_menu["price"]
            ticket["hidden_sweet_spot"] = matching_menu["hidden_sweet_spot"]
            ticket["recipe"] = dict(matching_menu["ingredients"])

        kitchen_left, kitchen_right = st.columns([1.2, 1.8])

        with kitchen_left:
            with st.container(border=True):
                st.markdown("#### 🧾 Order Ticket")
                st.markdown(f"**Customer:** {ticket['customer']}")
                st.caption(ticket["bio"])
                st.markdown(f"**Wants:** `{ticket['item_name']}` (**{ticket['price']} ⭐**)")
                recipe_badges = " + ".join(
                    [
                        f"{st.session_state.pantry.get(ing, {}).get('emoji', '🌿')} {qty}x {ing}"
                        for ing, qty in ticket["recipe"].items()
                    ]
                )
                st.markdown(f"**Recipe Needed:** {recipe_badges}")
                st.markdown(f"**Target Brew Heat:** `{ticket['target_temp']}°`")
                st.markdown(f"**Prep Finish:** `{ticket['target_style']}`")

                if st.button("⏭️ Next Customer (-1 🏆)", use_container_width=True):
                    st.session_state.prestige = max(0, st.session_state.prestige - 1)
                    st.session_state.streak = 0
                    st.session_state.mixing_bowl = []
                    st.session_state.current_customer = spawn_customer()
                    st.rerun()

        with kitchen_right:
            with st.container(border=True):
                st.markdown("#### 🥣 Step 1: Toss Ingredients into the Shaker / Pitcher")
                pantry_keys = list(st.session_state.pantry.keys())
                btn_cols = st.columns(4)
                for idx, ing in enumerate(pantry_keys):
                    info = st.session_state.pantry[ing]
                    in_bowl_count = st.session_state.mixing_bowl.count(ing)
                    available = info["stock"] - in_bowl_count
                    with btn_cols[idx % 4]:
                        if st.button(
                            f"{info['emoji']} {ing} ({available})",
                            key=f"toss_{idx}",
                            disabled=available <= 0,
                            use_container_width=True,
                        ):
                            st.session_state.mixing_bowl.append(ing)
                            st.rerun()

                if st.session_state.mixing_bowl:
                    bowl_icons = "  ➕  ".join(
                        [
                            f"{st.session_state.pantry.get(i, {}).get('emoji', '🌿')} **{i}**"
                            for i in st.session_state.mixing_bowl
                        ]
                    )
                    st.success(f"**In Your Pitcher:** {bowl_icons}")
                else:
                    st.warning("**In Your Pitcher:** _(Empty — tap ingredients above to build the drink!)_")

                bowl_act1, bowl_act2 = st.columns(2)
                with bowl_act1:
                    if st.button("🧹 Empty Pitcher", use_container_width=True, disabled=len(st.session_state.mixing_bowl) == 0):
                        st.session_state.mixing_bowl = []
                        st.rerun()
                with bowl_act2:
                    if st.button("⚡ Quick-Fill Recipe", use_container_width=True):
                        needed = []
                        can_fill = True
                        for ing, qty in ticket["recipe"].items():
                            if st.session_state.pantry.get(ing, {"stock": 0})["stock"] < qty:
                                can_fill = False
                            needed.extend([ing] * qty)
                        if can_fill:
                            st.session_state.mixing_bowl = needed
                            st.rerun()
                        else:
                            st.error("Not enough stock in Pantry! Restock below.")

                st.markdown("#### 🌡️ Step 2: Dial In Brew Heat & Finish")
                dial_col1, dial_col2 = st.columns(2)
                with dial_col1:
                    chosen_temp = st.slider(
                        "Brew Temperature (°)",
                        min_value=10,
                        max_value=100,
                        value=st.session_state.brew_heat,
                        step=5,
                        key="brew_heat",
                    )
                with dial_col2:
                    chosen_style = st.radio(
                        "Finishing Style",
                        options=list(BREW_STYLES.keys()),
                        horizontal=True,
                        key="brew_style",
                    )

                if st.button(
                    f"🔔 Ring Bell & Serve {ticket['item_name']}!",
                    type="primary",
                    use_container_width=True,
                    disabled=len(st.session_state.mixing_bowl) == 0,
                ):
                    bowl_counts = {}
                    for ing in st.session_state.mixing_bowl:
                        bowl_counts[ing] = bowl_counts.get(ing, 0) + 1

                    for ing, qty in bowl_counts.items():
                        st.session_state.pantry[ing]["stock"] = max(0, st.session_state.pantry[ing]["stock"] - qty)

                    recipe_exact = bowl_counts == ticket["recipe"]
                    temp_diff = abs(chosen_temp - ticket["target_temp"])
                    style_exact = chosen_style == ticket["target_style"]

                    if not recipe_exact:
                        cook_quality = "Disaster"
                        cook_bonus = -0.50
                        tip_stars = 0
                    elif temp_diff <= 5 and style_exact:
                        cook_quality = "Masterpiece"
                        cook_bonus = 0.25
                        tip_stars = 6 + st.session_state.streak * 2
                    elif temp_diff <= 15:
                        cook_quality = "Great"
                        cook_bonus = 0.10
                        tip_stars = 3 + st.session_state.streak
                    else:
                        cook_quality = "Okay"
                        cook_bonus = 0.0
                        tip_stars = 1

                    price = ticket["price"]
                    sweet_spot = ticket["hidden_sweet_spot"]
                    prob = calculate_order_probability(price, sweet_spot, cook_bonus)
                    reaction = get_reaction_message(price, sweet_spot, cook_quality)

                    if cook_quality != "Disaster" and random.random() <= prob:
                        st.session_state.streak += 1
                        total_earned = price + tip_stars
                        st.session_state.stars += total_earned
                        prestige_gain = 3 if cook_quality == "Masterpiece" else 1
                        if abs(price - sweet_spot) <= 2:
                            prestige_gain += 1
                        st.session_state.prestige += prestige_gain

                        st.session_state.last_order_feedback = (
                            f"✅ **{cook_quality}!** Served **{ticket['item_name']}** to {ticket['customer']} "
                            f"for **{price} ⭐ + {tip_stars} ⭐ tip** (Streak {st.session_state.streak}x)! — {reaction}"
                        )
                    else:
                        st.session_state.streak = 0
                        st.session_state.prestige = max(0, st.session_state.prestige - 1)
                        st.session_state.last_order_feedback = (
                            f"❌ {ticket['customer']} passed on **{ticket['item_name']}** ({price} ⭐) — {reaction}"
                        )

                    st.session_state.mixing_bowl = []
                    st.session_state.current_customer = spawn_customer()
                    st.session_state.day += 1
                    if st.session_state.day % 5 == 0:
                        st.session_state.stage += 1
                    simulate_cpu_day()
                    st.rerun()

    st.divider()

    # --- SECTION 2: CAFE UPGRADE & MENU EDITOR ---
    up_col, menu_col = st.columns([1, 2.2])

    with up_col:
        st.markdown("### ✨ Cafe Expansion")
        upgrade_cost = st.session_state.stage * 250
        st.write(f"Current Stage: **Stage {st.session_state.stage}**")
        st.write(f"Upgrade Cost: **{upgrade_cost} ⭐**")
        if st.button("⬆️ Upgrade Cafe Stage", disabled=st.session_state.stars < upgrade_cost, use_container_width=True):
            st.session_state.stars -= upgrade_cost
            st.session_state.stage += 1
            st.session_state.prestige += 5
            st.session_state.last_order_feedback = f"🎉 Upgraded to **Stage {st.session_state.stage}** (+5 🏆 Prestige)!"
            st.rerun()

    with menu_col:
        st.markdown("### 📋 Menu Pricing & New Creations")
        st.caption("Test prices and watch customer reactions—no hidden targets or sales counters shown!")

        for idx, item in enumerate(st.session_state.menu):
            m_col1, m_col2, m_col3 = st.columns([3, 2, 1])
            ing_text = ", ".join([f"{q}x {k}" for k, q in item["ingredients"].items()])
            with m_col1:
                st.markdown(f"**{item['name']}**  _{ing_text}_")
            with m_col2:
                new_price = st.number_input(
                    f"Price (⭐) — {item['name']}",
                    min_value=1,
                    max_value=200,
                    value=int(item["price"]),
                    key=f"menu_price_{idx}",
                )
                if new_price != item["price"]:
                    st.session_state.menu[idx]["price"] = int(new_price)
            with m_col3:
                if len(st.session_state.menu) > 1:
                    if st.button("🗑️ Remove", key=f"del_menu_{idx}"):
                        st.session_state.menu.pop(idx)
                        st.rerun()

        with st.expander("➕ Add Thing to Menu", expanded=True):
            with st.form("add_to_menu_form", clear_on_submit=True):
                new_item_name = st.text_input("New Item Name", placeholder="e.g., Cinnamon Berry Cold Brew")
                selected_ings = st.multiselect(
                    "Pick Ingredients (1 unit each)",
                    options=list(st.session_state.pantry.keys()),
                    default=["Coffee Beans", "Oat Milk"],
                )
                new_item_price = st.number_input(
                    "Set Menu Price (⭐)",
                    min_value=1,
                    max_value=200,
                    value=20,
                )
                add_btn = st.form_submit_button("➕ Add Thing to Menu", type="primary")

                if add_btn:
                    clean_name = new_item_name.strip()
                    if not clean_name:
                        st.warning("Give your new menu item a fun name first!")
                    elif not selected_ings:
                        st.warning("Pick at least one ingredient for your recipe!")
                    elif any(m["name"].lower() == clean_name.lower() for m in st.session_state.menu):
                        st.warning("An item with that name is already on your menu!")
                    else:
                        recipe_dict = {ing: 1 for ing in selected_ings}
                        hidden_target = compute_hidden_sweet_spot(recipe_dict)
                        st.session_state.menu.append(
                            {
                                "name": clean_name,
                                "ingredients": recipe_dict,
                                "price": int(new_item_price),
                                "hidden_sweet_spot": hidden_target,
                            }
                        )
                        st.success(f"Added **{clean_name}** to your menu at **{int(new_item_price)} ⭐**!")
                        st.rerun()

    st.divider()

    # --- SECTION 3: INGREDIENT SHOP & PANTRY ---
    st.markdown("### 🧺 Ingredient Pantry & Market")
    ing_cols = st.columns(4)
    for idx, (ing_name, info) in enumerate(st.session_state.pantry.items()):
        with ing_cols[idx % 4]:
            st.markdown(f"**{info['emoji']} {ing_name}**")
            st.write(f"Stock: **{info['stock']}** | Cost: **{info['cost']} ⭐**")
            if st.button(f"Buy +5 ({info['cost'] * 5} ⭐)", key=f"buy_ing_{idx}"):
                total_cost = info["cost"] * 5
                if st.session_state.stars >= total_cost:
                    st.session_state.stars -= total_cost
                    st.session_state.pantry[ing_name]["stock"] += 5
                    st.rerun()
                else:
                    st.warning("Not enough ⭐ Stars!")

    st.divider()

    # --- SECTION 4: 4 CPU COMPETITORS ---
    st.markdown("### 🏆 Rival Cafes (4 CPU Competitors)")
    cpu_cols = st.columns(4)
    for idx, cpu in enumerate(st.session_state.cpus):
        with cpu_cols[idx]:
            st.markdown(f"**{cpu['name']}**")
            st.write(f"⭐ Stars: **{cpu['stars']:,}**")
            st.write(f"🏆 Prestige: **{cpu['prestige']}**")
            st.write(f"📈 Popularity: **{cpu['popularity']}%**")
            if cpu["owner"] == "Player":
                st.success("✅ Owned by You")
            else:
                buyout_cost = calculate_cpu_buyout_price(cpu)
                if st.button(f"Buy Rival ({buyout_cost:,} ⭐)", key=f"buy_cpu_{idx}"):
                    if st.session_state.stars >= buyout_cost:
                        st.session_state.stars -= buyout_cost
                        st.session_state.cpus[idx]["owner"] = "Player"
                        st.session_state.prestige += 10
                        st.session_state.last_order_feedback = (
                            f"🏢 Acquired **{cpu['name']}**! (+10 🏆 Prestige & daily Star dividends)"
                        )
                        st.rerun()
                    else:
                        st.warning(f"Need {buyout_cost:,} ⭐!")