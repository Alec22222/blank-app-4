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

# ==============================================================================
# 1. APP CONFIGURATION & CONSTANTS
# ==============================================================================

st.set_page_config(page_title="Cafe Game", page_icon="🕹")

# Hide invisible 0-height component iframes created by streamlit_js_eval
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
# 2. HELPER FUNCTIONS (REVERSE GEOCODING, ZIP & CAMERA)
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
    """Renders the live viewfinder inside components.html."""
    camera_html = f"""
    <div style="font-family: sans-serif; border: 1px solid #ddd; border-radius: 8px; padding: 10px; background: #fafafa;">
        <video id="cam-video" autoplay playsinline muted style="width: 100%; max-height: 300px; border-radius: 6px; background: #000; display: block;"></video>
        <div id="cam-msg" style="font-size: 12px; color: #555; margin-top: 6px;">Starting camera ({facing_mode})...</div>
    </div>

    <script>
    const video = document.getElementById('cam-video');
    const msg = document.getElementById('cam-msg');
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
            await video.play();
            msg.style.color = "#2ca02c";
            msg.textContent = "Live viewfinder active (" + "{facing_mode}" + "). Click 'Capture Photo Now' below to snap.";
        }} catch (e) {{
            msg.style.color = "#d9534f";
            msg.textContent = "Camera preview error: " + e.message;
        }}
    }}

    window.addEventListener('beforeunload', () => {{
        if (stream) {{
            stream.getTracks().forEach(t => t.stop());
        }}
    }});

    startCam();
    </script>
    """
    components.html(camera_html, height=350)

def capture_frame_from_camera(facing_mode: str, req_id: int):
    """
    Uses streamlit_js_eval to open a self-contained getUserMedia stream with the
    requested facingMode, wait for video metadata + playback, draw a single
    frame to an off-screen canvas, stop all tracks immediately, and return a
    base64 JPEG data URL directly back to Python.
    """
    js_capture = f"""
    (async () => {{
        let stream = null;
        try {{
            stream = await navigator.mediaDevices.getUserMedia({{
                video: {{ facingMode: "{facing_mode}" }},
                audio: false
            }});
            const video = document.createElement('video');
            video.setAttribute('playsinline', '');
            video.muted = true;
            video.srcObject = stream;

            await new Promise((resolve, reject) => {{
                const timer = setTimeout(() => reject(new Error('Camera metadata timeout')), 8000);
                video.onloadedmetadata = () => {{
                    clearTimeout(timer);
                    resolve();
                }};
            }});

            await video.play();

            // Wait one animation frame to ensure the sensor has painted a valid frame
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));

            const canvas = document.createElement('canvas');
            canvas.width = video.videoWidth || 640;
            canvas.height = video.videoHeight || 480;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

            const dataUrl = canvas.toDataURL('image/jpeg', 0.88);
            stream.getTracks().forEach(t => t.stop());
            return dataUrl;
        }} catch (err) {{
            if (stream) {{
                stream.getTracks().forEach(t => t.stop());
            }}
            return "ERROR:" + (err && err.message ? err.message : String(err));
        }}
    }})()
    """
    return streamlit_js_eval(
        js_expressions=js_capture,
        key=f"cam_snap_eval_{req_id}",
    )

# ==============================================================================
# 3. SESSION STATE INITIALIZATION
# ==============================================================================

if "do_not_do" not in st.session_state:
    st.session_state.do_not_do = False
if "Data_for_map" not in st.session_state:
    st.session_state.Data_for_map = []
if "df" not in st.session_state:
    st.session_state.df = None
if "UUID" not in st.session_state:
    st.session_state.UUID = 0
if "pandas_data" not in st.session_state:
    st.session_state.pandas_data = []
if "stars" not in st.session_state:
    st.session_state.stars = 0
if "uploaded_images" not in st.session_state:
    st.session_state.uploaded_images = {}
if "gps_banner" not in st.session_state:
    st.session_state.gps_banner = ""
if "gps_error" not in st.session_state:
    st.session_state.gps_error = ""

# GPS request state
if "fetch_gps" not in st.session_state:
    st.session_state.fetch_gps = False
if "gps_req_count" not in st.session_state:
    st.session_state.gps_req_count = 0

# Custom camera capture state
if "capture_cam_active" not in st.session_state:
    st.session_state.capture_cam_active = False
if "cam_snap_count" not in st.session_state:
    st.session_state.cam_snap_count = 0
if "custom_cam_bytes" not in st.session_state:
    st.session_state.custom_cam_bytes = None
if "cam_capture_error" not in st.session_state:
    st.session_state.cam_capture_error = ""

# Widget-bound form keys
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

def claim_stars_and_reset():
    earned = st.session_state.UUID * 100
    st.session_state.stars += earned
    st.toast(f"you have been givein ⭐️{earned} stars", duration="long")
    st.session_state.pandas_data = []
    st.session_state.Data_for_map = []
    st.session_state.uploaded_images = {}
    st.session_state.custom_cam_bytes = None
    st.session_state.df = None
    st.session_state.UUID = 0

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
    if st.session_state.gps_error:
        st.error(st.session_state.gps_error)

    if st.button("📍 Auto-Fill GPS, State & County", use_container_width=True):
        st.session_state.gps_req_count += 1
        st.session_state.fetch_gps = True
        st.session_state.gps_error = ""

    if st.session_state.fetch_gps:
        with st.spinner("Requesting GPS location from your device..."):
            loc = get_geolocation(
                component_key=f"gps_eval_{st.session_state.gps_req_count}"
            )
        if loc is not None:
            if isinstance(loc, dict) and "coords" in loc:
                parsed_lat = round(float(loc["coords"]["latitude"]), 6)
                parsed_lon = round(float(loc["coords"]["longitude"]), 6)
                raw_acc = loc["coords"].get("accuracy") or 5
                parsed_acc = min(13, max(1, round(float(raw_acc))))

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
            else:
                err_msg = (
                    loc.get("error", {}).get("message", "Permission denied or unavailable")
                    if isinstance(loc, dict)
                    else str(loc)
                )
                st.session_state.gps_error = (
                    f"GPS unavailable: {err_msg}. Make sure Location permission is allowed in your browser."
                )
            st.session_state.fetch_gps = False
            st.rerun()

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

    captured_photo_bytes = None
    captured_photo_name = "camera_capture.jpg"

    if photo_mode == "Standard Streamlit Camera":
        cam_file = st.camera_input("Take a picture of the plant")
        if cam_file is not None:
            captured_photo_bytes = cam_file.getvalue()
            captured_photo_name = cam_file.name

    elif photo_mode == "Front / Rear Camera Toggle":
        lens_choice = st.radio(
            "Select Camera Lens",
            ["Rear Camera (Environment)", "Front Camera (Selfie)"],
            horizontal=True,
        )
        facing = "environment" if "Rear" in lens_choice else "user"

        # Show live viewfinder while waiting to snap (hidden during capture to avoid hardware lock on Android)
        if not st.session_state.capture_cam_active:
            render_live_camera_viewfinder(facing)

        col_snap, col_clear = st.columns([3, 1])
        with col_snap:
            if st.button("📸 Capture Photo Now", use_container_width=True):
                st.session_state.cam_snap_count += 1
                st.session_state.capture_cam_active = True
                st.session_state.cam_capture_error = ""
                st.rerun()
        with col_clear:
            if st.session_state.custom_cam_bytes is not None:
                if st.button("🗑️ Retake", use_container_width=True):
                    st.session_state.custom_cam_bytes = None
                    st.session_state.cam_capture_error = ""
                    st.rerun()

        if st.session_state.capture_cam_active:
            with st.spinner("Snapping photo from camera..."):
                snap_result = capture_frame_from_camera(
                    facing, st.session_state.cam_snap_count
                )
            if snap_result is not None:
                if isinstance(snap_result, str) and snap_result.startswith("data:image"):
                    _, b64_data = snap_result.split(",", 1)
                    st.session_state.custom_cam_bytes = base64.b64decode(b64_data)
                    st.session_state.cam_capture_error = ""
                else:
                    st.session_state.cam_capture_error = (
                        f"Could not capture photo ({snap_result}). Allow camera access and try again."
                    )
                st.session_state.capture_cam_active = False
                st.rerun()

        if st.session_state.cam_capture_error:
            st.warning(st.session_state.cam_capture_error)

        if st.session_state.custom_cam_bytes is not None:
            st.success("Photo captured and ready to attach to your submission!")
            st.image(
                st.session_state.custom_cam_bytes,
                caption="Captured Preview (will be saved on Submit)",
                width=280,
            )
            captured_photo_bytes = st.session_state.custom_cam_bytes
            captured_photo_name = f"{facing}_capture.jpg"

    else:
        up_file = st.file_uploader(
            "Upload a plant photo",
            type=["jpg", "jpeg", "png"],
        )
        if up_file is not None:
            captured_photo_bytes = up_file.getvalue()
            captured_photo_name = up_file.name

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

        if captured_photo_bytes is not None:
            ext = captured_photo_name.split(".")[-1] if "." in captured_photo_name else "jpg"
            img_filename = f"UUID_{st.session_state.UUID}_{CommonName.replace(' ', '_')}.{ext}"
            st.session_state.uploaded_images[img_filename] = captured_photo_bytes
            st.session_state.custom_cam_bytes = None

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