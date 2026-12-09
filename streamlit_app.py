import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import random
import io
import base64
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

# --- TAB 1 PLANT DATABASE ---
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

TAB1_COLUMNS = [
    "UUID",
    "CommonName",
    "ScientificName",
    "OccurrenceStatus",
    "ObservationDate",
    "StateProvince",
    "County",
    "Latitude_Decimal",
    "Longitude_Decimal",
    "CoordinateUncertaintyInMeters",
    "ImageFileName",
]

# --- TAB 2 CAFE DEFAULT DATA ---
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


def render_front_rear_camera(facing="environment", key_suffix=0):
    html_code = f"""
    <div style="border: 1px solid #444; border-radius: 10px; padding: 10px; text-align: center; background: #111; color: #fff;">
        <video id="cam_video_{key_suffix}" autoplay playsinline style="width: 100%; max-height: 280px; border-radius: 8px; background: #000;"></video>
        <canvas id="cam_canvas_{key_suffix}" style="display:none;"></canvas>
        <div style="margin-top: 8px;">
            <button id="snap_btn_{key_suffix}" style="background:#2e7d32; color:white; border:none; padding:8px 16px; border-radius:6px; font-weight:bold; cursor:pointer;">
                📸 Capture Photo
            </button>
            <span id="snap_status_{key_suffix}" style="margin-left:10px; font-size:0.9em; color:#a5d6a7;"></span>
        </div>
    </div>
    <script>
    (function() {{
        const video = document.getElementById("cam_video_{key_suffix}");
        const canvas = document.getElementById("cam_canvas_{key_suffix}");
        const btn = document.getElementById("snap_btn_{key_suffix}");
        const status = document.getElementById("snap_status_{key_suffix}");
        window._latestCafePhotoDataUrl = null;

        navigator.mediaDevices.getUserMedia({{ video: {{ facingMode: "{facing}" }}, audio: false }})
            .then(stream => {{
                video.srcObject = stream;
            }})
            .catch(err => {{
                status.innerText = "Camera unavailable: " + err.message;
            }});

        btn.onclick = function() {{
            if (!video.videoWidth) return;
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            canvas.getContext("2d").drawImage(video, 0, 0);
            window._latestCafePhotoDataUrl = canvas.toDataURL("image/jpeg", 0.85);
            status.innerText = "✅ Photo captured! Click 'Read Captured Photo' below.";
        }};
    }})();
    </script>
    """
    components.html(html_code, height=355)
    if HAS_JS_EVAL:
        if st.button("📥 Read Captured Photo into Submission", key=f"read_js_cam_{key_suffix}"):
            data_url = streamlit_js_eval(
                js_expressions="window._latestCafePhotoDataUrl",
                key=f"eval_cam_{key_suffix}_{random.randint(1, 99999)}",
            )
            if data_url and isinstance(data_url, str) and data_url.startswith("data:image"):
                header, b64_str = data_url.split(",", 1)
                st.session_state.custom_cam_bytes = base64.b64decode(b64_str)
                st.success("Photo loaded and ready to submit!")
            else:
                st.warning("Tap 'Capture Photo' in the preview box first!")


def create_submission_zip(df, uploaded_images):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("cafe_game_data.csv", df.to_csv(index=False))
        for fname, fbytes in uploaded_images.items():
            zf.writestr(f"photos/{fname}", fbytes)
    buf.seek(0)
    return buf.getvalue()


def sync_stars_to_url():
    st.query_params["stars"] = str(st.session_state.stars)


def claim_stars_and_reset():
    claimed = st.session_state.UUID * 100
    st.session_state.stars += claimed
    sync_stars_to_url()
    st.session_state.pandas_data = []
    st.session_state.df = pd.DataFrame(columns=TAB1_COLUMNS)
    st.session_state.uploaded_images = {}
    st.session_state.UUID = 0
    st.session_state.cam_counter += 1
    st.session_state.custom_cam_bytes = None
    st.session_state.last_claim_msg = f"🎉 Claimed ⭐️{claimed} Stars and reset submission batch!"


def init_state():
    qp_stars = st.query_params.get("stars", None)
    if "stars" not in st.session_state:
        if qp_stars is not None:
            try:
                st.session_state.stars = int(qp_stars)
            except ValueError:
                st.session_state.stars = 400
        else:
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

    # Tab 1 exact data structures
    if "pandas_data" not in st.session_state:
        st.session_state.pandas_data = []
    if "df" not in st.session_state:
        st.session_state.df = pd.DataFrame(columns=TAB1_COLUMNS)
    if "UUID" not in st.session_state:
        st.session_state.UUID = 0
    if "uploaded_images" not in st.session_state:
        st.session_state.uploaded_images = {}
    if "cam_counter" not in st.session_state:
        st.session_state.cam_counter = 0
    if "custom_cam_bytes" not in st.session_state:
        st.session_state.custom_cam_bytes = None
    if "gps_lat" not in st.session_state:
        st.session_state.gps_lat = 34.6993
    if "gps_lon" not in st.session_state:
        st.session_state.gps_lon = -86.7483
    if "gps_acc" not in st.session_state:
        st.session_state.gps_acc = 10.0
    if "last_claim_msg" not in st.session_state:
        st.session_state.last_claim_msg = ""

    # Tab 2 Cooking Mini-Game States
    if "last_order_feedback" not in st.session_state:
        st.session_state.last_order_feedback = ""
    if "difficulty" not in st.session_state:
        st.session_state.difficulty = "Normal"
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
    sync_stars_to_url()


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
# TAB 1: EXACT DATA_EDITOR, UPLOADED_IMAGES, MAP & ZIP DOWNLOAD CLAIM
# ==========================================
with tab1:
    st.subheader("🌿 Submit Plant Sighting")
    if st.session_state.last_claim_msg:
        st.success(st.session_state.last_claim_msg)

    # --- GPS AUTOFILL ROW ---
    gps_c1, gps_c2, gps_c3, gps_c4 = st.columns([1.2, 1.2, 1.2, 1.0])
    with gps_c1:
        if HAS_JS_EVAL:
            if st.button("📍 Autofill GPS Coordinates", use_container_width=True):
                loc = get_geolocation()
                if loc and "coords" in loc:
                    st.session_state.gps_lat = float(loc["coords"]["latitude"])
                    st.session_state.gps_lon = float(loc["coords"]["longitude"])
                    st.session_state.gps_acc = float(loc["coords"].get("accuracy", 10.0))
                    st.success("Coordinates updated!")
                else:
                    st.warning("Allow location access in your browser, then click again.")
        else:
            st.info("Enter GPS coordinates below.")

    with gps_c2:
        lat_val = st.number_input(
            "Latitude_Decimal",
            value=float(st.session_state.gps_lat),
            format="%.6f",
            key="tab1_lat",
        )
        st.session_state.gps_lat = lat_val

    with gps_c3:
        lon_val = st.number_input(
            "Longitude_Decimal",
            value=float(st.session_state.gps_lon),
            format="%.6f",
            key="tab1_lon",
        )
        st.session_state.gps_lon = lon_val

    with gps_c4:
        acc_val = st.number_input(
            "CoordinateUncertaintyInMeters",
            value=float(st.session_state.gps_acc),
            min_value=0.0,
            format="%.1f",
            key="tab1_acc",
        )
        st.session_state.gps_acc = acc_val

    # --- SPECIES, STATUS, STATE & COUNTY ---
    row2_c1, row2_c2, row2_c3, row2_c4 = st.columns(4)
    with row2_c1:
        selected_common = st.selectbox("CommonName", list(PLANT_SPECIES.keys()))
        if selected_common == "Other / Custom":
            custom_common = st.text_input("Custom Common Name", placeholder="Enter plant name...")
            custom_sci = st.text_input("Custom Scientific Name", placeholder="Genus species")
            final_common = custom_common.strip()
            final_sci = custom_sci.strip() if custom_sci.strip() else "Species undetermined"
        else:
            final_common = selected_common
            final_sci = PLANT_SPECIES[selected_common]
            st.caption(f"ScientificName: *{final_sci}*")

    with row2_c2:
        status_choice = st.selectbox("OccurrenceStatus", ["Detected", "Undetected", "Treated"])

    with row2_c3:
        state_options = sorted(list(US_COUNTIES.keys()))
        al_idx = state_options.index("Alabama") if "Alabama" in state_options else 0
        chosen_state = st.selectbox("StateProvince", state_options, index=al_idx)

    with row2_c4:
        county_options = US_COUNTIES.get(chosen_state, ["Unknown"])
        madison_idx = county_options.index("Madison") if "Madison" in county_options else 0
        chosen_county = st.selectbox("County", county_options, index=madison_idx)

    # --- CAMERA INPUT (DEFAULT) OR UPLOAD ---
    cam_option = st.radio(
        "Photo Input Option",
        ["📷 Built-in Camera (Default)", "🔄 Front/Rear Camera Toggle", "📁 Upload Photo File"],
        horizontal=True,
    )

    cam_file = None
    if cam_option == "📷 Built-in Camera (Default)":
        cam_file = st.camera_input(
            "Capture Plant Photo",
            key=f"cam_widget_{st.session_state.cam_counter}",
        )
    elif cam_option == "🔄 Front/Rear Camera Toggle":
        lens_choice = st.radio("Camera Lens", ["environment", "user"], horizontal=True)
        render_front_rear_camera(facing=lens_choice, key_suffix=st.session_state.cam_counter)
    else:
        cam_file = st.file_uploader(
            "Choose Image File",
            type=["png", "jpg", "jpeg"],
            key=f"upload_widget_{st.session_state.cam_counter}",
        )

    is_valid_submission = bool(final_common)
    if st.button("🌿 Add Sighting to Batch", type="primary", disabled=not is_valid_submission):
        new_uuid = len(st.session_state.pandas_data) + 1
        photo_name = ""

        if cam_file is not None:
            raw_bytes = cam_file.getvalue()
            ext = "jpg" if "jpeg" in (cam_file.type or "jpeg") else "png"
            photo_name = f"sighting_{new_uuid}_{final_common.replace(' ', '_')}.{ext}"
            st.session_state.uploaded_images[photo_name] = raw_bytes
        elif st.session_state.custom_cam_bytes is not None:
            photo_name = f"sighting_{new_uuid}_{final_common.replace(' ', '_')}.jpg"
            st.session_state.uploaded_images[photo_name] = st.session_state.custom_cam_bytes

        new_entry = {
            "UUID": new_uuid,
            "CommonName": final_common,
            "ScientificName": final_sci,
            "OccurrenceStatus": status_choice,
            "ObservationDate": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "StateProvince": chosen_state,
            "County": chosen_county,
            "Latitude_Decimal": round(float(st.session_state.gps_lat), 6),
            "Longitude_Decimal": round(float(st.session_state.gps_lon), 6),
            "CoordinateUncertaintyInMeters": round(float(st.session_state.gps_acc), 1),
            "ImageFileName": photo_name,
        }

        st.session_state.pandas_data.append(new_entry)
        st.session_state.UUID = len(st.session_state.pandas_data)
        st.session_state.df = pd.DataFrame(st.session_state.pandas_data, columns=TAB1_COLUMNS)
        st.session_state.last_claim_msg = ""

        # Auto-clear captured photo widget after submission
        st.session_state.cam_counter += 1
        st.session_state.custom_cam_bytes = None
        st.rerun()

    st.divider()

    # --- EXACT USER-SPECIFIED TABLE, PHOTO GALLERY, MAP, CSV PREVIEW & ZIP CLAIM BUTTON ---
    if not st.session_state.df.empty:
        col_names = list(st.session_state.df.columns)
        st.session_state.df = st.data_editor(
            st.session_state.df, num_rows="delete", disabled=col_names
        )

        if (
            st.session_state.df.to_dict(orient="records")
            != st.session_state.pandas_data
        ):
            st.session_state.pandas_data = st.session_state.df.to_dict(
                orient="records"
            )
            st.session_state.UUID = len(st.session_state.pandas_data)
            active_files = {
                row["ImageFileName"]
                for row in st.session_state.pandas_data
                if row.get("ImageFileName")
            }
            st.session_state.uploaded_images = {
                k: v
                for k, v in st.session_state.uploaded_images.items()
                if k in active_files
            }
            st.rerun()

        if st.session_state.uploaded_images:
            st.subheader("🖼️ Captured Plant Photos")
            img_cols = st.columns(3)
            for idx, (fname, fbytes) in enumerate(
                st.session_state.uploaded_images.items()
            ):
                img_cols[idx % 3].image(fbytes, caption=fname, use_container_width=True)

        st.subheader("🗺️ Plots of Coordinates")
        try:
            st.map(
                st.session_state.df,
                latitude="Latitude_Decimal",
                longitude="Longitude_Decimal",
                size="CoordinateUncertaintyInMeters",
            )
        except st.errors.StreamlitAPIException:
            st.error("Invalid Coordinates")

        with st.expander("📄 Preview Raw CSV (`cafe_game_data.csv`)", expanded=False):
            st.code(st.session_state.df.to_csv(index=False), language="csv")

    zip_bytes = (
        create_submission_zip(st.session_state.df, st.session_state.uploaded_images)
        if st.session_state.df is not None and not st.session_state.df.empty
        else b""
    )

    st.download_button(
        label=f"📦 Download ZIP (CSV + Photos) & Claim ⭐️{st.session_state.UUID * 100}",
        data=zip_bytes,
        file_name="cafe_game_submissions.zip",
        mime="application/zip",
        type="primary",
        use_container_width=True,
        disabled=st.session_state.UUID == 0,
        on_click=claim_stars_and_reset,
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
            sync_stars_to_url()
            st.session_state.last_order_feedback = f"🎉 Upgraded to **Stage {st.session_state.stage}** (+5 🏆 Prestige)!"
            st.rerun()

    with menu_col:
        st.markdown("### 📋 Menu Pricing & New Creations")
        st.caption("Test prices and watch customer reactions—no hidden targets or sales counters shown!")

        for idx, item in enumerate(st.session_state.menu):
            m_col1, m_col2, m_col3 = st.columns([3, 2, 1])
            ing_text = ", ".join([f"{q}x {k}" for k, q in item["ingredients"].items()])
            with m_col1:
                st.markdown(f"**{item['name']}**  
_{ing_text}_")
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
                    sync_stars_to_url()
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
                        sync_stars_to_url()
                        st.session_state.last_order_feedback = (
                            f"🏢 Acquired **{cpu['name']}**! (+10 🏆 Prestige & daily Star dividends)"
                        )
                        st.rerun()
                    else:
                        st.warning(f"Need {buyout_cost:,} ⭐!")