import base64
import datetime
import hashlib
import io
import json
import math
import random
import re
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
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
    @media (max-width: 640px) {
        .block-container {
            padding-top: 0.75rem !important;
            padding-left: 0.5rem !important;
            padding-right: 0.5rem !important;
            padding-bottom: 2rem !important;
        }
        h1 {
            font-size: 1.55rem !important;
            margin-bottom: 0.35rem !important;
        }
        h2 {
            font-size: 1.25rem !important;
            margin-top: 0.35rem !important;
            margin-bottom: 0.35rem !important;
        }
        h3 {
            font-size: 1.05rem !important;
        }
        [data-testid="stMetric"] {
            padding: 0.4rem 0.45rem !important;
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.72rem !important;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.15rem !important;
        }
        [data-testid="stAlert"] {
            padding: 0.55rem 0.65rem !important;
        }
        [data-testid="stVerticalBlock"] {
            gap: 0.45rem !important;
        }
        div[data-testid="column"] {
            padding-left: 0.15rem !important;
            padding-right: 0.15rem !important;
        }
        [data-testid="stTabs"] {
            width: 100% !important;
            position: sticky;
            top: 0;
            z-index: 100;
            background: white;
            padding-top: 0.25rem;
            padding-bottom: 0.25rem;
        }
        [data-testid="stTabs"] [role="tablist"] {
            width: 100% !important;
            display: flex !important;
        }
        [data-testid="stTabs"] button[role="tab"] {
            flex: 1 1 50% !important;
            min-width: 0 !important;
            padding-left: 0.35rem !important;
            padding-right: 0.35rem !important;
            font-size: 0.82rem !important;
        }
        button[kind], button {
            min-height: 42px !important;
            padding: 0.35rem 0.45rem !important;
            font-size: 0.82rem !important;
        }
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

PLANT_FIELD_GUIDE = {
    "Chinese privet": {
        "Growth": "Multi-stemmed deciduous to semi-evergreen shrub.",
        "Leaves": "Simple, small, oval leaves arranged opposite each other.",
        "Flowers/Fruit": "Creamy-white flower clusters; small dark purple to black berries.",
        "Look-alikes": "Check leaf arrangement and berry color; native shrubs may have alternate leaves.",
    },
    "Japanese honeysuckle": {
        "Growth": "Twining woody vine that can form dense ground cover.",
        "Leaves": "Opposite oval leaves; upper leaves may be joined at the stem.",
        "Flowers/Fruit": "Strongly fragrant white flowers that age yellow, usually paired; small black berries.",
        "Look-alikes": "Native honeysuckles may have flowers and growth patterns, but often differ in leaf shape or paired fused leaves.",
    },
    "English Ivy": {
        "Growth": "Evergreen climbing or trailing vine that attaches with aerial rootlets.",
        "Leaves": "Glossy, dark green juvenile leaves with 3-5 lobes; mature leaves become more oval.",
        "Flowers/Fruit": "Umbrella-shaped flower clusters in mature plants; dark blue-black berries.",
        "Look-alikes": "Native poison ivy is compound with three leaflets and is not a climbing ivy with lobed evergreen leaves.",
    },
    "Sacred bamboo": {
        "Growth": "Erect, cane-like evergreen shrub with multiple red-tinged stems.",
        "Leaves": "Alternately arranged, bipinnately compound leaves with lance-shaped leaflets.",
        "Flowers/Fruit": "Small white flower panicles; conspicuous clusters of bright red berries.",
        "Look-alikes": "Not a true bamboo; unlike bamboo, it has compound leaves and a branching shrub form.",
    },
    "Mimosa tree": {
        "Growth": "Fast-growing, often spreading deciduous tree.",
        "Leaves": "Feathery, doubly compound leaves with many tiny leaflets.",
        "Flowers/Fruit": "Pink, brush-like flower clusters; thin flat seed pods in summer and fall.",
        "Look-alikes": "Coarser than most similar legumes; check the doubly compound leaves and flat pods.",
    },
    "Tree of heaven": {
        "Growth": "Fast-growing tree with long, smooth young stems and suckering roots.",
        "Leaves": "Large pinnately compound leaves with 11-41 leaflets.",
        "Flowers/Fruit": "Small yellow-green flower clusters; each female fruit has a central seed and twisted wing.",
        "Look-alikes": "Crushed leaves or twigs may smell strongly of rancid peanuts; sumacs and black walnuts lack the paired gland-like notches near some leaflet bases.",
    },
    "Princess Tree": {
        "Growth": "Fast-growing tree with stout, hairy branches.",
        "Leaves": "Very large, heart-shaped or three-lobed, opposite leaves with soft hairs.",
        "Flowers/Fruit": "Large upright clusters of lavender, trumpet-shaped flowers before leaves emerge; brown dry capsules.",
        "Look-alikes": "Catalpa has similar large heart-shaped leaves but generally different flower and seed pod structures.",
    },
    "Bradford Pear": {
        "Growth": "Medium-sized deciduous tree with a dense, often upright or oval crown.",
        "Leaves": "Simple, glossy, oval to slightly heart-shaped leaves with finely toothed edges.",
        "Flowers/Fruit": "Many four-petal white flowers in early spring before full leaf-out; small hard brown fruit.",
        "Look-alikes": "Callery pear cultivars share these traits and may develop thorns; do not rely on spring flowers alone.",
    },
    "Multiflora rose": {
        "Growth": "Arching or climbing shrub that forms dense, tangled thickets.",
        "Leaves": "Compound leaves with 5-11 small serrated leaflets.",
        "Flowers/Fruit": "Large clusters of small white flowers; many small red hips form in fall.",
        "Look-alikes": "Look for the comb-like fringe at the base of each leaf stalk, a useful feature distinguishing it from many native roses.",
    },
    "leatherleaf mahonia": {
        "Growth": "Evergreen, often cane-like shrub.",
        "Leaves": "Alternately arranged pinnately compound leaves with several stiff, spiny, holly-like leaflets.",
        "Flowers/Fruit": "Fragrant upright clusters of bright yellow flowers; blue-black berries.",
        "Look-alikes": "True hollies have simple leaves rather than divided compound leaves.",
    },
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

GEOFENCE_RADIUS_METERS = 10.0
SAVE_DIRECTORY = Path(__file__).resolve().parent / "saves"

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

def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return earth_radius_m * c

def extract_exif_gps(img_bytes: bytes) -> tuple[float, float] | None:
    try:
        with Image.open(io.BytesIO(img_bytes)) as image:
            exif = image.getexif()
            if not exif:
                return None

            gps_info = exif.get_ifd(34853) if hasattr(exif, "get_ifd") else exif.get(34853)
            if not isinstance(gps_info, dict) or not gps_info:
                return None

            def to_degrees(value):
                degrees = float(value[0])
                minutes = float(value[1])
                seconds = float(value[2])
                return degrees + minutes / 60.0 + seconds / 3600.0

            latitude = gps_info.get(2)
            latitude_ref = gps_info.get(1)
            longitude = gps_info.get(4)
            longitude_ref = gps_info.get(3)
            if latitude is None or longitude is None:
                return None

            lat = to_degrees(latitude)
            lon = to_degrees(longitude)
            if isinstance(latitude_ref, bytes):
                latitude_ref = latitude_ref.decode("ascii", errors="ignore")
            if isinstance(longitude_ref, bytes):
                longitude_ref = longitude_ref.decode("ascii", errors="ignore")
            if str(latitude_ref).upper().startswith("S"):
                lat = -lat
            if str(longitude_ref).upper().startswith("W"):
                lon = -lon

            if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                return None
            return round(lat, 6), round(lon, 6)
    except (OSError, TypeError, ValueError, IndexError, KeyError):
        return None

def check_same_species_geofence(
    existing_rows: list,
    common_name: str,
    lat: float,
    lon: float,
    radius_m: float = GEOFENCE_RADIUS_METERS,
) -> tuple[bool, str]:
    if lat == 0.0 and lon == 0.0:
        return False, ""
    for row in existing_rows:
        if row.get("CommonName") == common_name:
            existing_lat = float(row.get("Latitude_Decimal", 0.0))
            existing_lon = float(row.get("Longitude_Decimal", 0.0))
            dist_m = haversine_distance_meters(lat, lon, existing_lat, existing_lon)
            if dist_m <= radius_m:
                existing_uuid = row.get("UUID", "?")
                return (
                    True,
                    f"Geofence Alert ({int(radius_m)}m radius): Another **{common_name}** "
                    f"(Record #{existing_uuid}) is already logged **{dist_m:.1f}m** away at "
                    f"({existing_lat:.6f}, {existing_lon:.6f}). Move at least {radius_m - dist_m:.1f}m farther "
                    f"or select a different plant species.",
                )
    return False, ""

def compute_image_hash(img_bytes: bytes) -> str:
    return hashlib.sha256(img_bytes).hexdigest()

def normalize_reporter_name(name: str) -> str:
    cleaned = " ".join(name.strip().split())
    return cleaned.title() if cleaned.islower() or cleaned.isupper() else cleaned

def is_duplicate_record(
    existing_rows: list,
    existing_hashes: dict,
    reporter: str,
    common_name: str,
    occurrence_status: str,
    state: str,
    county: str,
    lat: float,
    lon: float,
    img_hash: str,
) -> tuple[bool, str]:
    # 1. Exact photo binary match
    if img_hash in existing_hashes.values():
        return True, "Duplicate photo detected: this exact image has already been submitted."

    # 2. 10-meter same-species geofence check
    geofence_blocked, geofence_msg = check_same_species_geofence(
        existing_rows=existing_rows,
        common_name=common_name,
        lat=lat,
        lon=lon,
        radius_m=GEOFENCE_RADIUS_METERS,
    )
    if geofence_blocked:
        return True, geofence_msg

    # 3. Identical observation fingerprint
    norm_reporter = reporter.strip().lower()
    for row in existing_rows:
        same_reporter = str(row.get("Reporter", "")).strip().lower() == norm_reporter
        same_species = row.get("CommonName") == common_name
        same_status = row.get("OccurrenceStatus") == occurrence_status
        same_region = row.get("State") == state and row.get("County") == county
        same_coords = (
            round(float(row.get("Latitude_Decimal", 0.0)), 5) == round(float(lat), 5)
            and round(float(row.get("Longitude_Decimal", 0.0)), 5) == round(float(lon), 5)
        )
        if same_reporter and same_species and same_status and same_region and same_coords:
            return (
                True,
                f"Duplicate observation detected: {common_name} at ({lat:.5f}, {lon:.5f}) by {reporter} is already recorded.",
            )

    return False, ""

def validate_us_coordinates(lat: float, lon: float) -> list[str]:
    warnings = []
    in_conus = (24.3 <= lat <= 49.5) and (-125.0 <= lon <= -66.5)
    in_ak_hi = (18.5 <= lat <= 71.6) and (-179.9 <= lon <= -129.0)
    if not (in_conus or in_ak_hi):
        warnings.append(
            f"Coordinates ({lat:.4f}, {lon:.4f}) appear outside standard USA bounds (check for missing minus sign on Longitude)."
        )
    return warnings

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
if "image_hashes" not in st.session_state:
    st.session_state.image_hashes = {}

# GPS & Camera state
if "gps_req_count" not in st.session_state:
    st.session_state.gps_req_count = 0
if "gps_banner" not in st.session_state:
    st.session_state.gps_banner = ""
if "gps_detected_state" not in st.session_state:
    st.session_state.gps_detected_state = ""
if "gps_detected_county" not in st.session_state:
    st.session_state.gps_detected_county = ""
if "photo_widget_nonce" not in st.session_state:
    st.session_state.photo_widget_nonce = 0
if "capture_cam_active" not in st.session_state:
    st.session_state.capture_cam_active = False
if "capture_cam_count" not in st.session_state:
    st.session_state.capture_cam_count = 0
if "custom_cam_bytes" not in st.session_state:
    st.session_state.custom_cam_bytes = None
if "duplicate_error" not in st.session_state:
    st.session_state.duplicate_error = ""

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
    st.session_state.image_hashes = {}
    st.session_state.df = None
    st.session_state.UUID = 0
    st.session_state.duplicate_error = ""

# ==============================================================================
# 4. TABS LAYOUT
# ==============================================================================

tab1, tab2 = st.tabs(["⭐️ Get Stars", "☕ Cafe Game"])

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
            1. **Auto-Fill GPS** (or enter your State, County, and Coordinates). Set **Coordinate Accuracy** to the estimated radius, in meters, within which the true observation location is expected to fall.
            2. **Take or Upload a Photo** of the plant.
            3. **Fill in Observation Details** and click **Submit Observation** to earn **⭐️100** per record.
            4. **Download your ZIP** (`cafe_game_data.csv` + photos) to claim your stars, then switch to **Play Cafe Game**!
            """
        )

    with st.expander("🌿 Invasive Plant Field Identification Guide", expanded=False):
        for common_name, guide in PLANT_FIELD_GUIDE.items():
            st.markdown(
                f"""
                **{common_name}** (*{PLANT_SPECIES[common_name]}*)

                - **Growth habit:** {guide["Growth"]}
                - **Leaves:** {guide["Leaves"]}
                - **Flowers/Fruit:** {guide["Flowers/Fruit"]}
                - **Look-alikes:** {guide["Look-alikes"]}
                """
            )
        st.caption(
            "Use multiple features and several life stages when possible. "
            "This guide is a starting aid, not a definitive identification."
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
            st.session_state.duplicate_error = ""

        nonce = st.session_state.photo_widget_nonce
        photo_mode = st.session_state.get("photo_source_mode", "Standard Streamlit Camera")
        exif_photo_bytes = None
        if photo_mode == "Standard Streamlit Camera":
            camera_file = st.session_state.get(f"std_cam_{nonce}")
            if camera_file is not None:
                exif_photo_bytes = camera_file.getvalue()
        elif photo_mode == "Front / Rear Camera Toggle":
            exif_photo_bytes = st.session_state.custom_cam_bytes
        elif photo_mode == "Upload an Image File":
            uploaded_file = st.session_state.get(f"file_up_{nonce}")
            if uploaded_file is not None:
                exif_photo_bytes = uploaded_file.getvalue()

        if st.button(
            "📷 Extract GPS from Photo EXIF",
            use_container_width=True,
            disabled=exif_photo_bytes is None,
            key="extract_exif_gps_card1",
        ):
            exif_gps = extract_exif_gps(exif_photo_bytes)
            if exif_gps is None:
                st.warning("No GPS coordinates were found in this photo's EXIF data.")
            else:
                exif_lat, exif_lon = exif_gps
                st.session_state.lat_input = exif_lat
                st.session_state.lon_input = exif_lon
                st.session_state.acc_input = 5
                st.session_state.gps_req_count = 0
                st.session_state.duplicate_error = ""

                detected_state, detected_county = lookup_state_and_county(
                    exif_lat, exif_lon
                )
                if detected_state in US_STATES:
                    matched_county = match_county_in_state(
                        detected_state, detected_county
                    )
                    st.session_state.state_input = detected_state
                    st.session_state.county_input = matched_county
                    st.session_state.gps_detected_state = detected_state
                    st.session_state.gps_detected_county = matched_county
                    loc_label = f"{matched_county}, {detected_state}"
                else:
                    loc_label = "State and county could not be determined"

                st.session_state.gps_banner = (
                    f"EXIF GPS locked: ({exif_lat:.6f}, {exif_lon:.6f})"
                    f" | {loc_label}"
                )
                st.rerun()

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
                    matched_county = match_county_in_state(
                        detected_state, detected_county
                    )
                    st.session_state.state_input = detected_state
                    st.session_state.county_input = matched_county
                    st.session_state.gps_detected_state = detected_state
                    st.session_state.gps_detected_county = matched_county

                loc_label = (
                    f"{st.session_state.county_input}, {st.session_state.state_input}"
                )
                st.session_state.gps_banner = (
                    f"GPS locked: ({parsed_lat:.6f}, {parsed_lon:.6f}) | "
                    f"Accuracy: ~{parsed_acc}m | {loc_label}"
                )
                st.session_state.duplicate_error = ""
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

        if (
            st.session_state.gps_detected_state
            and (
                State != st.session_state.gps_detected_state
                or County != st.session_state.gps_detected_county
            )
        ):
            st.warning(
                f"⚠️ Selected location (**{County}, {State}**) differs from GPS-detected "
                f"**{st.session_state.gps_detected_county}, {st.session_state.gps_detected_state}**."
            )

        coord_col1, coord_col2, coord_col3 = st.columns(3)
        with coord_col1:
            Latitude_Decimal = st.number_input(
                "Latitude *",
                min_value=-90.0,
                max_value=90.0,
                format="%.6f",
                step=0.000001,
                key="lat_input",
            )
        with coord_col2:
            Longitude_Decimal = st.number_input(
                "Longitude *",
                min_value=-180.0,
                max_value=180.0,
                format="%.6f",
                step=0.000001,
                key="lon_input",
            )
        with coord_col3:
            CoordinateUncertaintyInMeters = st.selectbox(
                "Coordinate Accuracy (m)",
                list(range(1, 31)),
                key="acc_input",
                placeholder="30",
                help="Position accuracy is the estimated radius, in meters, from the reported latitude and longitude within which the true observation location is expected to fall.",
            )

        if Latitude_Decimal != 0.0 or Longitude_Decimal != 0.0:
            for coord_warn in validate_us_coordinates(Latitude_Decimal, Longitude_Decimal):
                st.warning(f"⚠️ {coord_warn}")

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
            key="photo_source_mode",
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

        if captured_bytes is not None and len(captured_bytes) < 5_000:
            st.warning("⚠️ Image file size is unusually small—make sure the plant photo is clear and not blank.")

    # --- CARD 3: OBSERVATION DETAILS ---
    with st.container(border=True):
        st.subheader("3. Observation Details")

        det_col1, det_col2 = st.columns(2)
        with det_col1:
            Reporter = st.text_input(
                "Reporter Name *",
                placeholder="Enter your name (e.g., Jane Doe)",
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

    # --- LIVE 10m SAME-SPECIES GEOFENCE CHECK ---
    live_lat = float(st.session_state.lat_input)
    live_lon = float(st.session_state.lon_input)
    geofence_hit, geofence_warning = check_same_species_geofence(
        existing_rows=st.session_state.pandas_data,
        common_name=CommonName,
        lat=live_lat,
        lon=live_lon,
        radius_m=GEOFENCE_RADIUS_METERS,
    )
    if geofence_hit:
        st.error(f"🚫 {geofence_warning}")

    # --- REQUIRED FIELD & DUPLICATE VALIDATION ---
    cleaned_reporter = normalize_reporter_name(Reporter)
    missing_fields = []
    if len(cleaned_reporter) < 2:
        missing_fields.append("Reporter Name (at least 2 characters)")
    if not State:
        missing_fields.append("State")
    if not County:
        missing_fields.append("County")
    if live_lat == 0.0 and live_lon == 0.0:
        missing_fields.append("Latitude & Longitude")
    if captured_bytes is None:
        missing_fields.append("Plant Photo")

    live_dup = geofence_hit
    live_dup_reason = geofence_warning
    if not live_dup and not missing_fields and captured_bytes is not None:
        candidate_hash = compute_image_hash(captured_bytes)
        live_dup, live_dup_reason = is_duplicate_record(
            existing_rows=st.session_state.pandas_data,
            existing_hashes=st.session_state.image_hashes,
            reporter=cleaned_reporter,
            common_name=CommonName,
            occurrence_status=OccurrenceStatus,
            state=State,
            county=County,
            lat=live_lat,
            lon=live_lon,
            img_hash=candidate_hash,
        )

    if missing_fields:
        st.caption(f"Required to submit: {', '.join(missing_fields)}")
    if live_dup and not geofence_hit:
        st.error(f"🚫 {live_dup_reason}")
    elif not geofence_hit and st.session_state.duplicate_error:
        st.error(f"🚫 {st.session_state.duplicate_error}")

    submitted = st.button(
        "✅ Submit Observation (+⭐️100)",
        type="primary",
        use_container_width=True,
        disabled=(len(missing_fields) > 0 or live_dup),
    )

    if submitted:
        img_hash = compute_image_hash(captured_bytes)
        dup_found, dup_msg = is_duplicate_record(
            existing_rows=st.session_state.pandas_data,
            existing_hashes=st.session_state.image_hashes,
            reporter=cleaned_reporter,
            common_name=CommonName,
            occurrence_status=OccurrenceStatus,
            state=State,
            county=County,
            lat=live_lat,
            lon=live_lon,
            img_hash=img_hash,
        )

        if dup_found:
            st.session_state.duplicate_error = dup_msg
            st.rerun()
        else:
            st.session_state.duplicate_error = ""
            ObservationDate = datetime.datetime.now().strftime("%m/%d/%Y")
            next_uuid = (
                max((int(r["UUID"]) for r in st.session_state.pandas_data), default=0) + 1
            )
            st.session_state.UUID = len(st.session_state.pandas_data) + 1

            img_filename = (
                f"UUID_{next_uuid}_{CommonName.replace(' ', '_')}.{captured_ext}"
            )
            st.session_state.uploaded_images[img_filename] = captured_bytes
            st.session_state.image_hashes[img_filename] = img_hash

            new_row = {
                "UUID": next_uuid,
                "Reporter": cleaned_reporter,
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
                "Latitude_Decimal": round(float(live_lat), 6),
                "Longitude_Decimal": round(float(live_lon), 6),
                "NADatum": "WGS84",
                "CoordinateUncertaintyInMeters": CoordinateUncertaintyInMeters,
                "ImageFileName": img_filename,
            }

            st.session_state.pandas_data.append(new_row)

            # Auto-clear captured photo state so the next entry starts fresh
            st.session_state.photo_widget_nonce += 1
            st.session_state.custom_cam_bytes = None
            st.session_state.capture_cam_active = False

            st.toast(f"Added {CommonName} (#{next_uuid})!", icon="🌿")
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
            st.session_state.image_hashes = {
                k: v
                for k, v in st.session_state.image_hashes.items()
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

# ==============================================================================
# 7. TAB 2: PLAY CAFE GAME
# ==============================================================================

with tab2:
    if "prestige" not in st.session_state:
        st.session_state.prestige = 10
    if "stage" not in st.session_state:
        st.session_state.stage = 1
    if "day" not in st.session_state:
        st.session_state.day = 1
    if "streak" not in st.session_state:
        st.session_state.streak = 0
    if "player_customers" not in st.session_state:
        st.session_state.player_customers = 18
    if "pantry" not in st.session_state:
        st.session_state.pantry = {
            "Coffee Beans": {"cost": 3, "stock": 12, "emoji": "🫘"},
            "Matcha Powder": {"cost": 5, "stock": 8, "emoji": "🍵"},
            "Wild Honey": {"cost": 4, "stock": 10, "emoji": "🍯"},
            "Lavender Buds": {"cost": 4, "stock": 8, "emoji": "🪻"},
            "Oat Milk": {"cost": 2, "stock": 12, "emoji": "🥛"},
            "Berry Syrup": {"cost": 3, "stock": 8, "emoji": "🫐"},
            "Mint Leaves": {"cost": 2, "stock": 10, "emoji": "🌿"},
            "Cinnamon": {"cost": 2, "stock": 10, "emoji": "🪵"},
        }
    if "menu" not in st.session_state:
        st.session_state.menu = [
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
    if "cpus" not in st.session_state:
        st.session_state.cpus = [
            {"name": "Bean & Sprout Co.", "stars": 1800, "prestige": 12, "popularity": 55, "customers": 22, "owner": "CPU"},
            {"name": "Velvet Roast", "stars": 2200, "prestige": 18, "popularity": 65, "customers": 28, "owner": "CPU"},
            {"name": "Flora Brews", "stars": 1500, "prestige": 10, "popularity": 48, "customers": 16, "owner": "CPU"},
            {"name": "Apex Coffee Lab", "stars": 2600, "prestige": 24, "popularity": 72, "customers": 34, "owner": "CPU"},
        ]
    for cpu in st.session_state.cpus:
        if "customers" not in cpu:
            cpu["customers"] = max(8, int(cpu["popularity"] * 0.4 + cpu["prestige"] * 0.5))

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

    def reset_to_new_game():
        st.session_state.stars = 0
        st.session_state.prestige = 10
        st.session_state.stage = 1
        st.session_state.day = 1
        st.session_state.streak = 0
        st.session_state.player_customers = 18
        st.session_state.pantry = {
            "Coffee Beans": {"cost": 3, "stock": 12, "emoji": "🫘"},
            "Matcha Powder": {"cost": 5, "stock": 8, "emoji": "🍵"},
            "Wild Honey": {"cost": 4, "stock": 10, "emoji": "🍯"},
            "Lavender Buds": {"cost": 4, "stock": 8, "emoji": "🪻"},
            "Oat Milk": {"cost": 2, "stock": 12, "emoji": "🥛"},
            "Berry Syrup": {"cost": 3, "stock": 8, "emoji": "🫐"},
            "Mint Leaves": {"cost": 2, "stock": 10, "emoji": "🌿"},
            "Cinnamon": {"cost": 2, "stock": 10, "emoji": "🪵"},
        }
        st.session_state.menu = [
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
        st.session_state.cpus = [
            {"name": "Bean & Sprout Co.", "stars": 1800, "prestige": 12, "popularity": 55, "customers": 22, "owner": "CPU"},
            {"name": "Velvet Roast", "stars": 2200, "prestige": 18, "popularity": 65, "customers": 28, "owner": "CPU"},
            {"name": "Flora Brews", "stars": 1500, "prestige": 10, "popularity": 48, "customers": 16, "owner": "CPU"},
            {"name": "Apex Coffee Lab", "stars": 2600, "prestige": 24, "popularity": 72, "customers": 34, "owner": "CPU"},
        ]
        st.session_state.last_order_feedback = "🏪 Started a brand-new cafe!"
        st.session_state.difficulty = "Normal"
        st.session_state.current_customer = None
        st.session_state.mixing_bowl = []
        st.session_state.brew_heat = 50
        st.session_state.brew_style = "🔥 Cozy Steamed"

    def get_game_save_data():
        save_keys = [
            "stars",
            "prestige",
            "stage",
            "day",
            "streak",
            "player_customers",
            "pantry",
            "menu",
            "cpus",
            "last_order_feedback",
            "difficulty",
            "current_customer",
            "mixing_bowl",
            "brew_heat",
            "brew_style",
        ]
        return {
            "save_version": 1,
            "saved_at": datetime.datetime.now().isoformat(timespec="seconds"),
            **{
                key: st.session_state[key]
                for key in save_keys
                if key in st.session_state
            },
        }

    def load_game_save(save_data):
        required_types = {
            "stars": (int, float),
            "prestige": (int, float),
            "stage": (int, float),
            "day": (int, float),
            "streak": (int, float),
            "player_customers": (int, float),
            "pantry": dict,
            "menu": list,
            "cpus": list,
            "difficulty": str,
            "mixing_bowl": list,
            "brew_heat": (int, float),
            "brew_style": str,
        }
        for key, expected_type in required_types.items():
            if key not in save_data or not isinstance(save_data[key], expected_type):
                return False, f"Save is missing or has invalid data: {key}"

        optional_keys = [
            "stars",
            "prestige",
            "stage",
            "day",
            "streak",
            "player_customers",
            "pantry",
            "menu",
            "cpus",
            "last_order_feedback",
            "difficulty",
            "current_customer",
            "mixing_bowl",
            "brew_heat",
            "brew_style",
        ]
        for key in optional_keys:
            if key in save_data:
                st.session_state[key] = save_data[key]
        return True, "Game loaded successfully!"

    def save_game_to_app(save_name):
        cleaned_name = re.sub(r"[^\w\- ]+", "", save_name.strip())
        cleaned_name = re.sub(r"\s+", " ", cleaned_name).strip(" .")
        if not cleaned_name:
            cleaned_name = "My cafe"

        SAVE_DIRECTORY.mkdir(parents=True, exist_ok=True)
        save_path = SAVE_DIRECTORY / f"{cleaned_name}.json"

        save_path.write_text(
            json.dumps(get_game_save_data(), indent=2),
            encoding="utf-8",
        )
        return save_path

    def get_saved_game_files():
        SAVE_DIRECTORY.mkdir(parents=True, exist_ok=True)
        return sorted(
            SAVE_DIRECTORY.glob("*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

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
        perf_bonus = int(
            cpu["stars"] * 0.25 + cpu["prestige"] * 30 + cpu["popularity"] * 10
        )
        return base + perf_bonus

    def simulate_cpu_day():
        diff_mult = {"Easy": 0.75, "Normal": 1.0, "Hard": 1.35}[
            st.session_state.difficulty
        ]
        for cpu in st.session_state.cpus:
            if cpu["owner"] == "Player":
                dividend = int(cpu["prestige"] * 4 + cpu["customers"] * 2)
                st.session_state.stars += dividend
            else:
                earned = int(
                    random.randint(60, 140)
                    * diff_mult
                    * (1 + cpu["popularity"] / 100)
                )
                cpu["stars"] += earned
                if random.random() < 0.45 * diff_mult:
                    cpu["prestige"] += 1
                cpu["popularity"] = min(
                    100, max(10, cpu["popularity"] + random.randint(-2, 4))
                )
                cust_delta = int(round(random.randint(0, 3) * diff_mult))
                cpu["customers"] = max(5, cpu["customers"] + cust_delta)
                if cust_delta > 0 and st.session_state.player_customers > 5:
                    stolen = min(1, cust_delta)
                    st.session_state.player_customers = max(
                        5, st.session_state.player_customers - stolen
                    )

    if st.session_state.current_customer is None and st.session_state.menu:
        st.session_state.current_customer = spawn_customer()

    owned_cpus = [c for c in st.session_state.cpus if c["owner"] == "Player"]
    rival_cpus = [c for c in st.session_state.cpus if c["owner"] != "Player"]
    total_your_customers = st.session_state.player_customers + sum(
        c["customers"] for c in owned_cpus
    )
    total_rival_customers = sum(c["customers"] for c in rival_cpus)

    st.title("🕹 Cafe Game")

    with st.expander("💾 Save, Load, or Make a New Game", expanded=False):
        st.header('save game to cash (easy)')
        save_col, load_col, new_col = st.columns(3)
        with save_col:
            st.subheader("Make new")
            save_name = st.text_input(
                "Name The cafe game",
                value="My cafe",
                key="cafe_save_name",
            )
            if st.button("Make frum Game player", use_container_width=True):
                try:
                    saved_path = save_game_to_app(save_name)
                    st.success(f"Saved as {saved_path.name}")
                    st.rerun()
                except OSError as exc:
                    st.error(f"Could not save the game: {exc}")
        with load_col:
            saved_files = get_saved_game_files()
            if saved_files:
                st.caption(f"{len(saved_files)} saved file{'s' if len(saved_files) != 1 else ''}")
                selected_save = st.selectbox(
                    "Choose a game",
                    options=saved_files,
                    format_func=lambda path: path.stem,
                    key="cafe_selected_save",
                )
                if st.button("📂 Open", use_container_width=True,shortcut = 'Ctrl+O'):
                    try:
                        save_data = json.loads(selected_save.read_text(encoding="utf-8"))
                        loaded, message = load_game_save(save_data)
                        if loaded:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        st.error("That file is not a valid cafe game save.")
                    except OSError as exc:
                        st.error(f"Could not read the save: {exc}")
                if st.button("Save game", use_container_width=True,shortcut = 'Ctrl+S'):
                    try:
                        selected_save.write_text(
                            json.dumps(get_game_save_data(), indent=2),
                            encoding="utf-8",
                        )
                        st.success(f"Updated {selected_save.name}")
                        st.rerun()
                    except OSError as exc:
                        st.error(f"Could not update the save: {exc}")
                if st.button("🗑️ Delete Selected", use_container_width=True):
                    try:
                        selected_save.unlink()
                        st.success(f"Deleted {selected_save.name}")
                        st.rerun()
                    except OSError as exc:
                        st.error(f"Could not delete the save: {exc}")
            else:
                st.info("No saved games yet.")
        with new_col:
            if st.button("reset game player", use_container_width=True):
                reset_to_new_game()
                st.rerun()

        st.divider()
        st.header('save to down lodes')
        download_save_col, download_load_col, download_new_col = st.columns(3)
        with download_save_col:
            st.subheader("Make new")
            download_save_name = st.text_input(
                "Download file name",
                value="My cafe",
                key="cafe_download_save_name",
            )
            cleaned_download_name = re.sub(
                r"[^\w\- ]+", "", download_save_name.strip()
            )
            cleaned_download_name = re.sub(
                r"\s+", " ", cleaned_download_name
            ).strip(" .")
            if not cleaned_download_name:
                cleaned_download_name = "My cafe"
            st.download_button(
                "Make frum Game player",
                data=json.dumps(get_game_save_data(), indent=2).encode("utf-8"),
                file_name=f"{cleaned_download_name}.json",
                mime="application/json",
                use_container_width=True,
                key="download_make_new_save",
            )
        with download_load_col:
            uploaded_save = st.file_uploader(
                "Upload a cafe save (.json)",
                type=["json"],
                key="cafe_download_uploaded_save",
            )
            if uploaded_save is not None:
                if st.button("Update File", use_container_width=True, key="download_update_file"):
                    try:
                        save_data = json.loads(
                            uploaded_save.getvalue().decode("utf-8")
                        )
                        loaded, message = load_game_save(save_data)
                        if loaded:
                            cleaned_upload_name = re.sub(
                                r"[^\w\- ]+", "",
                                Path(uploaded_save.name).stem.strip(),
                            )
                            cleaned_upload_name = re.sub(
                                r"\s+", " ", cleaned_upload_name
                            ).strip(" .")
                            if not cleaned_upload_name:
                                cleaned_upload_name = "Uploaded cafe"
                            uploaded_path = (
                                SAVE_DIRECTORY / f"{cleaned_upload_name}.json"
                            )
                            SAVE_DIRECTORY.mkdir(parents=True, exist_ok=True)
                            uploaded_path.write_text(
                                json.dumps(save_data, indent=2),
                                encoding="utf-8",
                            )
                            st.success(f"{message} Saved as {uploaded_path.name}")
                            st.rerun()
                        else:
                            st.error(message)
                    except UnicodeDecodeError:
                        st.error("That uploaded file is not valid UTF-8 JSON.")
                    except json.JSONDecodeError:
                        st.error("That uploaded file is not a valid cafe game save.")
                    except OSError as exc:
                        st.error(f"Could not save the uploaded file: {exc}")
        with download_new_col:
            st.download_button(
                "Save game",
                data=json.dumps(get_game_save_data(), indent=2).encode("utf-8"),
                file_name=f"{cleaned_download_name}.json",
                mime="application/json",
                use_container_width=True,
                key="download_current_save",
            )
            if st.button("reset game player", use_container_width=True, key="download_reset_game"):
                reset_to_new_game()
                st.rerun()

    with st.expander("📖 How to Play", expanded=False):
        st.markdown(
            """
            **1. Read the order ticket**  
            See the drink, recipe ingredients, target temperature, finish style, and price.

            **2. Toss ingredients into the pitcher**  
            Tap the ingredient buttons. Use **Quick-Fill** to match the recipe automatically,
            or **Empty Pitcher** to start over.

            **3. Set the brew heat and finish**  
            Move the temperature slider and choose the finishing style shown on the ticket.

            **4. Ring the bell and serve**  
            Tap **Ring Bell & Serve**. Match the recipe, temperature, style, and price to
            earn more Stars, Prestige, tips, and customers.

            **5. Grow the cafe**  
            Buy ingredients, adjust menu prices, upgrade the cafe, and acquire rival cafes.
            Wrong ingredients result in a Disaster; temperature and finish quality affect
            whether the customer accepts the drink.
            """
        )

    hud1, hud2, hud3 = st.columns(3)
    hud1.metric("Available Stars", f"⭐️ {st.session_state.stars:,}")
    hud2.metric("🏆 Prestige", st.session_state.prestige)
    hud3.metric(
        "👥 Your Customers",
        f"{total_your_customers:,}",
        delta=f"vs {total_rival_customers:,} rival customers",
    )

    hud4, hud5, hud6 = st.columns([1, 1, 1.3])
    hud4.metric("🏪 Cafe Stage", f"Stage {st.session_state.stage}")
    hud5.metric("📅 Day", st.session_state.day)
    hud6.selectbox("Difficulty", ["Easy", "Normal", "Hard"], key="difficulty")

    total_market = max(1, total_your_customers + total_rival_customers)
    your_share_pct = int(round((total_your_customers / total_market) * 100))
    with st.expander("📊 Neighborhood Customer Share", expanded=False):
        st.write(
            f"You have **{total_your_customers:,} customers ({your_share_pct}%)**  \n"
            f"Active Rivals have **{total_rival_customers:,} customers ({100 - your_share_pct}%)**"
        )
        st.progress(min(1.0, max(0.0, total_your_customers / total_market)))

    if st.session_state.last_order_feedback:
        st.info(st.session_state.last_order_feedback)

    act_col1, act_col2 = st.columns(2)
    with act_col1:
        upgrade_cost = st.session_state.stage * 250
        if st.button(
            f"⬆️ Upgrade Cafe Stage ({upgrade_cost} ⭐️)",
            disabled=st.session_state.stars < upgrade_cost,
            use_container_width=True,
        ):
            st.session_state.stars -= upgrade_cost
            st.session_state.stage += 1
            st.session_state.prestige += 5
            st.session_state.player_customers += 6
            st.session_state.last_order_feedback = (
                f"🎉 Upgraded to **Stage {st.session_state.stage}** (+5 🏆 Prestige & +6 👥 Customers)!"
            )
            st.rerun()
    with act_col2:
        if st.button("🏪 Start New Cafe", use_container_width=True):
            start_new_cafe()
            st.rerun()

    with st.expander("☕ View Cafe & Progress", expanded=False):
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

    st.divider()

    st.header("👨‍🍳 Live Customer Order & Brew Mini-Game")

    if not st.session_state.menu:
        st.warning("Your menu is empty! Add a drink below to open your kitchen.")
    else:
        if st.session_state.current_customer is None:
            st.session_state.current_customer = spawn_customer()

        ticket = st.session_state.current_customer
        matching_menu = next(
            (m for m in st.session_state.menu if m["name"] == ticket["item_name"]),
            None,
        )
        if matching_menu is None:
            st.session_state.current_customer = spawn_customer()
            ticket = st.session_state.current_customer
        else:
            ticket["price"] = matching_menu["price"]
            ticket["hidden_sweet_spot"] = matching_menu["hidden_sweet_spot"]
            ticket["recipe"] = dict(matching_menu["ingredients"])

        with st.container(border=True):
            st.subheader("🧾 Order Ticket")
            st.markdown(f"**Customer:** {ticket['customer']} — _{ticket['bio']}_")
            st.markdown(f"**Wants:** `{ticket['item_name']}` (**{ticket['price']} ⭐️**)")
            recipe_badges = " + ".join(
                [
                    f"{st.session_state.pantry.get(ing, {}).get('emoji', '🌿')} {qty}x {ing}"
                    for ing, qty in ticket["recipe"].items()
                ]
            )
            st.markdown(f"**Recipe Needed:** {recipe_badges}")
            st.markdown(
                f"**Target Brew Heat:** `{ticket['target_temp']}°`  |  **Prep Finish:** `{ticket['target_style']}`"
            )

            if st.button("⏭️ Next Customer (-1 🏆, -1 👥)", use_container_width=True):
                st.session_state.prestige = max(0, st.session_state.prestige - 1)
                st.session_state.player_customers = max(
                    1, st.session_state.player_customers - 1
                )
                st.session_state.streak = 0
                st.session_state.mixing_bowl = []
                st.session_state.current_customer = spawn_customer()
                st.rerun()

            st.divider()
            st.subheader("🥣 Step 1: Toss Ingredients into Pitcher")
            pantry_keys = list(st.session_state.pantry.keys())
            btn_cols = st.columns(3)
            for idx, ing in enumerate(pantry_keys):
                info = st.session_state.pantry[ing]
                in_bowl_count = st.session_state.mixing_bowl.count(ing)
                available = info["stock"] - in_bowl_count
                with btn_cols[idx % 3]:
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
                st.warning(
                    "**In Your Pitcher:** _(Empty — tap ingredients above to build the drink!)_"
                )

            bowl_act1, bowl_act2 = st.columns(2)
            with bowl_act1:
                if st.button(
                    "🧹 Empty Pitcher",
                    use_container_width=True,
                    disabled=len(st.session_state.mixing_bowl) == 0,
                ):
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

            st.subheader("🌡️ Step 2: Dial In Brew Heat & Finish")
            chosen_temp = st.slider(
                "Brew Temperature (°)",
                min_value=10,
                max_value=100,
                value=st.session_state.brew_heat,
                step=5,
                key="brew_heat",
            )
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
                    st.session_state.pantry[ing]["stock"] = max(
                        0, st.session_state.pantry[ing]["stock"] - qty
                    )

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
                    cust_gain = 2 if cook_quality == "Masterpiece" else 1
                    if abs(price - sweet_spot) <= 2:
                        prestige_gain += 1
                        cust_gain += 1
                    st.session_state.prestige += prestige_gain
                    st.session_state.player_customers += cust_gain

                    active_rivals = [
                        c for c in st.session_state.cpus if c["owner"] != "Player" and c["customers"] > 5
                    ]
                    if active_rivals and cook_quality in ("Masterpiece", "Great"):
                        target_rival = random.choice(active_rivals)
                        target_rival["customers"] -= 1

                    st.session_state.last_order_feedback = (
                        f"✅ **{cook_quality}!** Served **{ticket['item_name']}** to {ticket['customer']} "
                        f"for **{price} ⭐️ + {tip_stars} ⭐️ tip** (+{cust_gain} 👥 Customers, Streak {st.session_state.streak}x)! — {reaction}"
                    )
                else:
                    st.session_state.streak = 0
                    st.session_state.prestige = max(0, st.session_state.prestige - 1)
                    st.session_state.player_customers = max(
                        1, st.session_state.player_customers - 1
                    )
                    active_rivals = [
                        c for c in st.session_state.cpus if c["owner"] != "Player"
                    ]
                    if active_rivals:
                        random.choice(active_rivals)["customers"] += 1

                    st.session_state.last_order_feedback = (
                        f"❌ {ticket['customer']} passed on **{ticket['item_name']}** ({price} ⭐️, -1 👥 Customer) — {reaction}"
                    )

                st.session_state.mixing_bowl = []
                st.session_state.current_customer = spawn_customer()
                st.session_state.day += 1
                if st.session_state.day % 5 == 0:
                    st.session_state.stage += 1
                simulate_cpu_day()
                st.rerun()

    st.divider()

    with st.expander("📋 Menu Pricing & New Creations", expanded=False):
        st.caption("Adjust prices and test customer reactions—discover what customers love!")

        for idx, item in enumerate(st.session_state.menu):
            m_col1, m_col2, m_col3 = st.columns([3, 2, 1])
            ing_text = ", ".join([f"{q}x {k}" for k, q in item["ingredients"].items()])
            with m_col1:
                st.markdown(f"**{item['name']}**  \n_{ing_text}_")
            with m_col2:
                new_price = st.number_input(
                    f"Price (⭐️) — {item['name']}",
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

        with st.expander("➕ Add Thing to Menu", expanded=False):
            with st.form("add_to_menu_form", clear_on_submit=True):
                new_item_name = st.text_input(
                    "New Item Name", placeholder="e.g., Cinnamon Berry Cold Brew"
                )
                selected_ings = st.multiselect(
                    "Pick Ingredients (1 unit each)",
                    options=list(st.session_state.pantry.keys()),
                    default=["Coffee Beans", "Oat Milk"],
                )
                new_item_price = st.number_input(
                    "Set Menu Price (⭐️)",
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
                    elif any(
                        m["name"].lower() == clean_name.lower() for m in st.session_state.menu
                    ):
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
                        st.success(
                            f"Added **{clean_name}** to your menu at **{int(new_item_price)} ⭐️**!"
                        )
                        st.rerun()

    with st.expander("🧺 Ingredient Pantry & Market", expanded=False):
        ing_cols = st.columns(3)
        for idx, (ing_name, info) in enumerate(st.session_state.pantry.items()):
            with ing_cols[idx % 3]:
                st.markdown(f"**{info['emoji']} {ing_name}**")
                st.write(f"Stock: **{info['stock']}** | Cost: **{info['cost']} ⭐️**")
                if st.button(f"Buy +5 ({info['cost'] * 5} ⭐️)", key=f"buy_ing_{idx}"):
                    total_cost = info["cost"] * 5
                    if st.session_state.stars >= total_cost:
                        st.session_state.stars -= total_cost
                        st.session_state.pantry[ing_name]["stock"] += 5
                        st.rerun()
                    else:
                        st.warning("Not enough ⭐️ Stars!")

    with st.expander("🏆 Rival Cafes (4 CPU Competitors)", expanded=False):
        st.caption(
            f"Your Cafe Customers: **{st.session_state.player_customers:,}**  |  "
            f"Total With Acquired Cafes: **{total_your_customers:,}**  |  "
            f"Rival Cafes Combined: **{total_rival_customers:,}**"
        )
        cpu_cols = st.columns(2)
        for idx, cpu in enumerate(st.session_state.cpus):
            with cpu_cols[idx % 2]:
                with st.container(border=True):
                    st.markdown(f"**{cpu['name']}**")
                    st.write(
                        f"👥 Customers: **{cpu['customers']:,}**  |  "
                        f"⭐️ Stars: **{cpu['stars']:,}**  |  "
                        f"🏆 Prestige: **{cpu['prestige']}**"
                    )
                    st.caption(f"📈 Popularity: {cpu['popularity']}%")
                    if cpu["owner"] == "Player":
                        st.success(
                            f"✅ Owned by You (+{cpu['customers']:,} 👥 Customers & daily ⭐️ dividends)"
                        )
                    else:
                        buyout_cost = calculate_cpu_buyout_price(cpu)
                        if st.button(
                            f"Buy Rival ({buyout_cost:,} ⭐️)",
                            key=f"buy_cpu_{idx}",
                            use_container_width=True,
                        ):
                            if st.session_state.stars >= buyout_cost:
                                st.session_state.stars -= buyout_cost
                                st.session_state.cpus[idx]["owner"] = "Player"
                                st.session_state.prestige += 10
                                st.session_state.last_order_feedback = (
                                    f"🏢 Acquired **{cpu['name']}**! (+{cpu['customers']:,} 👥 Customers & +10 🏆 Prestige)"
                                )
                                st.rerun()
                            else:
                                st.warning(f"Need {buyout_cost:,} ⭐️!")