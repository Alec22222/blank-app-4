# Standard library imports for handling dates/times
import datetime

# Third-party library imports for data manipulation and the web UI
import pandas as pd  # Imported for creating and managing tabular data (DataFrames)
import streamlit as st  # Imported to build and render the interactive web application interface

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


# Callback function that runs right after the CSV download is triggered
def claim_stars_and_reset():
    st.session_state.stars += st.session_state.UUID * 100
    st.toast(
        f"you have been givein ⭐️{st.session_state.UUID * 100} stars",
        duration="long",
    )
    st.session_state.pandas_data = []
    st.session_state.Data_for_map = []
    st.session_state.df = None
    st.session_state.UUID = 0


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
    # 3. ADD NEW (FORM INPUT) - NOW INSIDE TAB 1
    # ==============================================================================

    # Display the section header for the data submission form
    st.header("add a Submission for ⭐️100")

    # Wrap input widgets in st.form so the app waits until the user clicks Submit
    with st.form("git_plant_info_form"):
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
        st.session_state.do_not_do = False

        # Get today's date from the system clock and format it as MM/DD/YYYY
        ObservationDate = datetime.datetime.now().strftime("%m/%d/%Y")

        # Increment the unique ID counter and build a dictionary for the new submission row
        if not st.session_state.do_not_do:
            st.session_state.UUID += 1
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
            }

        # Append the new dictionary entry to the session state list
        if not st.session_state.do_not_do:
            st.session_state.pandas_data.append(new)

    # ==============================================================================
    # 4. DATA TABLE, MAP & CSV DOWNLOAD - NOW INSIDE TAB 1
    # ==============================================================================

    # Display the table, map, and CSV export options once at least one submission exists
    if st.session_state.pandas_data:
        # Collect all dictionary keys to disable cell editing while still allowing row add/delete
        clolum_names = []
        for key in st.session_state.pandas_data[0]:
            clolum_names.append(key)

        # Build the DataFrame from the current list of submissions
        st.session_state.df = pd.DataFrame(st.session_state.pandas_data)

        # Store the updated DataFrame directly back into st.session_state.df when rows are added/deleted
        st.session_state.df = st.data_editor(
            st.session_state.df, num_rows="delete", disabled=clolum_names
        )

        # Sync st.session_state.pandas_data and UUID if any rows were deleted in st.session_state.df
        if (
            st.session_state.df.to_dict(orient="records")
            != st.session_state.pandas_data
        ):
            st.session_state.pandas_data = st.session_state.df.to_dict(
                orient="records"
            )
            st.session_state.UUID = len(st.session_state.pandas_data)
            st.rerun()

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

        # Prepare CSV bytes if data exists, otherwise pass an empty string while disabled
        csv_data = (
            st.session_state.df.to_csv(index=False).encode("utf-8")
            if st.session_state.df is not None and not st.session_state.df.empty
            else ""
        )

        # Download button that saves cafe_game_data.csv and triggers the star reward callback
        st.download_button(
            label="download csv and git stars!",
            data=csv_data,
            file_name="cafe_game_data.csv",
            mime="text/csv",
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