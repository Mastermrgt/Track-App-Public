import streamlit as st
import pandas as pd
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth
from database import get_worksheet

# --- 🔒 THE GATEKEEPER CHECK ---
# Check if the "authentication_status" key exists in the backpack AND if it is True
if not st.session_state.get("authentication_status"):
    st.info("🚫 Please log in from the Home page first.")
    st.stop()  # This halts the code right here! No one passes.

# --- 🟢 IF WE GET HERE, THE USER IS LOGGED IN ---

st.set_page_config(page_title="Team Stats", page_icon="🏃")

# --- AUTHENTICATION SETUP ---
with open('config.yaml') as file:
    config = yaml.load(file, Loader=SafeLoader)

authenticator = stauth.Authenticate(
    config['credentials'],
    config['cookie']['name'],
    config['cookie']['key'],
    config['cookie']['expiry_days'],
)

# We removed the "Login" text and used a keyword for the location
authenticator.login(location= "sidebar")


# Use get_worksheet to establish connection to Gsheets the results and roster
worksheet_results = get_worksheet("Results")
worksheet_roster = get_worksheet("Roster")
# Grab all of the data from the sheets
data_roster = worksheet_roster.get_all_records()
data_results = worksheet_results.get_all_records()
# Create two dataframes using pandas then merge them into 1
df_results = pd.DataFrame(data_results)
df_roster = pd.DataFrame(data_roster)
combined_df = pd.merge(df_results, df_roster, on="Username", how="left")
#ordered_df = combined_df[["Name", "Event_Name", "Mark", "Place", "Meet_Name", "Date"]]
drop_down = st.selectbox("Choose a group", df_roster["Group"].unique())
Athletes = st.multiselect("Choose an athlete", df_roster["Name"].unique())
Meet = st.multiselect("Choose a meet", df_results["Meet_Name"].unique())
Event = st.multiselect("Choose an event", df_results["Event_Name"].unique())



# Define who the coaches are (Make sure these match your config.yaml exactly!)
coaches = ["coach_montgomery", "coach_michaels"]

# Defining filter logic

filtered_df = (combined_df[combined_df["Group"] == drop_down])

if len(Athletes) > 0:
    filtered_df = filtered_df[filtered_df["Name"].isin(Athletes)]
if len(Meet) > 0:
    filtered_df = filtered_df[filtered_df["Meet_Name"].isin(Meet)]
if len(Event) > 0:
   filtered_df = (filtered_df[filtered_df["Event_Name"].isin(Event)])

# Create the Logic Flag
is_coach = st.session_state in coaches
# Display Logic
if is_coach:
    edited_df = st.data_editor(
    filtered_df, # 1. We use the full dataframe (including the ID)
    hide_index=True,
    column_config={ # 2. We use this dictionary to hide specific columns
        "Username": None,
    },
    # 3. Force a specific order of columns here
    column_order=["Name", "Event_Name", "Mark", "Place", "Meet_Name", "Date"] 
    
)
    # Filtering to separate Results from Roster
    df_to_save = edited_df[df_results.columns]
    df_athletes = df_to_save["Username"].unique()
    filtered_data = df_results[~df_results["Username"].isin(df_athletes)]

    if st.button("Save Changes"):
        try:
            # 1. Combine the Safe List (filtered_data) and the New Data (df_to_save)
            updated_master_df = pd.concat([filtered_data, df_to_save], ignore_index=True)

            # 2. Convert the FULL dataset to a list for Google Sheets
            new_results_data = [updated_master_df.columns.tolist()] + updated_master_df.values.tolist()

            # 3. Clear and Update
            worksheet_results.clear()
            worksheet_results.update(range_name="A1", values=new_results_data)

            st.success(f"✅ Success! The results have been updated.")
            st.cache_data.clear()
            st.rerun()

        except Exception as e:
            st.error(f"Error saving to database: {e}")

else:
    st.dataframe(filtered_df,
    hide_index=True,
    column_config={ # Hide specific columns
        "Username": None
    },
    column_order=["Name", "Event_Name", "Mark", "Place", "Meet_Name", "Date"] 
    )

