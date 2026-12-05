# Standard library imports for handling dates/times, byte streams, base64 decoding, and ZIP archives
import base64
import datetime
import io
import zipfile

# Third-party library imports for data manipulation and the web UI
import pandas as pd  # Imported for creating and managing tabular data (DataFrames)
import streamlit as st  # Imported to build and render the interactive web application interface
import streamlit.components.v1 as components  # Imported for custom HTML/JS front/rear camera capture

# ==============================================================================
# 1. APP CONFIGURATION & SESSION STATE INITIALIZATION
# ==============================================================================

# Configure the browser tab's title and favicon. Must be the first Streamlit command.
st.set_page_config(page_title="Cafe Game", page_icon="🕹")

# Initialize session state variables so data persists across Streamlit reruns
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
# Store captured/uploaded image bytes keyed by their generated filename
if "uploaded_images" not in st.session_state:
    st.session_state.uploaded_images = {}
# Store the latest photo captured from the custom Front/Rear camera widget
if "custom_camera_bytes" not in st.session_state:
    st.session_state.custom_camera_bytes = None
if "custom_camera_id" not in st.session_state:
    st.session_state.custom_camera_id = None

# Callback function that runs right after the ZIP download is triggered
def claim_stars_and_reset():
    earned = st.session_state.UUID * 100
    st.session_state.stars += earned
    st.toast(
        f"you have been givein ⭐️{earned} stars",
        duration="long",
    )
    st.session_state.pandas_data = []
    st.session_state.Data_for_map = []
    st.session_state.df = None
    st.session_state.UUID = 0
    st.session_state.uploaded_images = {}
    st.session_state.custom_camera_bytes = None
    st.session_state.custom_camera_id = None

# Helper function to bundle cafe_game_data.csv and all captured/uploaded photos into one ZIP
def create_submission_zip(df, images_dict):
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # Write the CSV table at the root of the ZIP archive
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        zf.writestr("cafe_game_data.csv", csv_bytes)

        # Write each captured/uploaded image inside an images/ folder in the ZIP
        for filename, img_bytes in images_dict.items():
            zf.writestr(f"images/{filename}", img_bytes)

    zip_buffer.seek(0)
    return zip_buffer.getvalue()

# Helper component rendering an HTML5 camera with Front/Rear toggle (no extra pip packages needed)
def front_rear_camera_widget(facing_mode="environment"):
    html_code = f"""
    <div style="font-family: sans-serif; border: 1px solid #444; border-radius: 10px; padding: 12px; background: #1e1e1e; color: white;">
        <div style="display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap;">
            <button id="startBtn" type="button" style="padding: 8px 14px; border-radius: 6px; border: none; background: #2e7d32; color: white; font-weight: bold; cursor: pointer;">
                📷 Start Camera
            </button>
            <button id="snapBtn" type="button" disabled style="padding: 8px 14px; border-radius: 6px; border: none; background: #1976d2; color: white; font-weight: bold; cursor: pointer; opacity: 0.5;">
                📸 Capture Photo
            </button>
            <button id="stopBtn" type="button" disabled style="padding: 8px 14px; border-radius: 6px; border: none; background: #c62828; color: white; font-weight: bold; cursor: pointer; opacity: 0.5;">
                ⏹ Stop
            </button>
        </div>
        <p id="statusMsg" style="font-size: 13px; color: #ccc; margin: 4px 0 8px 0;">
            Selected lens: <b>{"Rear (Environment)" if facing_mode == "environment" else "Front (Selfie)"}</b>. Click "Start Camera" to begin.
        </p>
        <video id="video" autoplay playsinline style="width: 100%; max-height: 320px; border-radius: 8px; background: #000; display: none;"></video>
        <canvas id="canvas" style="display: none;"></canvas>
        <img id="preview" style="width: 100%; max-height: 320px; object-fit: contain; border-radius: 8px; margin-top: 8px; display: none;" />
    </div>

    <script>
        const video = document.getElementById('video');
        const canvas = document.getElementById('canvas');
        const preview = document.getElementById('preview');
        const startBtn = document.getElementById('startBtn');
        const snapBtn = document.getElementById('snapBtn');
        const stopBtn = document.getElementById('stopBtn');
        const statusMsg = document.getElementById('statusMsg');
        let currentStream = null;

        function stopStream() {{
            if (currentStream) {{
                currentStream.getTracks().forEach(track => track.stop());
                currentStream = null;
            }}
            video.style.display = 'none';
            snapBtn.disabled = true;
            snapBtn.style.opacity = '0.5';
            stopBtn.disabled = true;
            stopBtn.style.opacity = '0.5';
        }}

        startBtn.onclick = async () => {{
            stopStream();
            statusMsg.textContent = "Requesting camera access...";
            try {{
                const constraints = {{
                    video: {{
                        facingMode: {{ ideal: "{facing_mode}" }},
                        width: {{ ideal: 1280 }},
                        height: {{ ideal: 720 }}
                    }},
                    audio: false
                }};
                currentStream = await navigator.mediaDevices.getUserMedia(constraints);
                video.srcObject = currentStream;
                video.style.display = 'block';
                preview.style.display = 'none';
                snapBtn.disabled = false;
                snapBtn.style.opacity = '1';
                stopBtn.disabled = false;
                stopBtn.style.opacity = '1';
                statusMsg.textContent = "Camera active! Frame the plant and click Capture Photo.";
            }} catch (err) {{
                statusMsg.textContent = "Camera error: " + err.message + " (Ensure browser camera permission is allowed).";
            }}
        }};

        snapBtn.onclick = () => {{
            if (!currentStream) return;
            canvas.width = video.videoWidth || 640;
            canvas.height = video.videoHeight || 480;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            const dataUrl = canvas.toDataURL('image/jpeg', 0.9);
            preview.src = dataUrl;
            preview.style.display = 'block';
            stopStream();
            statusMsg.textContent = "Photo captured! Ready to submit below.";

            // Send the captured base64 image back to Streamlit via query params / parent window message
            window.parent.postMessage({{
                isStreamlitMessage: true,
                type: "streamlit:setComponentValue",
                value: dataUrl
            }}, "*");
        }};

        stopBtn.onclick = () => {{
            stopStream();
            statusMsg.textContent = "Camera stopped.";
        }};
    </script>
    """
    return components.html(html_code, height=430)

# ==============================================================================
# 2. TABS LAYOUT
# ==============================================================================

tab1, tab2 = st.tabs(["Git more stars", "Play Cafe Game"])

with tab1:
    # Display the main title and an introductory overview of the application
    st.title("🕹 Cafe Game")

    cl1, cl2, cl3, cl4 = st.columns(4)

    st.markdown(
        """ This app will take a picture and uplod it to 
    [bugwood.org](https://bugwood.org) through [Edd Maps](https://eddmaps.org). 
    Edd maps is doing what this app is doing but Edd maps is not fun so we are 
    going to gamify it and :rainbow[make it fun!] """
    )

    cl1.info(f"⭐️{st.session_state.stars}")

    # Display a medium-sized section header titled "how to use"
    st.header("how to use")

    # Display instructional text explaining how the user earns points and how submissions are verified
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

    # ==============================================================================
    # 3. ADD NEW (FORM INPUT + FRONT/REAR CAMERA OR FILE UPLOAD) - INSIDE TAB 1
    # ==============================================================================

    st.header("add a Submission for ⭐️100")

    # Place photo capture/upload outside st.form so toggling Front/Rear lens updates immediately
    st.subheader("Plant Photo (Required)")
    photo_source = st.radio(
        "Choose how to add your plant photo:",
        [
            "Front / Rear Camera Toggle",
            "Standard Streamlit Camera",
            "Upload an Image File",
        ],
        horizontal=True,
    )

    captured_photo = None
    uploaded_photo = None

    if photo_source == "Front / Rear Camera Toggle":
        lens_choice = st.radio(
            "Select Camera Lens:",
            ["Rear Camera (Environment)", "Front Camera (Selfie)"],
            horizontal=True,
        )
        facing_mode = (
            "environment" if "Rear" in lens_choice else "user"
        )
        # Render custom HTML5 camera with chosen facingMode; returns dataUrl if captured
        cam_result = front_rear_camera_widget(facing_mode=facing_mode)

        # Fallback manual sync if component return value is a base64 image string
        if isinstance(cam_result, str) and cam_result.startswith("data:image/jpeg;base64,"):
            b64_str = cam_result.split(",", 1)[1]
            st.session_state.custom_camera_bytes = base64.b64decode(b64_str)

        # Also offer standard camera fallback notice in case browser blocks iframe postMessage
        if st.session_state.custom_camera_bytes is not None:
            st.success("✅ Custom camera photo captured and ready for submission!")

    elif photo_source == "Standard Streamlit Camera":
        captured_photo = st.camera_input("Take a picture of the plant")

    else:
        uploaded_photo = st.file_uploader(
            "Upload a picture of the plant",
            type=["jpg", "jpeg", "png"],
            help="Attach a clear photo of the observed plant for verification.",
        )

    # Wrap text/dropdown inputs in st.form so the app waits until the user clicks Submit
    with st.form("git_plant_info_form", clear_on_submit=True):
        # Create a single-line text box for the user to type their name
        Reporter = st.text_input("enter yore name")

        # Create a dropdown menu for the organization or entity type that owns the report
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

        # Define a list of common names for invasive or notable plant species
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

        # Define a parallel list of Latin scientific names matching plant_names by index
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

        # Initialize ScientificName as None before searching for a match
        ScientificName = None

        # Create a dropdown menu populated with the common plant names
        CommonName = st.selectbox("slect plant CommonName", plant_names)

        # Loop through every index position in plant_names to find the matching scientific name
        for i in range(len(plant_names)):
            if plant_names[i] == CommonName:
                ScientificName = plant_scientific[i]
            else:
                continue

        # Create radio buttons so the user can choose whether the plant was Detected or Undetected
        OccurrenceStatus = st.radio(
            "slect Occurrence Status", ["Detected", "Undetected"]
        )

        # Create a dropdown menu containing all 50 US states for the user to select their location
        State = st.selectbox(
            "slect the state you are in",
            [
                "Alabama",
                "Alaska",
                "Arizona",
                "Arkansas",
                "California",
                "Colorado",
                "Connecticut",
                "Delaware",
                "Florida",
                "Georgia",
                "Hawaii",
                "Idaho",
                "Illinois",
                "Indiana",
                "Iowa",
                "Kansas",
                "Kentucky",
                "Louisiana",
                "Maine",
                "Maryland",
                "Massachusetts",
                "Michigan",
                "Minnesota",
                "Mississippi",
                "Missouri",
                "Montana",
                "Nebraska",
                "Nevada",
                "New Hampshire",
                "New Jersey",
                "New Mexico",
                "New York",
                "North Carolina",
                "North Dakota",
                "Ohio",
                "Oklahoma",
                "Oregon",
                "Pennsylvania",
                "Rhode Island",
                "South Carolina",
                "South Dakota",
                "Tennessee",
                "Texas",
                "Utah",
                "Vermont",
                "Virginia",
                "Washington",
                "West Virginia",
                "Wisconsin",
                "Wyoming",
            ],
        )

        # Create a text input box for the user to type the name of their county
        County = st.text_input("enter the name of the conty that you are in")

        # Create numeric inputs for GPS coordinates and a dropdown for uncertainty radius in meters
        Latitude_Decimal = st.number_input("Enter your Latitude", value=None)
        Longitude_Decimal = st.number_input("Enter your Longitude", value=None)
        CoordinateUncertaintyInMeters = st.selectbox(
            "Enter your Coordinate Uncertainty In Meters", range(1, 14)
        )

        # Render the submit button at the bottom of the form
        submitted = st.form_submit_button("submit")

    # Execute this block only when the form's Submit button is clicked
    if submitted:
        # Determine active image bytes depending on selected source
        active_bytes = None
        orig_name = "plant_capture.jpg"

        if photo_source == "Front / Rear Camera Toggle" and st.session_state.custom_camera_bytes is not None:
            active_bytes = st.session_state.custom_camera_bytes
            orig_name = "custom_camera.jpg"
        elif photo_source == "Standard Streamlit Camera" and captured_photo is not None:
            active_bytes = captured_photo.getvalue()
            orig_name = captured_photo.name
        elif photo_source == "Upload an Image File" and uploaded_photo is not None:
            active_bytes = uploaded_photo.getvalue()
            orig_name = uploaded_photo.name

        if active_bytes is None:
            st.warning("Please take a photo or upload an image before submitting!")
        else:
            st.session_state.do_not_do = False

            # Get today's date from the system clock and format it as MM/DD/YYYY
            ObservationDate = datetime.datetime.now().strftime("%m/%d/%Y")

            # Increment the unique ID counter and build a dictionary for the new submission row
            st.session_state.UUID += 1

            # Create a unique filename to link the image to this row in the CSV and ZIP
            safe_filename = f"UUID_{st.session_state.UUID}_{orig_name}"
            st.session_state.uploaded_images[safe_filename] = active_bytes

            # Reset custom camera buffer after saving so the next entry requires a fresh photo
            st.session_state.custom_camera_bytes = None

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
                "ImageFileName": safe_filename,
            }

            # Append the new dictionary entry to the session state list
            st.session_state.pandas_data.append(new)
            st.success(f"Submission #{st.session_state.UUID} added with photo `{safe_filename}`!")

    # ==============================================================================
    # 4. DATA TABLE, IMAGE PREVIEW, MAP & ZIP DOWNLOAD - INSIDE TAB 1
    # ==============================================================================

    if st.session_state.pandas_data:
        clolum_names = list(st.session_state.pandas_data[0].keys())

        # Build the DataFrame from the current list of submissions
        st.session_state.df = pd.DataFrame(st.session_state.pandas_data)

        # Store the updated DataFrame directly back into st.session_state.df when rows are deleted
        st.session_state.df = st.data_editor(
            st.session_state.df, num_rows="delete", disabled=clolum_names
        )

        # Sync st.session_state.pandas_data, UUID, and uploaded_images if rows were deleted
        if (
            st.session_state.df.to_dict(orient="records")
            != st.session_state.pandas_data
        ):
            st.session_state.pandas_data = st.session_state.df.to_dict(
                orient="records"
            )
            st.session_state.UUID = len(st.session_state.pandas_data)
            valid_files = {
                row["ImageFileName"] for row in st.session_state.pandas_data
            }
            st.session_state.uploaded_images = {
                k: v
                for k, v in st.session_state.uploaded_images.items()
                if k in valid_files
            }
            st.rerun()

        # Display thumbnails of all attached photos for the current batch
        if st.session_state.uploaded_images:
            st.subheader("Attached Plant Photos")
            img_cols = st.columns(3)
            for idx, (fname, img_bytes) in enumerate(
                st.session_state.uploaded_images.items()
            ):
                with img_cols[idx % 3]:
                    st.image(img_bytes, caption=fname, use_container_width=True)

        # Display the map section header and plot submitted coordinates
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

        # Display the DataFrame formatted as raw CSV text
        st.code(st.session_state.df.to_csv(index=False), language="csv")

    # Prepare ZIP archive bytes (CSV + images/) if data exists, otherwise pass empty bytes
    zip_data = (
        create_submission_zip(
            st.session_state.df, st.session_state.uploaded_images
        )
        if st.session_state.df is not None and not st.session_state.df.empty
        else b""
    )

    # Download button that saves cafe_game_submissions.zip and triggers the star reward callback
    st.download_button(
        label="download zip (csv + photos) and git stars!",
        data=zip_data,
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