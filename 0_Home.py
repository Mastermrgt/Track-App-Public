import streamlit as st
import pandas as pd
from database import get_worksheet
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth

# --- Login credintials ---
# 1. Load the config file (users passwords)
with open('config.yaml') as file:
    config = yaml.load(file, Loader=SafeLoader)


# 2. Create the authenticator object
authenticator = stauth.Authenticate(
    config['credentials'],
    config['cookie']['name'],
    config['cookie']['key'],
    config['cookie']['expiry_days'],

)

# 3. specific "login" command
# This draws the actual box on the screen and checks the password.
# We store the results in these three variables.
# We just add the string "Login" first
authenticator.login(location= "main")
# The Logic Gates
if st.session_state["authentication_status"] == False:
    st.error("Username/password is incorrect")

elif st.session_state["authentication_status"] == None:
    st.warning("Please enter your username and password")

elif st.session_state["authentication_status"]:
    # 1. Show the Logout button
    authenticator.logout("Logout", "sidebar")
    
    # 2. Show the Main App content
    st.title(f"Welcome, *{st.session_state["name"]}*")
    image = 'Track_Team.jpg'
    st.image(image, caption = "V-Hawks supprting Kenny")
    # --- 1. SETUP PAGE ---
    st.set_page_config(page_title="Viterbo Performance Lab", page_icon="🏃")
    # --- CSS HACK FOR BIGGER TEXT ---
    st.markdown("""
    <style>
    /* This targets the label (top text) of the metric */
    [data-testid="stMetricLabel"] {
        font-size: 74px !important;
        font-weight: bold !important;
    }
    /* This targets the value (big number) if you want to change that too */
    [data-testid="stMetricValue"] {
        font-size: 36px !important;
    }
    </style>
    """, unsafe_allow_html=True)
    st.title("Viterbo Track & Field")
    st.markdown("**Status:** System Online 🟢")



    @st.cache_data(ttl=60)
    def load_roster_dataframe():
        # 1. Connect using your new database file
        sheet = get_worksheet("Roster")
        # 2. Get all the records
        data = sheet.get_all_records()
        # 3. Convert to DataFrame and return
        return pd.DataFrame(data)

    # --- Main App ---
    # Load the data using the function above
    df_roster = load_roster_dataframe()

    # --- DISPLAY METRICS ---
    total_athletes = len(df_roster) # gets the length of the database
    # Makes injured table and counts them
    injured_count = len(df_roster[df_roster["Status"] == "Injured"])
    active_count = total_athletes - injured_count
    # We use columns to display them side-by-side
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Athletes", total_athletes)
    col2.metric("Active Roster", active_count)
    col3.metric("Injured Reserve", injured_count, delta=-injured_count, delta_color="inverse")

    st.divider()

    # Displaying select columns from the Roster tab
    st.subheader("Current Roster")
    try:
        # Call the function we defined above
    
        # Show the table!
        st.dataframe(df_roster[["Name","Grade","Group","Status"]])
        
    except Exception as e:
        st.error(f"Error loading data: {e}")
