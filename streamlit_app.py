import base64
import datetime
import io
import json
import os
import shutil
import urllib.request
import zipfile

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

# ==============================================================================
# 1. APP CONFIGURATION & CONSTANTS
# ==============================================================================

st.set_page_config(page_title="Cafe Game", page_icon="🕹")

TEMP_DIR = "temp_uploads"
BACKUP_JSON = os.path.join(TEMP_DIR, "session_backup.json")
os.makedirs(TEMP_DIR, exist_ok=True)

US_STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
    "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
    "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana",
    "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota",
    "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
    "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
    "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming",
]

# ==============================================================================
# 2. DISK BACKUP & HELPER FUNCTIONS
# ==============================================================================

def save_session_backup(rows: list, stars: int):
    os.makedirs(TEMP_DIR, exist_ok=True)
    payload = {"pandas_data": rows, "stars": stars}
    with open(BACKUP_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

def load_session_backup():
    if os.path.exists(BACKUP_JSON):
        try:
            with open(BACKUP_JSON, "r", encoding="utf-8") as f:
                payload = json.load(f)
            rows = payload.get("pandas_data", [])
            stars = int(payload.get("stars", 0))
            return rows, stars
        except Exception:
            return [], 0
    return [], 0

def clear_temp_storage():
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    os.makedirs(TEMP_DIR, exist_ok=True)

def save_image_to_disk(filename: str, img_bytes: bytes):
    os.makedirs(TEMP_DIR, exist_ok=True)
    path = os.path.join(TEMP_DIR, filename)
    with open(path, "wb") as f:
        f.write(img_bytes)

def load_images_from_disk(rows: list) -> dict:
    images = {}
    for row in rows:
        fname = row.get("ImageFileName", "")
        if fname:
            path = os.path.join(TEMP_DIR, fname)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    images[fname] = f.read()
    return images

@st.cache_data(show_spinner=False)
def lookup_state_and_county(lat: float, lon: float):
    url = (
        f"https://nominatim.openstreetmap.org/reverse?format=json&"
        f"lat={lat}&lon={lon}&zoom=10&addressdetails=1"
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

def create_submission_zip(df: pd.DataFrame, images_dict: dict) -> bytes:
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        zf.writestr("cafe_game_data.csv", csv_bytes)
        for filename, img_bytes in images_dict.items():
            zf.writestr(f"images/{filename}", img_bytes)
    zip_buffer.seek(0)
    return zip_buffer.getvalue()

def render_gps_autofill_widget():
    gps_html = """
    <div style="font-family: sans-serif; margin-bottom: 6px;">
        <button id="get-gps-btn" type="button" style="
            background-color: #1f77b4;
            color: white;
            border: none;
            padding: 12px 16px;
            border-radius: 6px;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            width: 100%;
            touch-action: manipulation;
        ">📍 Auto-Fill GPS, State & County</button>
        <div id="gps-status" style="margin-top: 6px; font-size: 13px; color: #555; line-height: 1.4;"></div>
    </div>

    <script>
    const btn = document.getElementById('get-gps-btn');
    const status = document.getElementById('gps-status');

    function sendCoordsToStreamlit(lat, lon, acc) {
        status.style.color = '#2ca02c';
        status.textContent = `Got (${lat}, ${lon}). Filling inputs...`;

        try {
            const targetWindow = window.parent || window;
            const url = new URL(targetWindow.location.href);
            url.searchParams.set('lat', lat);
            url.searchParams.set('lon', lon);
            url.searchParams.set('acc', acc);
            url.searchParams.set('gps_sync', '1');
            targetWindow.history.replaceState({}, '', url.toString());
            targetWindow.location.reload();
        } catch (err) {
            const fallbackUrl = new URL(window.location.href);
            fallbackUrl.searchParams.set('lat', lat);
            fallbackUrl.searchParams.set('lon', lon);
            fallbackUrl.searchParams.set('acc', acc);
            fallbackUrl.searchParams.set('gps_sync', '1');
            window.location.href = fallbackUrl.toString();
        }
    }

    function requestLocation(highAccuracy) {
        navigator.geolocation.getCurrentPosition(
            (pos) => {
                const lat = pos.coords.latitude.toFixed(6);
                const lon = pos.coords.longitude.toFixed(6);
                const acc = Math.min(13, Math.max(1, Math.round(pos.coords.accuracy || 5)));
                sendCoordsToStreamlit(lat, lon, acc);
            },
            (err) => {
                // Retry once with standard accuracy if high-accuracy GPS times out or fails on mobile
                if (highAccuracy && (err.code === 2 || err.code === 3)) {
                    status.style.color = '#555';
                    status.textContent = 'High-accuracy GPS slow, retrying with network location...';
                    requestLocation(false);
                    return;
                }

                status.style.color = '#d9534f';
                if (!window.isSecureContext) {
                    status.innerHTML = 'GPS requires an <b>HTTPS</b> connection on mobile browsers. Open this app via an HTTPS URL or enter coordinates manually.';
                } else if (err.code === 1) {
                    status.innerHTML =
                        '<b>Location permission denied on mobile.</b><br>' +
                        '1. Ensure you are viewing the app directly (not inside an embedded preview frame).<br>' +
                        '2. Enable Location Services in your phone Settings and allow Location for this site in your browser address bar (lock/tune icon -> Permissions -> Location -> Allow).';
                } else {
                    status.textContent = `GPS unavailable (${err.message}). Try stepping near a window or enter coordinates manually.`;
                }
            },
            {
                enableHighAccuracy: highAccuracy,
                timeout: highAccuracy ? 10000 : 12000,
                maximumAge: 30000
            }
        );
    }

    btn.addEventListener('click', () => {
        if (!navigator.geolocation) {
            status.style.color = '#d9534f';
            status.textContent = 'Geolocation is not supported by your browser.';
            return;
        }
        status.style.color = '#555';
        status.textContent = 'Requesting device GPS permission...';
        requestLocation(true);
    });
    </script>
    """
    components.html(gps_html, height=130)

def render_front_rear_camera(facing_mode: str):
    camera_html = f"""
    <div style="font-family: sans-serif; border: 1px solid #ddd; border-radius: 8px; padding: 10px; background: #fafafa;">
        <video id="cam-video" autoplay playsinline style="width: 100%; max-height: 300px; border-radius: 6px; background: #000; display: block;"></video>
        <canvas id="cam-canvas" style="display: none;"></canvas>
        <div style="display: flex; gap: 8px; margin-top: 8px;">
            <button id="start-btn" type="button" style="flex:1; padding: 8px; border-radius: 5px; border: 1px solid #ccc; cursor: pointer;">Start Camera</button>
            <button id="snap-btn" type="button" style="flex:1; padding: 8px; border-radius: 5px; border: none; background: #ff4b4b; color: white; font-weight: 600; cursor: pointer;">Capture Photo</button>
            <button id="stop-btn" type="button" style="flex:1; padding: 8px; border-radius: 5px; border: 1px solid #ccc; cursor: pointer;">Stop</button>
        </div>
        <div id="cam-msg" style="font-size: 12px; color: #555; margin-top: 6px;">Camera ready ({facing_mode}). Click Start Camera if preview is blank.</div>
        <img id="snap-preview" style="display:none; width: 100%; max-height: 220px; object-fit: contain; margin-top: 8px; border-radius: 6px; border: 2px solid #2ca02c;" />
    </div>

    <script>
    const video = document.getElementById('cam-video');
    const canvas = document.getElementById('cam-canvas');
    const msg = document.getElementById('cam-msg');
    const preview = document.getElementById('snap-preview');
    let stream = null;

    async function startCam() {{
        if (stream) {{
            stream.getTracks().forEach(t => t.stop());
        }}
        try {{
            stream = await navigator.mediaDevices.getUserMedia({{
                video: {{ facingMode: "{facing_mode}" }},
                audio: false
            }});
            video.srcObject = stream;
            msg.textContent = "Live preview active (" + "{facing_mode}" + ").";
        }} catch (e) {{
            msg.style.color = "#d9534f";
            msg.textContent = "Camera error: " + e.message;
        }}
    }}

    document.getElementById('start-btn').addEventListener('click', startCam);

    document.getElementById('stop-btn').addEventListener('click', () => {{
        if (stream) {{
            stream.getTracks().forEach(t => t.stop());
            video.srcObject = null;
            msg.textContent = "Camera stopped.";
        }}
    }});

    document.getElementById('snap-btn').addEventListener('click', () => {{
        if (!video.videoWidth) {{
            msg.style.color = "#d9534f";
            msg.textContent = "Start the camera first before capturing.";
            return;
        }}
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        canvas.getContext('2d').drawImage(video, 0, 0);
        const dataUrl = canvas.toDataURL('image/jpeg', 0.85);
        preview.src = dataUrl;
        preview.style.display = 'block';
        msg.style.color = "#2ca02c";
        msg.textContent = "Photo captured! Save image or use Standard Camera for automatic attachment.";
    }});

    startCam();
    </script>
    """
    components.html(camera_html, height=440)

# ==============================================================================
# 3. SESSION STATE INITIALIZATION & GPS QUERY PARAM SYNC
# ==============================================================================

is_gps_reload = (
    st.query_params.get("gps_sync") == "1"
    or ("lat" in st.query_params and "lon" in st.query_params)
)

# Fresh app launch: clear leftover disk backup so stars and table start cleanly at 0
if "initialized" not in st.session_state:
    if is_gps_reload:
        restored_rows, restored_stars = load_session_backup()
        st.session_state.pandas_data = restored_rows
        st.session_state.UUID = len(restored_rows)
        st.session_state.stars = restored_stars
        st.session_state.uploaded_images = load_images_from_disk(restored_rows)
    else:
        clear_temp_storage()
        st.session_state.pandas_data = []
        st.session_state.UUID = 0
        st.session_state.stars = 0
        st.session_state.uploaded_images = {}
    st.session_state.initialized = True

if "do_not_do" not in st.session_state:
    st.session_state.do_not_do = False
if "Data_for_map" not in st.session_state:
    st.session_state.Data_for_map = []
if "df" not in st.session_state:
    st.session_state.df = None
if "gps_banner" not in st.session_state:
    st.session_state.gps_banner = ""

# Widget-bound session state keys
if "state_input" not in st.session_state:
    st.session_state.state_input = "Alabama"
if "county_input" not in st.session_state:
    st.session_state.county_input = ""
if "lat_input" not in st.session_state:
    st.session_state.lat_input = 0.0
if "lon_input" not in st.session_state:
    st.session_state.lon_input = 0.0
if "acc_input" not in st.session_state:
    st.session_state.acc_input = 5

# Process incoming GPS query parameters and write directly to widget keys
if "lat" in st.query_params and "lon" in st.query_params:
    try:
        parsed_lat = float(st.query_params["lat"])
        parsed_lon = float(st.query_params["lon"])
        parsed_acc = int(float(st.query_params.get("acc", 5)))
        parsed_acc = min(13, max(1, parsed_acc))

        detected_state, detected_county = lookup_state_and_county(
            parsed_lat, parsed_lon
        )

        st.session_state.lat_input = parsed_lat
        st.session_state.lon_input = parsed_lon
        st.session_state.acc_input = parsed_acc

        if detected_state in US_STATES:
            st.session_state.state_input = detected_state
        if detected_county:
            st.session_state.county_input = detected_county

        loc_label = f"{detected_county}, {detected_state}".strip(", ")
        st.session_state.gps_banner = (
            f"GPS locked: ({parsed_lat:.6f}, {parsed_lon:.6f}) | "
            f"Accuracy: ~{parsed_acc}m"
            + (f" | Location: {loc_label}" if loc_label else "")
        )
        st.query_params.clear()
    except (ValueError, TypeError):
        st.query_params.clear()

def claim_stars_and_reset():
    earned = st.session_state.UUID * 100
    st.session_state.stars += earned
    st.toast(f"you have been givein ⭐️{earned} stars", duration="long")
    st.session_state.pandas_data = []
    st.session_state.Data_for_map = []
    st.session_state.uploaded_images = {}
    st.session_state.df = None
    st.session_state.UUID = 0
    clear_temp_storage()
    save_session_backup([], st.session_state.stars)

# ==============================================================================
# 4. TABS LAYOUT
# ==============================================================================

tab1, tab2 = st.tabs(["Git more stars", "Play Cafe Game"])

with tab1:
    st.title("🕹 Cafe Game")
    cl1, cl2, cl3, cl4 = st.columns(4)

    st.markdown(
        """ This app will take a picture and uplod it to 
    [bugwood.org](https://bugwood.org) through [Edd Maps](https://eddmaps.org). 
    Edd maps is doing what this app is doing but Edd maps is not fun so we are 
    going to gamify it and :rainbow[make it fun!] """
    )

    cl1.info(f"⭐️{st.session_state.stars}")

    st.header("how to use")
    st.markdown(
        """go to add a Submission for ⭐️100. enter the promts and continue 
    do not worry all this data is chacked by hand. to play the game shwich the tab to 'Play Cafe Game' """
    )

    st.header("cafe state")
    if st.session_state.stars < 500:
        st.image("images/cafe_bad.jpg")
    elif st.session_state.stars < 1000:
        st.image("images/cafe_basic.jpg")
    elif st.session_state.stars < 1500:
        st.image("images/cafe_cozy.jpg")
    elif st.session_state.stars < 2000:
        st.image("images/cafe_great.jpg")
    else:
        st.image("images/cafe_best.jpg")

    # ==========================================================================
    # 5. ADD NEW SUBMISSION (GPS, CAMERA & FORM)
    # ==========================================================================

    st.header("add a Submission for ⭐️100")

    if st.session_state.gps_banner:
        st.success(st.session_state.gps_banner)

    render_gps_autofill_widget()

    c1, c2, c3 = st.columns(3)
    c1.metric("Detected Latitude", f"{st.session_state.lat_input:.6f}")
    c2.metric("Detected Longitude", f"{st.session_state.lon_input:.6f}")
    c3.metric("Uncertainty (m)", f"{st.session_state.acc_input} m")

    photo_mode = st.radio(
        "Choose photo input method",
        [
            "Standard Streamlit Camera",
            "Front / Rear Camera Toggle",
            "Upload an Image File",
        ],
        horizontal=True,
    )

    captured_photo = None
    if photo_mode == "Standard Streamlit Camera":
        captured_photo = st.camera_input("Take a picture of the plant")
    elif photo_mode == "Front / Rear Camera Toggle":
        lens_choice = st.radio(
            "Select Camera Lens",
            ["Rear Camera (Environment)", "Front Camera (Selfie)"],
            horizontal=True,
        )
        facing = "environment" if "Rear" in lens_choice else "user"
        render_front_rear_camera(facing)
        captured_photo = st.file_uploader(
            "Attach captured photo (or select from gallery)",
            type=["jpg", "jpeg", "png"],
        )
    else:
        captured_photo = st.file_uploader(
            "Upload a plant photo",
            type=["jpg", "jpeg", "png"],
        )

    with st.form("git_plant_info_form"):
        Reporter = st.text_input("enter yore name")

        ReportOwnershipID = st.selectbox(
            "put in yore ReportOwnershipID (If known, the owner of the data)",
            [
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
            ],
        )

        plant_names = [
            "Chinese privet",
            "Japanese honeysuckle",
            "English Ivy",
            "Sacred bamboo",
            "Mimosa tree",
            "Tree of heaven",
            "Princess Tree",
            "Bradford Pear",
            "Multiflora rose",
            "leatherleaf mahonia",
        ]

        plant_scientific = [
            "Ligustrum sinense",
            "Lonicera japonica",
            "Hedera helix",
            "Nandina domestica",
            "Albizia julibrissin",
            "Ailanthus altissima",
            "Paulownia tomentosa",
            "Pyrus calleryana",
            "Rosa multiflora",
            "Mahonia bealei",
        ]

        CommonName = st.selectbox("slect plant CommonName", plant_names)
        ScientificName = plant_scientific[plant_names.index(CommonName)]

        OccurrenceStatus = st.radio(
            "slect Occurrence Status", ["Detected", "Undetected"]
        )

        State = st.selectbox(
            "slect the state you are in",
            US_STATES,
            key="state_input",
        )

        County = st.text_input(
            "enter the name of the conty that you are in",
            key="county_input",
        )

        Latitude_Decimal = st.number_input(
            "Enter your Latitude",
            format="%.6f",
            step=0.000001,
            key="lat_input",
        )

        Longitude_Decimal = st.number_input(
            "Enter your Longitude",
            format="%.6f",
            step=0.000001,
            key="lon_input",
        )

        CoordinateUncertaintyInMeters = st.selectbox(
            "Enter your Coordinate Uncertainty In Meters",
            list(range(1, 14)),
            key="acc_input",
        )

        submitted = st.form_submit_button("submit")

    if submitted:
        st.session_state.do_not_do = False
        ObservationDate = datetime.datetime.now().strftime("%m/%d/%Y")

        st.session_state.UUID += 1
        img_filename = ""

        if captured_photo is not None:
            raw_name = getattr(captured_photo, "name", "camera_capture.jpg")
            ext = raw_name.split(".")[-1] if "." in raw_name else "jpg"
            img_filename = f"UUID_{st.session_state.UUID}_{CommonName.replace(' ', '_')}.{ext}"
            img_bytes = captured_photo.getvalue()
            st.session_state.uploaded_images[img_filename] = img_bytes
            save_image_to_disk(img_filename, img_bytes)

        new = {
            "UUID": st.session_state.UUID,
            "Reporter": Reporter,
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

        st.session_state.pandas_data.append(new)
        save_session_backup(st.session_state.pandas_data, st.session_state.stars)
        st.rerun()

    # ==========================================================================
    # 6. DATA TABLE, GALLERY, MAP & ZIP EXPORT
    # ==========================================================================

    if st.session_state.pandas_data:
        clolum_names = list(st.session_state.pandas_data[0].keys())
        st.session_state.df = pd.DataFrame(st.session_state.pandas_data)

        st.session_state.df = st.data_editor(
            st.session_state.df, num_rows="delete", disabled=clolum_names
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
            save_session_backup(st.session_state.pandas_data, st.session_state.stars)
            st.rerun()

        if st.session_state.uploaded_images:
            st.subheader("Captured Plant Photos")
            img_cols = st.columns(3)
            for idx, (fname, fbytes) in enumerate(
                st.session_state.uploaded_images.items()
            ):
                img_cols[idx % 3].image(fbytes, caption=fname, use_container_width=True)

        st.header("Plots of Coordinats")
        try:
            st.map(
                st.session_state.df,
                latitude="Latitude_Decimal",
                longitude="Longitude_Decimal",
                size="CoordinateUncertaintyInMeters",
            )
        except st.errors.StreamlitAPIException:
            st.error("Not valeid Coordinats")

        st.code(st.session_state.df.to_csv(index=False), language="csv")

    zip_bytes = (
        create_submission_zip(st.session_state.df, st.session_state.uploaded_images)
        if st.session_state.df is not None and not st.session_state.df.empty
        else b""
    )

    st.download_button(
        label="download zip (csv + photos) and git stars!",
        data=zip_bytes,
        file_name="cafe_game_submissions.zip",
        mime="application/zip",
        disabled=st.session_state.UUID == 0,
        on_click=claim_stars_and_reset,
    )

with tab2:
    st.title("🕹 Cafe Game")
    cl1, cl2, cl3, cl4 = st.columns(4)
    cl1.info(f"⭐️{st.session_state.stars}")
    st.header("cafe state")
    if st.session_state.stars < 500:
        st.image("images/cafe_bad.jpg")
    elif st.session_state.stars < 1000:
        st.image("images/cafe_basic.jpg")
    elif st.session_state.stars < 1500:
        st.image("images/cafe_cozy.jpg")
    elif st.session_state.stars < 2000:
        st.image("images/cafe_great.jpg")
    else:
        st.image("images/cafe_best.jpg")