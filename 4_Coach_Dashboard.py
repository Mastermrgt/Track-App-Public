import streamlit as st
from database import get_worksheet
import streamlit_authenticator as stauth
import yaml
from yaml.loader import SafeLoader
import pandas as pd
import time

# --- 🔒 AUTHENTICATION COPY-PASTE (Keep this standard) ---
if not st.session_state.get("authentication_status"):
    st.info("🚫 Please log in from the Home page first.")
    st.stop()

# --- 🏗️ PAGE SETUP ---
st.set_page_config(page_title="Coach Dashboard", page_icon="📋")
st.title("📋 Coach's Dashboard")

# --- COMMON CALLS --- 
ex_worksheet = get_worksheet("Exercise_Pool")
ws_track = get_worksheet("Track_Workouts") 
# We use tabs to organize the different tasks
tab1, tab2, tab3 = st.tabs(["🏋️ Add Exercises", "📅 Build lift", "👨‍🍳 Build Run"])

# --- TASK 1: EXERCISE MANAGER (Tab 1) ---
with tab1:
    st.header("Add a New Movement")
    
    # 1. The Form
    with st.form("new_exercise_form"):
        # Text input for the name
        ex_name = st.text_input("Exercise Name (e.g., Back Squat)")
        
        # Dropdown for category
        ex_category = st.selectbox("Category", ["Lift", "Plyometric", "Speed", "Mobility", "Core"])
        
        # Dropdown for unit
        ex_unit = st.selectbox("Units of Measure", ["Seconds", "Minutes", "Meters", "lbs", "Reps"])
        # Optional URL link
        ex_link = st.text_input("Video Link (Optional)")

        ex_input = st.selectbox("Exercise type", ["Weight","Bodyweight","Checkbox", "Run"])
        
        # The Submit Button
        submitted = st.form_submit_button("Save to Exercise Pool")

    if submitted:
        if ex_name: # Check to make sure they actually typed a name
            try:
                # Connect to the new sheet
                ws_exercises = get_worksheet("Exercise_Pool")
                
                # Append the data
                ws_exercises.append_row([ex_name, ex_category, ex_link, ex_unit])
                
                st.success(f"✅ Added **{ex_name}** ({ex_unit}) to the database!")
            except Exception as e:
                st.error(f"Error saving to database: {e}")
        else:
            st.warning("⚠️ Please enter an exercise name.")

# --- TASK 2: BUILD LIFT (Tab 2) ---
with tab2:
    sched_worksheet = get_worksheet("Weekly_Schedule")
    df_ex = pd.DataFrame(ex_worksheet.get_all_records())
    lift_exercises = df_ex[df_ex["Category"] != "Speed"]

    ex_pool = lift_exercises["Exercise_Name"].to_list()
    if "schedule_queue" not in st.session_state:
        st.session_state.schedule_queue = []
    if "practice_queue" not in st.session_state:
        st.session_state.practice_queue = []
    
    distinct_groups = ["S Sprints", "L Sprints", "Hurdles", "Distance", "Jumps", "Throws", "Vault", "Multi"]

    with st.form("Create Schedule", clear_on_submit = True):
        Week_Start_Date = st.date_input("Enter the date")
        Lift_Day = st.selectbox("Choose lift day", ["1","2","3"])
        Set_Group = st.selectbox("Choose pair number", ["1","2","3","4"])
        Exercise, ex_set, ex_notes = st.columns(3)
        with Exercise:
            sel_ex = st.selectbox("Select an exercise", ex_pool)
        with ex_set:
            reps_set = st.text_input("Enter set and rep amount")
        with ex_notes:
            notes = st.text_input("Write any notes")
        groups = st.multiselect("Select groups", distinct_groups)
        submitted = st.form_submit_button("Add to queue")
    if submitted:
        # Create new entry
        new_entry = {
            "Date": str(Week_Start_Date), # Converting to string for safety
            "Day": Lift_Day,
            "Pairing": Set_Group,
            "Exercise": sel_ex,
            "Reps": reps_set,
            "Notes": notes,
            "Group(s)": groups
        }
        try:
            st.session_state.schedule_queue.append(new_entry)
            st.success("Added to queue!")
            
        except Exception as e:
            st.error(f"Error saving to queue: {e}")
    if st.session_state.schedule_queue: # Only show if there is data
        st.divider()
        st.subheader("Draft Schedule")
        df_queue = pd.DataFrame(st.session_state.schedule_queue)
        st.data_editor(df_queue)
        if st.button("Clear queue"):
            st.session_state.schedule_queue.clear()
            st.rerun()
    if st.button("Publish Schedule"):
        rows_to_save = []

        for entry in st.session_state.schedule_queue:
            converted_row = []
            for value in entry.values():
                # Check if the item is a list (like your Groups selection)
                if isinstance(value, list):
                    # specific_list -> "Item 1, Item 2, Item 3"
                    converted_row.append(", ".join(value))
                else:
                    converted_row.append(value)
                    
            rows_to_save.append(converted_row)        # Add table_range="A1" to force it to start at the first column
            sched_worksheet.append_rows(rows_to_save, table_range="A1")
            st.session_state.schedule_queue.clear()
            st.rerun()

    # --- TASK 3: TRACK BUILDER (Tab 3) ---
# --- TASK 3: TRACK BUILDER (Tab 3) ---
with tab3:
    st.header("🏃‍♂️ Build Track Workout")
    if "ws_queue" not in st.session_state:
        st.session_state.ws_queue = []
    
    # 1. Load Data
    ex_worksheet = get_worksheet("Exercise_Pool")
    df_pool_track = pd.DataFrame(ex_worksheet.get_all_records())
    
    # FILTER: Exclude Lift, Mobility, and Core
    # We use ~ .isin() which means "NOT in this list"
    track_exercises = df_pool_track[~df_pool_track["Category"].isin(["Lift", "Mobility", "Core"])]
    
    with st.form("track_builder", clear_on_submit=True):
        # A. Logistics
        t_date = st.date_input("Workout Date")
        groups_track = st.multiselect("Select Groups", ["S Sprints", "L Sprints", "Hurdles", "Distance", "Jumps", "Throws", "Vault", "Multi"])
        
        st.divider()
        
        # B. The Prescription
        sel_track_ex = st.selectbox("Select Drill/Run", track_exercises["Exercise_Name"].unique())
        
        # C. DYNAMIC LOGIC 🧠
        # Get the Unit for the selected exercise
        current_ex_data = track_exercises[track_exercises["Exercise_Name"] == sel_track_ex].iloc[0]
        
        # Smart Auto-Fill for Distance
        # If the name is "60m Sprint", let's default the distance box to "60m"
        default_dist = ""
        if "m " in sel_track_ex: # Simple check for 'm' in name
             default_dist = sel_track_ex.split(" ")[0] # Guesses the first word is the distance
        
        # D. The Inputs (Simplified)
        c1, c2, c3 = st.columns(3)
        with c1:
            t_sets = st.number_input("Sets", min_value=1, value=1)
        with c2:
            t_reps = st.number_input("Reps per Set", min_value=1, value=1)
        with c3:
            # We keep this for things like "Flys" where the distance varies
            t_dist = st.text_input("Distance / Duration", value=default_dist, placeholder="e.g. 60m")
            
        t_notes = st.text_input("Coaching Cues / Split Instructions")
        
        submitted_track = st.form_submit_button("Add to Track Queue")

    # E. Save Logic
    if submitted_track:
        
        
        group_str = ", ".join(groups_track)
        
        # Construct the "Details" string automatically for the schedule
        # e.g. "3 x 4 of 60m"
        if t_sets > 1:
            details_str = f"{t_sets} sets of {t_reps} x {t_dist}"
        else:
            details_str = f"{t_reps} x {t_dist}"
            
        # Row: Date | Groups | Exercise | Details | Notes
        # We save 'details_str' so the schedule looks clean (e.g. "3 sets of 4 x 60m")
        new_track_row = [
            str(t_date), 
            group_str, 
            sel_track_ex, 
            details_str, 
            t_notes
        ]
        try:
            st.session_state.ws_queue.append(new_track_row)
            st.success(f"✅ Added {sel_track_ex} for {group_str}")
        except Exception as e:
            st.error(f"Error adding to queue  {e}")

    if st.session_state.ws_queue:
        st.divider()
        st.subheader("Draft Schedule")
        df_ws_queue = pd.DataFrame(st.session_state.ws_queue)
        df_ws_queue.insert(0, "Select to Remove", False)
        # 1. Catch the edits from the UI
        edited_df = st.data_editor(df_ws_queue, 
                                   key="track_editor",
                                   hide_index=True # Keeps it looking clean
    )
    if st.button("🗑️ Remove Selected Rows"):
        # We only keep rows where the 'Select to Remove' column is False
        remaining_df = edited_df[edited_df["Select to Remove"] == False]
        
        # Drop that temporary checkbox column before saving back to the queue
        cleaned_rows = remaining_df.drop(columns=["Select to Remove"]).values.tolist()
        
        st.session_state.ws_queue = cleaned_rows
        st.rerun()
        # 2. Clear queue
    if st.button("Remove from queue"):
        st.session_state.ws_queue = [] # Directly set it to empty
        st.rerun()
    if st.button("Publish Run"):
        # 1. Take the CURRENT state of the editor
        # edited_df is the result of: edited_df = st.data_editor(df_ws_queue)
        cleaned_rows = edited_df.drop(columns=["Select to Remove"]).values.tolist()

        rows_to_save = []
        
        # ensuring any internal lists (like groups) are turned into strings
        for row in cleaned_rows:
            converted_row = []
            for value in row:
                if isinstance(value, list):
                    converted_row.append(", ".join(value))
                else:
                    converted_row.append(value)
            rows_to_save.append(converted_row)

        # 3. Send to Google Sheets
        ws_track.append_rows(rows_to_save, table_range="A1")
        
        # 4. Clear and refresh
        st.session_state.ws_queue.clear()
        st.success("Successfully published to the schedule!")
        time.sleep(2)
        st.rerun()

               


# with tab4:
#     with st.form("Practice Form"):
#         practice_worksheet = get_worksheet("Practice_Schedule")
#         p_date = st.date_input("Date", key="p_date")
#         # UPGRADE: st.multiselect allows multiple choices!
#         # distinct_groups is a list of your group names
#         distinct_groups = ["S Sprints", "L Sprints", "Hurdles", "Distance", "Jumps", "Throws", "Vault", "Multi"]
#         selected_groups = st.multiselect("Select Event Groups", distinct_groups, key= "p_groups")
        
# # 1. Initialize defaults only if they don't exist yet
#         if "p_time" not in st.session_state:
#             st.session_state.p_time = "3:30 PM @ VAC" # Set your default here!

#     # 2. Create the widgets WITHOUT the 'value=' argument
#     # Streamlit will automatically use whatever is in st.session_state.p_time
#         time_loc = st.text_input("Time & Location", key="p_time")
#         description = st.text_area("Workout Description", height=150, key="p_desc")

#         submitted_practice = st.form_submit_button("Add to Practice Queue")
        
#         if submitted_practice:
#             # LOGIC: Join the list of groups into one string like "Sprints, Jumps"
#             group_string = ", ".join(selected_groups)
            
#             p_entry = {
#                 "Date": str(p_date),
#                 "Group": group_string, # Save the combined string
#                 "Description": description,
#                 "Location": time_loc
#             }
#             st.session_state.practice_queue.append(p_entry)
#             st.success(f"Added workout for: {group_string}")

#         # Show the Queue
#         if st.session_state.practice_queue:
#             st.divider()
#             st.text("Draft Practice Schedule")
#             st.data_editor(st.session_state.practice_queue)
            
#         # Define the callback function to clear inputs
#         def clear_form():
#             st.session_state.p_desc = ""
#             st.session_state.p_time = ""
#             st.session_state.p_groups = []

#     if st.button("Publish Practice Schedule", on_click=clear_form):
#         # 1. Save the data FIRST (before the form clears!)
#         rows_to_save = [list(entry.values()) for entry in st.session_state.practice_queue]
#         practice_worksheet.append_rows(rows_to_save, table_range="A1")
        
#         # 2. Clear the queue
#         st.session_state.practice_queue.clear()
        
#         # 3. Success message (st.rerun is not strictly needed with on_click, 
#         # but good for ensuring the queue list updates visually)
#         st.success("Schedule Published!")
#         st.rerun()