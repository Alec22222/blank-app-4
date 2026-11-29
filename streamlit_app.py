# Standard library imports for handling dates/times and generating random numbers
import datetime
import time 
# import random # Currently commented out; would be used if random numbers were needed later

# Third-party library imports for data visualization, numerical operations, data manipulation, and the web UI
import io # Imported for building interactive charts and visualizations
import csv # Imported for numerical computing and array operations
import pandas as pd # Imported for creating and managing tabular data (DataFrames)
import streamlit as st # Imported to build and render the interactive web application interface


if 'stars' not in st.session_state:
    st.session_state.stars = 0

cl1,cl2,cl3,cl4 = st.columns(4)
tab1,tab2 = st.tabs(['Git more stars','Play Cafe Game']) 

with tab1:
    # ==============================================================================
    # 1. APP CONFIGURATION & HEADER
    # ==============================================================================

    # Configure the browser tab's title and favicon. Must be the first Streamlit command.
    st.set_page_config(page_title="Cafe Game", page_icon="🕹")

    # Display the main title and an introductory overview of the application
    st.title("🕹 Cafe Game")

    # Render a multi-line Markdown block containing clickable links to Bugwood.org and EDDMapS,
    # plus rainbow-colored text styling provided by Streamlit's Markdown syntax
    cl1,cl2,cl3,cl4 = st.columns(4)



    st.markdown( """ This app will take a picture and uplod it to 
    [bugwood.org](https://bugwood.org) through [Edd Maps](https://eddmaps.org). 
    Edd maps is doing what this app is doing but Edd maps is not fun so we are 
    going to gamify it and :rainbow[make it fun!] """ )


    cl1.info(f'⭐️{st.session_state.stars}')
    # st.text(str(st.session_state.ponts))

    # Display a medium-sized section header titled "how to use"
    st.header('how to use')

    # Display instructional text explaining how the user earns points and how submissions are verified
    st.markdown('''go to add a Submission for ⭐️100. enter the promts and continue 
    do not worry all this data is chacked by hand. to play the game shwich the tab to 'Play Cafe Game' ''')

    st.header('cafe state')
    # st.image('https://thumb.wikimedia.org/wikipedia/commons/thumb/8/89/Caf%C3%A9_con_leche.jpg/1920px-Caf%C3%A9_con_leche.jpg')
    if st.session_state.stars < 500:
        st.image('images/cafe_bad.jpg')
    elif st.session_state.stars < 1000:
        st.image('images/cafe_basic.jpg')
    elif st.session_state.stars < 1500:
        st.image('images/cafe_cozy.jpg')
    elif st.session_state.stars < 2000:
        st.image('images/cafe_great.jpg')
    else: 
        st.image('images/cafe_best.jpg')


    # ==============================================================================
    # 3. ADD A NEW TICKET (FORM INPUT)
    # ==============================================================================

    # Display the section header for the data submission form
    st.header("add a Submission for ⭐️100")

    # Wrap input widgets in `st.form` so the app waits until the user clicks "Submit"
    # rather than rerunning the script on every keystroke or dropdown change.
    if 'Data_for_map' not in st.session_state:
        st.session_state.Data_for_map = []
    if 'pandas_data' not in st.session_state:
        st.session_state.pandas_data = []
    if 'UUID' not in st.session_state:
        st.session_state.UUID = 0
    with st.form("git_plant_info_form"):
        
        # Placeholder variable for an image (currently commented out and unused)
        # imige = 'None'
        
        # Create a single-line text box for the user to type their name and store it in `Reporter`
        Reporter = st.text_input('enter yore name ')
        
        # Create a dropdown menu allowing the user to select the organization or entity type that owns the report
        ReportOwnershipID = st.selectbox('put in yore ReportOwnershipID (If known, the owner of the data)',['Unknown','Herbarium/Literature/Museum', 'Federal Agency', 'State Agency', 'County Government', 'Joint Federal/State/County', 
                                                                        'City Government', 'Tribal Government', 'Municipality', 'University', 'Non-profit', 
                                                                        'Not-for-profit', 'Private Group', 'Regulating Authority', 'Special' 'Interest Group',
                                                                        'Individual Growers/Crop Consultants/Other Professional', 'General Public'])
        
        # Define a list of common names for invasive or notable plant species
        plant_names = ['Chinese privet','Japanese honeysuckle','English Ivy','Sacred bamboo','Mimosa tree', 'Tree of heaven','Princess Tree','Bradford Pear','Multiflora rose','leatherleaf mahonia']
        
        # Define a parallel list of Latin scientific names corresponding by index position to `plant_names`
        plant_scientific = ['Ligustrum sinense', 'Lonicera japonica','Hedera helix','Nandina domestica','Albizia julibrissin' ,'Ailanthus altissima','Paulownia tomentosa','Pyrus calleryana','Rosa multiflora','Mahonia bealei']
        
        # Initialize `ScientificName` as None before searching for a match
        ScientificName = None
        
        # Create a dropdown menu populated with the common plant names and save the user's choice in `CommonName`
        CommonName = st.selectbox('slect plant CommonName',plant_names)
        
        # Loop through every index position in the `plant_names` list to find the selected plant
        for i in range(len(plant_names)):
            # Check if the plant name at the current index `i` matches what the user picked in `CommonName`
            if plant_names[i] == CommonName:
                # Assign the matching Latin name from the same index `i` in `plant_scientific`
                ScientificName = plant_scientific[i]
            # If it does not match, skip to the next iteration of the loop
            else:
                continue
                
        # Create radio buttons so the user can choose whether the plant was "Detected" or "Undetected"
        OccurrenceStatus = st.radio('slect Occurrence Status',['Detected', 'Undetected']) # ['Detected', 'Undetected']
        
        # Create a dropdown menu containing all 50 US states for the user to select their location
        State = st.selectbox('slect the state you are in',["Alabama", "Alaska", "Arizona", "Arkansas", "California", 
                                                        "Colorado", "Connecticut", "Delaware", "Florida", "Georgia", 
                                                        "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", 
                                                        "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", 
                                                        "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", 
                                                        "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
                                                        "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", 
                                                        "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", 
                                                        "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia",
                                                            "Washington", "West Virginia", "Wisconsin", "Wyoming"])
        
        # Create a text input box for the user to type the name of their county
        County = st.text_input('enter the name of the conty that you are in')
        
        # Hardcode placeholder values for latitude, longitude, and GPS accuracy in meters
        Latitude_Decimal = st.number_input('Enter your Latitude',value=None)
        Longitude_Decimal = st.number_input('Enter your Longitude',value=None)
        CoordinateUncertaintyInMeters = st.selectbox('Enter your Coordinate Uncertainty In Meters',range(1,14))

        # st.text(Reporter != None or County == None or Latitude_Decimal == None or Longitude_Decimal == None)
        # Render the submit button at the bottom of the form; `submitted` becomes True when clicked
        submitted = st.form_submit_button('submit')

    # Execute this block only when the form's Submit button is clicked
    if submitted:
        # if Reporter == '' or County == '' or Latitude_Decimal == '' or Longitude_Decimal == '':
        #     st.error('pless make ALL inputs filed out')
        # else:
            
            # Get today's date from the system clock and format it as MM/DD/YYYY (e.g., 11/15/2026)
            ObservationDate = datetime.datetime.now().strftime("%m/%d/%Y")
            
            # Reference comment listing all EDDMapS schema columns intended for the final DataFrame:
            # Reporter ReportOwnershipID ScientificName CommonName RecordBasis UUID OccurrenceStatus ManagementStatus ObservationDate Country State County Latitude_Decimal Longitude_Decimal NADatum CoordinateUncertaintyInMeters
            
            st.session_state.UUID += 1
            
            new = {
                "UUID": 'st.session_state.UUID', # Placeholder string for the Universally Unique Identifier
                "Reporter": Reporter, # Name entered by the user
                "ReportOwnershipID": ReportOwnershipID, # Selected data ownership categoryr
                # New tickets default to "Open"
                "ScientificName": ScientificName, # Matched Latin species name
                "CommonName": CommonName, # Selected common plant name
                "RecordBasis":'Still Image', # Indicates the observation is backed by a photograph
                'OccurrenceStatus':OccurrenceStatus, # Whether the species was Detected or Undetected
                'ManagementStatus':'None', # Default management status value
                'ObservationDate':ObservationDate, # Formatted date when the form was submitted
                'Country':'USA', # Hardcoded country value
                'State':State, # Selected US state
                'County':County, # County name entered by the user
                'Latitude_Decimal':Latitude_Decimal, # Latitude coordinate value
                'Longitude_Decimal':Longitude_Decimal, # Longitude coordinate value
                'NADatum':'WSG84', # Spatial reference datum string
                'CoordinateUncertaintyInMeters':CoordinateUncertaintyInMeters, # Coordinate accuracy radius in meters
            }

            is_error = False
            # if new not in st.session_state.pandas_data:
            new["UUID"] = st.session_state.UUID
            st.session_state.pandas_data.append(new)    
            # else:
            #     st.error('can not make duplucits')
            #     is_error = True
            
            # Create a single-row pandas DataFrame containing all the collected form inputs and default metadata fields
            df = pd.DataFrame(st.session_state.pandas_data)

            
            st.dataframe(df)    
            
            new = {"LAT":Latitude_Decimal,
                "LON":Longitude_Decimal,
                'Size':CoordinateUncertaintyInMeters
                }
            if not is_error:
                st.session_state.Data_for_map.append(new)
            
            map_df = pd.DataFrame(st.session_state.Data_for_map)
            st.header('plots of cordunts')
        
            try:
                st.map(map_df,size = 'Size')    
            except st.errors.StreamlitAPIException:
                st.error('not valeid cordunts')
            
            # 1. Initialize session state list if it doesn't exist
            if "listCVS" not in st.session_state:
                st.session_state.listCVS = []

            # 2. Define the column headers
            headers = [
                "UUID",
                "Reporter",
                "ReportOwnershipID",
                "ScientificName",
                "CommonName",
                "MediaType",
                "OccurrenceStatus",
                "StatusNote",
                "ObservationDate",
                "Country",
                "State",
                "County",
                "Latitude_Decimal",
                "Longitude_Decimal",
                "CoordinateUncertaintyInMeters",
            ]

            # 3. Safely format the row using Python's csv module (handles commas inside values automatically)
            if not is_error:
                row_data = [
                    st.session_state.UUID,
                    Reporter,
                    ReportOwnershipID,
                    ScientificName,
                    CommonName,
                    "Still Image",
                    OccurrenceStatus,
                    "None",
                    ObservationDate,
                    "USA",
                    State,
                    County,
                    Latitude_Decimal,
                    Longitude_Decimal,
                    CoordinateUncertaintyInMeters,
                ]

            output = io.StringIO()
            writer = csv.writer(output, lineterminator="")
            writer.writerow(row_data)
            new_csv_row = output.getvalue()

            st.session_state.listCVS.append(new_csv_row)

            # 4. Combine headers and all saved rows
            header_line = ",".join(headers)
            body_lines = "\n".join(st.session_state.listCVS)
            CVS = f"{header_line}\n{body_lines}" if st.session_state.listCVS else header_line

            # 5. Display the preview and provide a download button
            st.header("CSV Sample")
            st.code(CVS, language="csv")

            

            
    
        
    if st.button('downlode',disabled=st.session_state.UUID == 0):
        with st.spinner('downlodeing...',):
            time.sleep(1)

            st.session_state.pandas_data = []
            st.session_state.Data_for_map = []
            st.session_state.listCVS = []
            
            st.session_state.stars += st.session_state.UUID * 100
            st.badge("doun", icon="✅", color="green")
            st.text(f'you have been  givein ⭐️{st.session_state.UUID * 100} stars')
            st.session_state.UUID = 0

            st.button('OK')

with tab2:
    st.title("🕹 Cafe Game")
    cl1,cl2,cl3,cl4 = st.columns(4)
    cl1.info(f"⭐️{st.session_state.stars}")
    st.header('cafe state')
    # st.image('https://thumb.wikimedia.org/wikipedia/commons/thumb/8/89/Caf%C3%A9_con_leche.jpg/1920px-Caf%C3%A9_con_leche.jpg')
    if st.session_state.stars < 500:
        st.image('images/cafe_bad.jpg')
    elif st.session_state.stars < 1000:
        st.image('images/cafe_basic.jpg')
    elif st.session_state.stars < 1500:
        st.image('images/cafe_cozy.jpg')
    elif st.session_state.stars < 2000:
        st.image('images/cafe_great.jpg')
    else: 
        st.image('images/cafe_best.jpg')
    

            

    


