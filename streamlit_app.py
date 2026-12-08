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
# 1. APP CONFIGURATION & CONSTANTS
# ==============================================================================

st.set_page_config(page_title="Cafe Game", page_icon="🕹")

# Hide zero-height background iframes created by streamlit_js_eval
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

# ==============================================================================
# 2. HELPER FUNCTIONS (GEOCODING, COUNTY MATCHING, ZIP & CAMERA)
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
            for suffix in [
                " County",
                " Parish",
                " Borough",
                " Census Area",
                " Municipality",
            ]:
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
    <div style="font-family: sans-serif; border: 1px solid #ddd; border-radius: 8px; padding: 10px; background: #fafafa;">
        <video id="cam-video" autoplay playsinline muted style="width: 100%; max-height: 280px; border-radius: 6px; background: #000; display: block;"></video>
        <div id="cam-msg" style="font-size: 12px; color: #555; margin-top: 6px;">Starting {facing_mode} camera preview...</div>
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
            msg.style.color = "#2ca02c";
            msg.textContent = "Live preview active (" + "{facing_mode}" + "). Click 'Capture Photo Now' below when ready.";
        }} catch (e) {{
            msg.style.color = "#d9534f";
            msg.textContent = "Preview unavailable: " + e.message;
        }}
    }})();
    </script>
    """
    components.html(camera_html, height=330)


def capture_frame_from_camera(facing_mode: str, key: str):
    js_code = f"""
    (async () => {{
        try {{
            const stream = await navigator.mediaDevices.getUserMedia({{
                video: {{ facingMode: "{facing_mode}" }},
                audio: false
            }});
            const video = document.createElement('video');
            video.setAttribute('playsinline', '');
            video.muted = true;
            video.srcObject = stream;

            await new Promise((resolve) => {{
                video.onloadedmetadata = () => resolve();
                setTimeout(resolve, 2500);
            }});
            await video.play();
            await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

            const w = video.videoWidth || 640;
            const h = video.videoHeight || 480;
            const canvas = document.createElement('canvas');
            canvas.width = w;
            canvas.height = h;
            canvas.getContext('2d').drawImage(video, 0, 0, w, h);

            const dataUrl = canvas.toDataURL('image/jpeg', 0.85);
            stream.getTracks().forEach((t) => t.stop());
            return dataUrl;
        }} catch (err) {{
            return "ERROR:" + (err && err.message ? err.message : String(err));
        }}
    }})()
    """
    return streamlit_js_eval(js_expressions=js_code, key=key)


# ==============================================================================
# 3. SESSION STATE INITIALIZATION & CALLBACKS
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
if "fetch_gps" not in st.session_state:
    st.session_state.fetch_gps = False
if "gps_req_count" not in st.session_state:
    st.session_state.gps_req_count = 0
if "capture_cam_active" not in st.session_state:
    st.session_state.capture_cam_active = False
if "capture_cam_count" not in st.session_state:
    st.session_state.capture_cam_count = 0
if "custom_cam_bytes" not in st.session_state:
    st.session_state.custom_cam_bytes = None

# Widget-bound session state keys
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
    if counties and st.session_state.county_input not in counties:
        st.session_state.county_input = counties[0]


def claim_stars_and_reset():
    earned = st.session_state.UUID * 100
    st.session_state.stars += earned
    st.toast(f"you have been givein ⭐️{earned} stars", duration="long")
    st.session_state.pandas_data = []
    st.session_state.Data_for_map = []
    st.session_state.uploaded_images = {}
    st.session_state.df = None
    st.session_state.UUID = 0
    st.session_state.custom_cam_bytes = None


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

    if st.button("📍 Auto-Fill GPS, State & County", use_container_width=True):
        st.session_state.fetch_gps = True
        st.session_state.gps_req_count += 1

    if st.session_state.fetch_gps:
        with st.spinner("Requesting GPS coordinates from your device..."):
            loc = get_geolocation(
                component_key=f"geo_req_{st.session_state.gps_req_count}"
            )
        if loc is not None:
            if isinstance(loc, dict) and "coords" in loc:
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

                matched_county = ""
                if detected_state in US_COUNTIES:
                    st.session_state.state_input = detected_state
                    matched_county = match_county_in_state(
                        detected_state, detected_county
                    )
                    st.session_state.county_input = matched_county

                loc_label = f"{matched_county}, {detected_state}".strip(", ")
                st.session_state.gps_banner = (
                    f"GPS locked: ({parsed_lat:.6f}, {parsed_lon:.6f}) | "
                    f"Accuracy: ~{parsed_acc}m"
                    + (f" | Location: {loc_label}" if loc_label else "")
                )
                st.session_state.fetch_gps = False
                st.rerun()
            elif isinstance(loc, dict) and "error" in loc:
                st.error(
                    f"GPS error: {loc['error'].get('message', 'Permission denied or unavailable')}."
                )
                st.session_state.fetch_gps = False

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
        st.session_state.custom_cam_bytes = None
        captured_photo = st.camera_input("Take a picture of the plant")

    elif photo_mode == "Front / Rear Camera Toggle":
        lens_choice = st.radio(
            "Select Camera Lens",
            ["Rear Camera (Environment)", "Front Camera (Selfie)"],
            horizontal=True,
        )
        facing = "environment" if "Rear" in lens_choice else "user"

        if not st.session_state.capture_cam_active:
            render_live_camera_viewfinder(facing)

        if st.button("📸 Capture Photo Now", use_container_width=True):
            st.session_state.capture_cam_active = True
            st.session_state.capture_cam_count += 1
            st.rerun()

        if st.session_state.capture_cam_active:
            with st.spinner("Capturing photo from camera..."):
                raw_result = capture_frame_from_camera(
                    facing, key=f"cam_snap_{st.session_state.capture_cam_count}"
                )
            if raw_result is not None:
                if isinstance(raw_result, str) and raw_result.startswith(
                    "data:image/"
                ):
                    _, b64_data = raw_result.split(",", 1)
                    st.session_state.custom_cam_bytes = base64.b64decode(b64_data)
                    st.session_state.capture_cam_active = False
                    st.rerun()
                elif isinstance(raw_result, str) and raw_result.startswith("ERROR:"):
                    st.error(f"Camera capture failed: {raw_result[6:]}")
                    st.session_state.capture_cam_active = False

        if st.session_state.custom_cam_bytes is not None:
            st.success("Photo captured and ready to attach to your submission!")
            st.image(
                st.session_state.custom_cam_bytes,
                caption="Captured Preview",
                use_container_width=True,
            )
            if st.button("Retake Photo"):
                st.session_state.custom_cam_bytes = None
                st.rerun()

    else:
        st.session_state.custom_cam_bytes = None
        captured_photo = st.file_uploader(
            "Upload a plant photo",
            type=["jpg", "jpeg", "png"],
        )

    # State selector outside st.form so changing State immediately refreshes County list
    State = st.selectbox(
        "slect the state you are in",
        US_STATES,
        key="state_input",
        on_change=on_state_change,
    )

    available_counties = US_COUNTIES.get(State, [])
    if available_counties and st.session_state.county_input not in available_counties:
        st.session_state.county_input = available_counties[0]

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

        County = st.selectbox(
            f"slect the county in {State}",
            available_counties,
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

        if (
            photo_mode == "Front / Rear Camera Toggle"
            and st.session_state.custom_cam_bytes is not None
        ):
            img_filename = (
                f"UUID_{st.session_state.UUID}_{CommonName.replace(' ', '_')}.jpg"
            )
            st.session_state.uploaded_images[
                img_filename
            ] = st.session_state.custom_cam_bytes
            st.session_state.custom_cam_bytes = None
        elif captured_photo is not None:
            raw_name = getattr(captured_photo, "name", "camera_capture.jpg")
            ext = raw_name.split(".")[-1] if "." in raw_name else "jpg"
            img_filename = (
                f"UUID_{st.session_state.UUID}_{CommonName.replace(' ', '_')}.{ext}"
            )
            st.session_state.uploaded_images[img_filename] = captured_photo.getvalue()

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