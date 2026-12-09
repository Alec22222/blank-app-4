import base64
import datetime
import io
import json
import urllib.request
import zipfile

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_js_eval import get_geolocation, streamlit_js_eval

from us_counties import US_COUNTIES

# ==============================================================================
# 1. APP CONFIGURATION & STYLING
# ==============================================================================

st.set_page_config(page_title="Cafe Game", page_icon="🕹", layout="centered")

# Hide invisible zero-height component iframes created by streamlit_js_eval
st.markdown(
    """
    <style>
    iframe[height="0"] {
        display: none !important;
        height: 0px !important;
        width: 0px !important;
        border: none !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

US_STATES = sorted(list(US_COUNTIES.keys()))

PLANT_SPECIES = {
    "Chinese privet": "Ligustrum sinense",
    "Japanese honeysuckle": "Lonicera japonica",
    "English Ivy": "Hedera helix",
    "Sacred bamboo": "Nandina domestica",
    "Mimosa tree": "Albizia julibrissin",
    "Tree of heaven": "Ailanthus altissima",
    "Princess Tree": "Paulownia tomentosa",
    "Bradford Pear": "Pyrus calleryana",
    "Multiflora rose": "Rosa multiflora",
    "leatherleaf mahonia": "Mahonia bealei",
}

OWNERSHIP_OPTIONS = [
    "Unknown",
    "Herbarium/Literature/Museum",
    "Federal Agency",
    "State Agency",
    "County Government",
    "Joint Federal/State/County",
    "City Government",
    "Tribal Government",
    "Municipality",
    "University",
    "Non-profit",
    "Not-for-profit",
    "Private Group",
    "Regulating Authority",
    "Special Interest Group",
    "Individual Growers/Crop Consultants/Other Professional",
    "General Public",
]

# ==============================================================================
# 2. HELPER FUNCTIONS
# ==============================================================================

@st.cache_data(show_spinner=False)
def lookup_state_and_county(lat: float, lon: float):
    url = (
        f"https://nominatim.openstreetmap.org/reverse?format=json"
        f"&lat={lat}&lon={lon}&zoom=10&addressdetails=1"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CafeGamePlantMapper/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            address = data.get("address", {})
            state = address.get("state", "")
            raw_county = (
                address.get("county")
                or address.get("parish")
                or address.get("borough")
                or address.get("city")
                or ""
            )
            for suffix in [" County", " Parish", " Borough", " Census Area", " Municipality"]:
                if raw_county.endswith(suffix):
                    raw_county = raw_county[: -len(suffix)]
                    break
            return state, raw_county.strip()
    except Exception:
        return "", ""

def match_county_in_state(state: str, detected_county: str) -> str:
    counties = US_COUNTIES.get(state, [])
    if not counties:
        return ""
    if not detected_county:
        return counties[0]
    target = detected_county.strip().lower()
    for c in counties:
        if c.lower() == target:
            return c
    for c in counties:
        if target in c.lower() or c.lower() in target:
            return c
    return counties[0]

def create_submission_zip(df: pd.DataFrame, images_dict: dict) -> bytes:
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        zf.writestr("cafe_game_data.csv", csv_bytes)
        for filename, img_bytes in images_dict.items():
            zf.writestr(f"images/{filename}", img_bytes)
    zip_buffer.seek(0)
    return zip_buffer.getvalue()

def render_live_camera_viewfinder(facing_mode: str):
    camera_html = f"""
    <div style="font-family: sans-serif; border: 1px solid #ddd; border-radius: 8px; padding: 10px; background: #111;">
        <video id="cam-video" autoplay playsinline style="width: 100%; max-height: 280px; border-radius: 6px; background: #000; display: block;"></video>
        <div id="cam-msg" style="font-size: 12px; color: #ccc; margin-top: 6px;">Active lens: {facing_mode}</div>
    </div>
    <script>
    (async function() {{
        const video = document.getElementById('cam-video');
        const msg = document.getElementById('cam-msg');
        try {{
            const stream = await navigator.mediaDevices.getUserMedia({{
                video: {{ facingMode: "{facing_mode}" }},
                audio: false
            }});
            video.srcObject = stream;
        }} catch (e) {{
            msg.style.color = "#ff6b6b";
            msg.textContent = "Preview unavailable: " + e.message;
        }}
    }})();
    </script>
    """
    components.html(camera_html, height=325)

def capture_frame_from_camera(facing_mode: str, req_id: int):
    js_code = f"""
    new Promise(async (resolve) => {{
        try {{
            const stream = await navigator.mediaDevices.getUserMedia({{
                video: {{ facingMode: "{facing_mode}" }},
                audio: false
            }});
            const video = document.createElement('video');
            video.setAttribute('playsinline', '');
            video.muted = true;
            video.srcObject = stream;

            await new Promise((res) => {{
                video.onloadedmetadata = () => res();
            }});
            await video.play();
            await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

            const canvas = document.createElement('canvas');
            canvas.width = video.videoWidth || 640;
            canvas.height = video.videoHeight || 480;
            canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
            const dataUrl = canvas.toDataURL('image/jpeg', 0.85);

            stream.getTracks().forEach(t => t.stop());
            resolve({{ status: "ok", dataUrl: dataUrl }});
        }} catch (err) {{
            resolve({{ status: "error", message: err.message || String(err) }});
        }}
    }})
    """
    return streamlit_js_eval(js_expressions=js_code, key=f"cam_snap_{req_id}")

# ==============================================================================
# 3. SESSION STATE INITIALIZATION & CALLBACKS
# ==============================================================================

if "UUID" not in st.session_state:
    st.session_state.UUID = 0
if "pandas_data" not in st.session_state:
    st.session_state.pandas_data = []
if "df" not in st.session_state:
    st.session_state.df = None
if "stars" not in st.session_state:
    st.session_state.stars = 0
if "uploaded_images" not in st.session_state:
    st.session_state.uploaded_images = {}

# GPS & Camera state
if "gps_req_count" not in st.session_state:
    st.session_state.gps_req_count = 0
if "gps_banner" not in st.session_state:
    st.session_state.gps_banner = ""
if "photo_widget_nonce" not in st.session_state:
    st.session_state.photo_widget_nonce = 0
if "capture_cam_active" not in st.session_state:
    st.session_state.capture_cam_active = False
if "capture_cam_count" not in st.session_state:
    st.session_state.capture_cam_count = 0
if "custom_cam_bytes" not in st.session_state:
    st.session_state.custom_cam_bytes = None

# Form input keys
if "reporter_input" not in st.session_state:
    st.session_state.reporter_input = ""
if "state_input" not in st.session_state:
    st.session_state.state_input = "Alabama"
if "county_input" not in st.session_state:
    st.session_state.county_input = US_COUNTIES["Alabama"][0]
if "lat_input" not in st.session_state:
    st.session_state.lat_input = 0.0
if "lon_input" not in st.session_state:
    st.session_state.lon_input = 0.0
if "acc_input" not in st.session_state:
    st.session_state.acc_input = 5

def on_state_change():
    selected_state = st.session_state.state_input
    counties = US_COUNTIES.get(selected_state, [])
    st.session_state.county_input = counties[0] if counties else ""

def claim_stars_and_reset():
    earned = st.session_state.UUID * 100
    st.session_state.stars += earned
    st.toast(f"You have been given ⭐️{earned} stars!", duration="long")
    st.session_state.pandas_data = []
    st.session_state.uploaded_images = {}
    st.session_state.df = None
    st.session_state.UUID = 0

# ==============================================================================
# 4. TABS LAYOUT
# ==============================================================================

tab1, tab2 = st.tabs(["⭐️ Get More Stars", "🕹 Play Cafe Game"])

with tab1:
    st.title("🕹 Cafe Game")

    top_left, top_right = st.columns([3, 1])
    with top_left:
        st.markdown(
            """Take a plant photo and prepare your observation for 
            [Bugwood.org](https://bugwood.org) & [EDDMapS](https://eddmaps.org) — 
            and :rainbow[earn stars to upgrade your cafe!]"""
        )
    with top_right:
        st.metric("Your Stars", f"⭐️ {st.session_state.stars}")

    with st.expander("ℹ️ How to Use", expanded=False):
        st.markdown(
            """
            1. **Auto-Fill GPS** (or enter your State, County, and Coordinates).
            2. **Take or Upload a Photo** of the plant.
            3. **Fill in Observation Details** and click **Submit Observation** to earn **⭐️100** per record.
            4. **Download your ZIP** (`cafe_game_data.csv` + photos) to claim your stars, then switch to **Play Cafe Game**!
            """
        )

    st.subheader("☕ Current Cafe State")
    if st.session_state.stars < 500:
        st.image("images/cafe_bad.jpg", use_container_width=True)
    elif st.session_state.stars < 1000:
        st.image("images/cafe_basic.jpg", use_container_width=True)
    elif st.session_state.stars < 1500:
        st.image("images/cafe_cozy.jpg", use_container_width=True)
    elif st.session_state.stars < 2000:
        st.image("images/cafe_great.jpg", use_container_width=True)
    else:
        st.image("images/cafe_best.jpg", use_container_width=True)

    st.divider()

    # ==========================================================================
    # 5. ADD NEW SUBMISSION (GROUPED CARDS & 2-COLUMN LAYOUT)
    # ==========================================================================

    st.header("➕ Add a Submission for ⭐️100")

    # --- CARD 1: LOCATION & GPS ---
    with st.container(border=True):
        st.subheader("1. Location & GPS")

        if st.button("📍 Auto-Fill GPS, State & County", use_container_width=True):
            st.session_state.gps_req_count += 1

        if st.session_state.gps_req_count > 0:
            loc = get_geolocation(
                component_key=f"cafe_gps_{st.session_state.gps_req_count}"
            )
            if loc and isinstance(loc, dict) and "coords" in loc:
                parsed_lat = round(float(loc["coords"]["latitude"]), 6)
                parsed_lon = round(float(loc["coords"]["longitude"]), 6)
                parsed_acc = min(
                    13, max(1, round(float(loc["coords"].get("accuracy", 5))))
                )

                detected_state, detected_county = lookup_state_and_county(
                    parsed_lat, parsed_lon
                )

                st.session_state.lat_input = parsed_lat
                st.session_state.lon_input = parsed_lon
                st.session_state.acc_input = parsed_acc

                if detected_state in US_STATES:
                    st.session_state.state_input = detected_state
                    st.session_state.county_input = match_county_in_state(
                        detected_state, detected_county
                    )

                loc_label = (
                    f"{st.session_state.county_input}, {st.session_state.state_input}"
                )
                st.session_state.gps_banner = (
                    f"GPS locked: ({parsed_lat:.6f}, {parsed_lon:.6f}) | "
                    f"Accuracy: ~{parsed_acc}m | {loc_label}"
                )
                st.session_state.gps_req_count = 0
                st.rerun()

        if st.session_state.gps_banner:
            st.success(st.session_state.gps_banner)

        loc_col1, loc_col2 = st.columns(2)
        with loc_col1:
            State = st.selectbox(
                "State *",
                US_STATES,
                key="state_input",
                on_change=on_state_change,
            )
        with loc_col2:
            available_counties = US_COUNTIES.get(State, [])
            if (
                st.session_state.county_input not in available_counties
                and available_counties
            ):
                st.session_state.county_input = available_counties[0]
            County = st.selectbox(
                "County *",
                available_counties,
                key="county_input",
            )

        coord_col1, coord_col2, coord_col3 = st.columns(3)
        with coord_col1:
            Latitude_Decimal = st.number_input(
                "Latitude *",
                format="%.6f",
                step=0.000001,
                key="lat_input",
            )
        with coord_col2:
            Longitude_Decimal = st.number_input(
                "Longitude *",
                format="%.6f",
                step=0.000001,
                key="lon_input",
            )
        with coord_col3:
            CoordinateUncertaintyInMeters = st.selectbox(
                "Uncertainty (m)",
                list(range(1, 14)),
                key="acc_input",
            )

    # --- CARD 2: PLANT PHOTO ---
    with st.container(border=True):
        st.subheader("2. Plant Photo *")

        photo_mode = st.radio(
            "Photo Source",
            [
                "Standard Streamlit Camera",
                "Front / Rear Camera Toggle",
                "Upload an Image File",
            ],
            horizontal=True,
        )

        nonce = st.session_state.photo_widget_nonce
        captured_bytes = None
        captured_ext = "jpg"

        if photo_mode == "Standard Streamlit Camera":
            cam_file = st.camera_input(
                "Take a picture of the plant",
                key=f"std_cam_{nonce}",
            )
            if cam_file is not None:
                captured_bytes = cam_file.getvalue()

        elif photo_mode == "Front / Rear Camera Toggle":
            lens_choice = st.radio(
                "Select Lens",
                ["Rear Camera (Environment)", "Front Camera (Selfie)"],
                horizontal=True,
            )
            facing = "environment" if "Rear" in lens_choice else "user"

            if not st.session_state.capture_cam_active:
                render_live_camera_viewfinder(facing)

            btn_c1, btn_c2 = st.columns(2)
            with btn_c1:
                if st.button("📸 Capture Photo Now", use_container_width=True):
                    st.session_state.capture_cam_count += 1
                    st.session_state.capture_cam_active = True
                    st.rerun()
            with btn_c2:
                if st.session_state.custom_cam_bytes is not None:
                    if st.button("🔄 Retake Photo", use_container_width=True):
                        st.session_state.custom_cam_bytes = None
                        st.session_state.capture_cam_active = False
                        st.rerun()

            if st.session_state.capture_cam_active:
                snap_res = capture_frame_from_camera(
                    facing, st.session_state.capture_cam_count
                )
                if isinstance(snap_res, dict):
                    if snap_res.get("status") == "ok" and snap_res.get("dataUrl"):
                        header, b64data = snap_res["dataUrl"].split(",", 1)
                        st.session_state.custom_cam_bytes = base64.b64decode(b64data)
                        st.session_state.capture_cam_active = False
                        st.rerun()
                    elif snap_res.get("status") == "error":
                        st.error(f"Camera capture failed: {snap_res.get('message')}")
                        st.session_state.capture_cam_active = False

            if st.session_state.custom_cam_bytes is not None:
                st.image(
                    st.session_state.custom_cam_bytes,
                    caption="Captured Photo Ready",
                    use_container_width=True,
                )
                captured_bytes = st.session_state.custom_cam_bytes

        else:
            up_file = st.file_uploader(
                "Upload a plant photo",
                type=["jpg", "jpeg", "png"],
                key=f"file_up_{nonce}",
            )
            if up_file is not None:
                captured_bytes = up_file.getvalue()
                if "." in up_file.name:
                    captured_ext = up_file.name.split(".")[-1].lower()

    # --- CARD 3: OBSERVATION DETAILS ---
    with st.container(border=True):
        st.subheader("3. Observation Details")

        det_col1, det_col2 = st.columns(2)
        with det_col1:
            Reporter = st.text_input(
                "Reporter Name *",
                placeholder="Enter your name",
                key="reporter_input",
            )
        with det_col2:
            ReportOwnershipID = st.selectbox(
                "Report Ownership ID",
                OWNERSHIP_OPTIONS,
            )

        plant_col1, plant_col2 = st.columns(2)
        with plant_col1:
            CommonName = st.selectbox(
                "Plant Common Name *",
                list(PLANT_SPECIES.keys()),
            )
            ScientificName = PLANT_SPECIES[CommonName]
            st.caption(f"Scientific Name: *{ScientificName}*")
        with plant_col2:
            OccurrenceStatus = st.radio(
                "Occurrence Status *",
                ["Detected", "Undetected"],
                horizontal=True,
            )

    # --- REQUIRED FIELD VALIDATION & SUBMIT ---
    missing_fields = []
    if not Reporter.strip():
        missing_fields.append("Reporter Name")
    if not State:
        missing_fields.append("State")
    if not County:
        missing_fields.append("County")
    if Latitude_Decimal == 0.0 and Longitude_Decimal == 0.0:
        missing_fields.append("Latitude & Longitude")
    if captured_bytes is None:
        missing_fields.append("Plant Photo")

    if missing_fields:
        st.caption(f"Required to submit: {', '.join(missing_fields)}")

    submitted = st.button(
        "✅ Submit Observation (+⭐️100)",
        type="primary",
        use_container_width=True,
        disabled=len(missing_fields) > 0,
    )

    if submitted:
        ObservationDate = datetime.datetime.now().strftime("%m/%d/%Y")
        st.session_state.UUID += 1

        img_filename = (
            f"UUID_{st.session_state.UUID}_{CommonName.replace(' ', '_')}.{captured_ext}"
        )
        st.session_state.uploaded_images[img_filename] = captured_bytes

        new_row = {
            "UUID": st.session_state.UUID,
            "Reporter": Reporter.strip(),
            "ReportOwnershipID": ReportOwnershipID,
            "ScientificName": ScientificName,
            "CommonName": CommonName,
            "RecordBasis": "Still Image",
            "OccurrenceStatus": OccurrenceStatus,
            "ManagementStatus": "None",
            "ObservationDate": ObservationDate,
            "Country": "USA",
            "State": State,
            "County": County,
            "Latitude_Decimal": Latitude_Decimal,
            "Longitude_Decimal": Longitude_Decimal,
            "NADatum": "WGS84",
            "CoordinateUncertaintyInMeters": CoordinateUncertaintyInMeters,
            "ImageFileName": img_filename,
        }

        st.session_state.pandas_data.append(new_row)

        # Auto-clear captured photo state so the next entry starts fresh
        st.session_state.photo_widget_nonce += 1
        st.session_state.custom_cam_bytes = None
        st.session_state.capture_cam_active = False

        st.toast(f"Added {CommonName} (#{st.session_state.UUID})!", icon="🌿")
        st.rerun()

    # ==========================================================================
    # 6. DATA TABLE, GALLERY, MAP & ZIP EXPORT
    # ==========================================================================

    if st.session_state.pandas_data:
        st.divider()
        st.header("📋 Recorded Observations")

        col_names = list(st.session_state.pandas_data[0].keys())
        st.session_state.df = pd.DataFrame(st.session_state.pandas_data)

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

with tab2:
    st.title("🕹 Cafe Game")
    st.metric("Available Stars", f"⭐️ {st.session_state.stars}")
    st.subheader("Cafe State")
    if st.session_state.stars < 500:
        st.image("images/cafe_bad.jpg", use_container_width=True)
    elif st.session_state.stars < 1000:
        st.image("images/cafe_basic.jpg", use_container_width=True)
    elif st.session_state.stars < 1500:
        st.image("images/cafe_cozy.jpg", use_container_width=True)
    elif st.session_state.stars < 2000:
        st.image("images/cafe_great.jpg", use_container_width=True)
    else:
        st.image("images/cafe_best.jpg", use_container_width=True)