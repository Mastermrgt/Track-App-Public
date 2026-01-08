import streamlit as st
import pandas as pd
from database import get_worksheet

# --- 🔒 THE GATEKEEPER CHECK ---
if not st.session_state.get("authentication_status"):
    st.info("🚫 Please log in from the Home page first.")
    st.stop()

# --- 1. SETUP PAGE ---
st.set_page_config(page_title="Enter Results", page_icon="🏃‍♀️‍➡️")
st.title("Viterbo Track & Field: Enter Results 🏃‍♀️‍➡️")

# --- 2. DEFINE THE LOADING FUNCTION (The "Easy Way") ---
@st.cache_data(ttl=60)
def load_roster():
    # Look how much cleaner this is!
    worksheet = get_worksheet("Roster")
    data = worksheet.get_all_records()
    return pd.DataFrame(data)

# --- 3. DISPLAY THE DATA ---
try:
    df_roster = load_roster()
    
    # SAFETY CHECK: Make sure the sheet isn't empty
    if not df_roster.empty:
        st.subheader("Log Meet Performance")
        
        # Create a clean display name
        df_roster["Display Name"] = df_roster["Name"] + " (" + df_roster["Group"] + ")"
        
         # A. Select Athlete
        athlete_selection = st.selectbox("Select an athlete", df_roster["Display Name"])
        
        # Find the hidden Username for this athlete
        # We filter the dataframe to find the row matching the name
        athlete_row = df_roster[df_roster["Display Name"] == athlete_selection].iloc[0]
        athlete_username = athlete_row["Username"] # Crucial: Uses our new ID system

        # 1. Select the Season
        season = st.selectbox("Season", ["Outdoor", "Indoor"])

        # Map events to their default units
        event_units = {
            # Sprints & Hurdles (Time)
            "60m": "Seconds", "100m": "Seconds", "200m": "Seconds", 
            "400m": "Seconds", "400m Hurdles": "Seconds",
            
            # Distance (Time)
            "800m": "Minutes", "1500m": "Minutes", "Mile": "Minutes", 
            "3000m": "Minutes", "5000m": "Minutes", "10000m": "Minutes",
            
            # Jumps & Throws (Distance/Height)
            "High Jump": "Meters", "Long Jump": "Meters", 
            "Shot Put": "Meters", "Discus": "Meters", "Triple Jump": "Meters"
        }

        # 2. Define the Lists
        indoor_events = [
            "60m", "200m", "400m", "800m", "Mile", "3000m",
            "60m Hurdles", "4x400m Relay",
            "High Jump", "Pole Vault", "Long Jump", "Triple Jump",
            "Shot Put", "Weight Throw"
        ]

        outdoor_events = [
            "100m", "200m", "400m", "800m", "1500m", "5000m", "10000m",
            "100m Hurdles", "110m Hurdles", "400m Hurdles", "3000m Steeplechase",
            "4x100m Relay", "4x400m Relay",
            "High Jump", "Pole Vault", "Long Jump", "Triple Jump",
            "Shot Put", "Discus", "Javelin", "Hammer Throw"
]

            
        # B. Enter Details
        col1, col2 = st.columns(2)
        with col1:
            Date = st.date_input("Date")
            Meet_Name = st.text_input("Meet Name")
            if season == "Indoor":
                Event = st.selectbox("Select an Event", indoor_events)
                
            if season == "Outdoor":
                Event = st.selectbox("Select an Event", outdoor_events)
        
        with col2:
            # The "Mark" handles minutes:seconds logic below
            Mark = st.text_input("Result (Time/Dist/Height)", placeholder="e.g. 10.5 or 4:15")
            Place = st.number_input("Place", step=1, min_value=1)

            # 1. Define the Options
            unit_options = ["Seconds", "Minutes", "Meters"]

            # 2. Look up the default unit string (Default to "Seconds" if event not found)
            #    e.g., if Event is "100m", this returns "Seconds"
            default_unit_string = event_units.get(Event, "Seconds")

            # 3. Find the index of that string in our options list
            #    e.g., unit_options.index("Seconds") -> 0
            default_index = unit_options.index(default_unit_string)

            # 4. Create the selectbox with the smart default
            Unit = st.selectbox("Units", unit_options, index=default_index)

        


        with st.form("entry_form"):
           

            # Adding updated event lists and adding season switching

            

            
                
            submitted = st.form_submit_button("Save Result")

        if submitted:
            # 1. Handle Time Parsing (Minutes -> Seconds)
            # If coach enters "4:30", we convert to 270 seconds
            if ":" in Mark:
                try:
                    parts = Mark.split(":")
                    # minutes * 60 + seconds
                    numeric_mark = float(parts[0]) * 60 + float(parts[1])
                except ValueError:
                    st.error("❌ Invalid time format. Use M:SS (e.g. 4:15)")
                    st.stop()
            else:
                try:
                    numeric_mark = float(Mark)
                except ValueError:
                    st.error("❌ Result must be a number (e.g. 10.5).")
                    st.stop()

            # 2. Save to Google Sheets
            try:
                results_sheet = get_worksheet("Results")
                
                # Structure: Username | Event | Meet | Date | Mark (Raw Number) | Place | Unit
                results_sheet.append_row([
                    athlete_username, 
                    Event, 
                    Meet_Name, 
                    str(Date), 
                    numeric_mark, 
                    int(Place), 
                    Unit,
                    season
                ])
                
                st.success(f"✅ Saved! {athlete_selection} - {Event}: {Mark}")
                
            except Exception as e:
                st.error(f"Error saving to database: {e}")

    else:
        st.warning("⚠️ Roster is empty. Go to 'Manage Roster' to add athletes.")
        
except Exception as e:
    st.error(f"Could not load roster. Did you rename the 'Athlete_ID' column to 'Username' in the Roster sheet? Error: {e}")