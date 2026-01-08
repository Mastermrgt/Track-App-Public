import streamlit as st
from database import get_worksheet
import streamlit_authenticator as stauth
import yaml
from yaml.loader import SafeLoader
import pandas as pd
import datetime
import matplotlib.pyplot as plt
import re 
import time 
import seaborn as sns
from sklearn.ensemble import RandomForestRegressor
import altair as alt

# --- 🔒 AUTHENTICATION ---
if not st.session_state.get("authentication_status"):
    st.info("🚫 Please log in from the Home page first.")
    st.stop()

# --- 🏗️ PAGE SETUP ---
st.set_page_config(page_title="Weekly Schedule", page_icon="🏃‍♀️‍➡️")
st.title("💃 Workouts")

# --- HELPER: SMART SET PARSER 🧠 ---
def get_set_count(row_data):
    """
    Determines the number of sets.
    1. Checks if there is a direct 'Sets' column (common for Track).
    2. If not, tries to parse '3x5' or '4 sets' from the 'Details' column.
    """
    # 1. Try explicit 'Sets' column (Best for Track)
    if 'Prescribed_Sets' in row_data and pd.notnull(row_data['Prescribed_Sets']) and str(row_data['Prescribed_Sets']).isdigit():
        val = int(row_data['Prescribed_Sets'])
        return val if val > 0 else 1

    # 2. Try parsing the 'Details' string (Best for Lifts "3x5")
    rx_source = row_data.get('Prescribed_Sets') if pd.notnull(row_data.get('Prescribed_Sets')) else row_data.get('Details', '')
    details_str = str(rx_source)
    
    # Look for patterns like "3x" or "3 sets"
    match = re.search(r'(\d+)\s*(x|set)', details_str.lower())
    if match:
        return int(match.group(1))
    
    # If the detail is JUST a number (e.g. "3"), use that
    if details_str.isdigit():
        return int(details_str)
        
    return 1 # Fallback default

def get_track_count(row_data):
    # Get the text string, e.g., "3 sets of 3 x 60m"
    details = str(row_data.get("Sets_Reps", ""))
    
    # 1. Find the number of SETS (Default to 1 if not found)
    sets_match = re.search(r"(\d+)\s+sets", details)
    sets = int(sets_match.group(1)) if sets_match else 1
    
    # 2. Find the number of REPS (Default to 1 if not found)
    reps_match = re.search(r"(\d+)\s+x", details)
    reps = int(reps_match.group(1)) if reps_match else 1
    
    # 3. Return the total count (Sets * Reps)
    return sets * reps

# --- 1. GLOBAL DATA LOADING ---
@st.cache_resource(ttl=600)
def fetch_all_data():
    # Load all sheets at once
    sched_sheet = get_worksheet("Weekly_Schedule")
    pract_sheet = get_worksheet("Practice_Schedule")
    pool_sheet = get_worksheet("Exercise_Pool")
    perf_sheet = get_worksheet("Performance_Log")
    well_sheet = get_worksheet("Wellness_Log")
    roster_sheet = get_worksheet("Roster")
    track_sheet = get_worksheet("Track_Workouts")
    results_sheet = get_worksheet("Results")

    return (
        pd.DataFrame(sched_sheet.get_all_records()),
        pd.DataFrame(pract_sheet.get_all_records()),
        pd.DataFrame(pool_sheet.get_all_records()),
        pd.DataFrame(perf_sheet.get_all_records()),
        pd.DataFrame(well_sheet.get_all_records()),
        pd.DataFrame(roster_sheet.get_all_records()),
        pd.DataFrame(track_sheet.get_all_records()),
        pd.DataFrame(results_sheet.get_all_records()), 
        perf_sheet, # Return worksheet objects for saving later
        well_sheet
    )

# Unpack the data
schedule_df, df_pract, df_pool, df_perf, df_well, df_roster, df_track, df_results, perform_worksheet, wellness_worksheet = fetch_all_data()

# --- 2. GLOBAL ACWR CALCULATION ---
# Ensure Date formats
df_well["Date"] = pd.to_datetime(df_well["Date"])
df_perf["Date"] = pd.to_datetime(df_perf["Date"])

# A. Calculate Daily Load
df_well["Daily_Load"] = df_well["Session_RPE"] * df_well["Session_Duration"]

# B. Sort by Date
df_well = df_well.sort_values(by="Date", ascending=True)

# C. Group by Athlete
grouped_athletes = df_well.groupby("Username")

# D. Calculate Rolling Averages
df_well["Chronic_Load"] = grouped_athletes["Daily_Load"].transform(lambda x: x.rolling(window=28, min_periods=1).mean())
df_well["Acute_Load"] = grouped_athletes["Daily_Load"].transform(lambda x: x.rolling(window=7, min_periods=1).mean())

# E. The Ratio
df_well["ACWR"] = df_well["Acute_Load"] / df_well["Chronic_Load"]


# --- 3. FILTERING INPUTS ---
selected_start_date = st.date_input("Select Workout Date")
Groups = ["S Sprints", "L Sprints", "Hurdles", "Distance", "Jumps", "Throws", "Vault", "Multi"]
selected_group = st.selectbox("Select a group", Groups)

# Convert dates for filtering
schedule_df["Week_Start_Date"] = pd.to_datetime(schedule_df["Week_Start_Date"])
df_track["Date"] = pd.to_datetime(df_track["Date"])
user_date = pd.to_datetime(selected_start_date)

# Filter Schedule & Lifts
my_lift = schedule_df[
    (schedule_df["Group"].str.contains(selected_group)) & 
    (schedule_df["Week_Start_Date"] == user_date)
]

my_practice = df_track[
    (df_track["Group"].str.contains(selected_group)) & 
    (df_track["Date"] == user_date) 
]


# --- 4. TABS SETUP ---
coaches = ["coach_montgomery", "coach_michaels"]
is_coach = st.session_state["username"] in coaches

if is_coach:
    tab1, tab2, tab5 = st.tabs(["👨‍🏫 Weekly Practice", "🏋️‍♀️ Weights", "👨‍💻 Coach View"])
else:
    tab1, tab2, tab3, tab4 = st.tabs(["👨‍🏫 Weekly Practice", "🏋️‍♀️ Weights", "👩‍💼 My Performance", "👩‍💻 Log Results"])


# --- TAB 1 & 2: SCHEDULE ---
with tab1:
    st.markdown("### 👟 Practices")
    if my_practice.empty:
        st.info("No practices found for this week.")
    else:
        display_practice = my_practice.copy()
        display_practice = display_practice.sort_values("Date")
        display_practice["Date"] = display_practice["Date"].dt.strftime('%A, %b %d')
        
        if is_coach:
            st.data_editor(display_practice, hide_index=True)
        else:
            st.dataframe(display_practice, hide_index=True)

with tab2:
    st.markdown("### 🏋️ Weight Room")
    if my_lift.empty:
        st.info("No lifts found for this week.")
    else:
        display_lift = my_lift.copy()
        display_lift = display_lift.sort_values("Week_Start_Date")
        display_lift["Week_Start_Date"] = display_lift["Week_Start_Date"].dt.strftime('%A, %b %d')
        
        if is_coach:
            st.data_editor(display_lift, hide_index=True)
        else:
            # --- ATHLETE VIEW WITH VIDEO LINKS ---
            if not df_pool.empty and "Video_Link" in df_pool.columns:
                display_lift = pd.merge(
                    display_lift, 
                    df_pool[["Exercise_Name", "Video_Link"]], 
                    on="Exercise_Name", 
                    how="left"
                )
            
            st.dataframe(
                display_lift,
                hide_index=True,
                column_config={
                    "Video_Link": st.column_config.LinkColumn(
                        "Video Guide", 
                        display_text="Watch 🎥",
                        help="Click to watch a demo on YouTube"
                    ),
                    "Result": st.column_config.NumberColumn(
                        "Weight (lbs)",
                        format="%d lbs"
                    )
                },
                column_order = ["Week_Start_Date", "Day", "Set_Group", "Exercise_Name", "Prescribed_Sets", "Video_Link", "Group", "Coach_Notes"]
            )

# --- TAB 3: MY PERFORMANCE ---
if st.session_state["username"] not in coaches:
    with tab3:
        st.write(f"### 🚀 Performance Hub: {st.session_state['username']}")
        
        my_stats = df_well[df_well["Username"] == st.session_state["username"]]

        if not my_stats.empty:
            # --- A. ACWR GRAPH ---
            st.write("#### 📉 My Injury Risk Monitor")
            
            start_acwr = st.date_input("ACWR Start Date", value=datetime.date.today() - datetime.timedelta(days=28), key="date_ath_acwr")
            plot_data_acwr = my_stats[my_stats["Date"] >= pd.to_datetime(start_acwr)]

            fig, ax = plt.subplots(figsize=(10, 4))
            ax.plot(plot_data_acwr["Date"], plot_data_acwr["ACWR"], label="ACWR", color="white", linewidth=2)
            ax.axhspan(0.8, 1.3, color='green', alpha=0.3, label="Sweet Spot")
            ax.axhspan(1.5, 2.5, color='red', alpha=0.3, label="Danger Zone")
            
            fig.patch.set_facecolor('#0E1117')
            ax.set_facecolor('#0E1117')
            ax.tick_params(colors='white')
            ax.spines['bottom'].set_color('white')
            ax.spines['left'].set_color('white')
            ax.spines['top'].set_color('none')
            ax.spines['right'].set_color('none')
            st.pyplot(fig)
            
            st.divider()

            # --- B. SLEEP & SORENESS ---
            st.write("#### 💤 Sleep & Soreness Trends")
            
            start_sleep = st.date_input("Sleep/Soreness Start Date", value=datetime.date.today() - datetime.timedelta(days=14), key="date_ath_sleep")
            plot_data_sleep = my_stats[my_stats["Date"] >= pd.to_datetime(start_sleep)]

            avg_sleep = plot_data_sleep["Sleep_Hours"].mean()
            avg_sore = plot_data_sleep["Soreness"].mean()
            
            c1, c2 = st.columns(2)
            c1.metric("Avg Sleep (Selected)", f"{avg_sleep:.1f} hrs")
            c2.metric("Avg Soreness (Selected)", f"{avg_sore:.1f} / 10")
            
            st.caption("Sleep Hours")
            # Force Date Format on Axis
            c_sleep = alt.Chart(plot_data_sleep).mark_circle(size=60, color="#00ff00").encode(
                x=alt.X('Date:T', axis=alt.Axis(format='%b %d')), 
                y='Sleep_Hours', 
                tooltip=['Date', 'Sleep_Hours']
            )
            st.altair_chart(c_sleep, theme="streamlit", width="stretch")
            
            st.caption("Soreness Level")
            c_sore = alt.Chart(plot_data_sleep).mark_circle(size=60, color="#ff4b4b").encode(
                x=alt.X('Date:T', axis=alt.Axis(format='%b %d')), 
                y='Soreness', 
                tooltip=['Date', 'Soreness']
            )
            st.altair_chart(c_sore, theme="streamlit", width="stretch")

        else:
            st.info("No wellness data found yet. Log a check-in below!")

        st.divider()

        # --- C. PERFORMANCE GRAPHS (The Fixes!) ---
        st.write("#### 🏋️ Performance Analysis")
        my_perf_data = df_perf[df_perf["Username"] == st.session_state["username"]]

        if not my_perf_data.empty:
            exercises_done = my_perf_data["Exercise_Name"].unique()
            selected_exercise = st.selectbox("Select an exercise to analyze", exercises_done)
            
            # Date Filter
            col_date, col_reset = st.columns([2, 1])
            with col_date:
                start_perf = st.date_input("Show lifts since:", value=datetime.date.today() - datetime.timedelta(days=90), key="date_perf")
            
            chart_data = my_perf_data[
                (my_perf_data["Exercise_Name"] == selected_exercise) & 
                (my_perf_data["Date"] >= pd.to_datetime(start_perf))
            ]
            
            chart_data = chart_data.copy()
            chart_data["Result"] = pd.to_numeric(chart_data["Result"], errors='coerce')
            
            if not chart_data.empty:
                max_lift = chart_data["Result"].max()
                avg_lift = chart_data["Result"].mean()
                
                # --- DYNAMIC UNIT LOGIC ---
                # Check column "Unit" exists and grab the first value, default to "lbs"
                if "Unit" in chart_data.columns and not chart_data["Unit"].empty:
                    current_unit = chart_data["Unit"].iloc[0]
                else:
                    current_unit = "lbs"

                col_a, col_b = st.columns(2)
                col_a.metric(f"Period Best", f"{max_lift} {current_unit}")
                col_a.metric(f"Period Avg", f"{avg_lift:.1f} {current_unit}")
                
                # --- FIXED DATE AXIS ---
                perf_chart = alt.Chart(chart_data).mark_circle(size=60).encode(
                    x=alt.X('Date:T', axis=alt.Axis(format='%b %d')), # Forces "Jan 01" format
                    y=alt.Y('Result', scale=alt.Scale(zero=False)), 
                    tooltip=['Date', 'Result', 'Exercise_Name', 'Unit']
                ).properties(title=f"{selected_exercise} Progress")
                
                st.altair_chart(perf_chart, theme="streamlit", width="stretch")
            else:
                st.warning(f"No data for {selected_exercise} in this date range.")

            st.download_button(
                label="Download History (CSV)",
                data=my_perf_data.to_csv(index=False).encode('utf-8'),
                file_name=f'{st.session_state["username"]}_history.csv',
                mime='text/csv'
            )
        else:
            st.info("No performance data found.")

        st.divider()

        st.subheader("Performance AI")
    
        # ==========================================
        # 0. SAFETY CHECK (Future Proofing)
        # ==========================================
        data_exists = (
            not df_results.empty 
            and 'Username' in df_results.columns 
            and 'Result' in df_results.columns
        )

        if data_exists:
            # ==========================================
            # 1. SETUP & DATA PREP
            # ==========================================
            weights_log  = df_perf[df_perf["Unit"] == "lbs"].copy()
            track_log    = df_perf[df_perf["Unit"] == "Seconds"].copy()
            wellness_log = df_well.copy()
            meet_log     = df_results.copy()

            weights_log['Week']  = pd.to_datetime(weights_log['Date'], errors='coerce').dt.to_period('W')
            track_log['Week']    = pd.to_datetime(track_log['Date'], errors='coerce').dt.to_period('W')
            wellness_log['Week'] = pd.to_datetime(wellness_log['Date'], errors='coerce').dt.to_period('W')
            meet_log['Week']     = pd.to_datetime(meet_log['Date'], errors='coerce').dt.to_period('W')

            # ==========================================
            # 2. AGGREGATION
            # ==========================================
            feat_weights = weights_log.groupby(['Week', 'Username', 'Exercise_Name'])['Result'].max().unstack()
            feat_track = track_log.groupby(['Week', 'Username', 'Exercise_Name'])['Result'].min().unstack()
            feat_wellness = wellness_log.groupby(['Week', 'Username'])[['Sleep', 'Soreness', 'Exertion']].mean()
            target_y = meet_log.groupby(['Week', 'Username'])['Result'].min().rename("Race_Time")

            # ==========================================
            # 3. MERGE & CLEAN
            # ==========================================
            X_features = pd.concat([feat_weights, feat_track, feat_wellness], axis=1)
            X_features = X_features.groupby(level='Username').ffill()
            X_features = X_features.fillna(0)

            final_dataset = X_features.join(target_y, how='inner')

            # ==========================================
            # 4. THE AI ENGINE
            # ==========================================

            if not final_dataset.empty and len(final_dataset) > 1:
                st.write(f"Training AI on {len(final_dataset)} weeks of data...")

                X = final_dataset.drop(columns=["Race_Time"])
                y = final_dataset["Race_Time"]

                model = RandomForestRegressor(n_estimators=100, random_state=42)
                model.fit(X, y)

                importances = model.feature_importances_
                importance_df = pd.DataFrame({
                    'Metric': X.columns,
                    'Impact': importances
                }).sort_values(by='Impact', ascending=False)

                # Plotting (Matplotlib - Static by default)
                fig, ax = plt.subplots(figsize=(10, 6))
                sns.barplot(data=importance_df, x='Impact', y='Metric', palette='viridis', ax=ax)
                ax.set_title("What Drives Race Performance? (AI Analysis)")
                ax.set_xlabel("Impact Score")
                st.pyplot(fig) 

                st.write("Top 3 Drivers of Performance:")
                st.dataframe(importance_df.head(3))
                
            else:
                st.info("Not enough overlapping data yet! (Need Training Logs + Meet Results for the same week)")

        else:
            st.info("🚀 AI Analysis will appear here once you log your first Meet Result!")


if st.session_state["username"] not in coaches:
    with tab4:
        # --- D. CHECK-IN FORM ---
        with st.form("Wellness form", clear_on_submit=True):
            st.write("### 🏥 Daily Check-in")
            date_well = st.date_input("Input date")
            sleep = st.slider("Sleep Hours", min_value=1.0, max_value=12.0, step=0.5)
            soreness = st.slider("Soreness level:", min_value=1, max_value=10)
            session_rpe = st.slider("Exertion Level:", min_value=1, max_value=10)
            session_duration = st.number_input("Enter session length in minutes:", step=1)
            notes = st.text_input("Input additional notes", value="")
            
            submitted = st.form_submit_button("Submit Check-in")
            if submitted:
                w_entry = [str(date_well), st.session_state["username"], sleep, soreness, session_rpe, session_duration, notes]
                wellness_worksheet.append_row(w_entry)
                st.success("✅ Check-in saved!")
                st.cache_data.clear()
                time.sleep(2) 
                st.rerun()

        # --- E. LOG WORKOUTS ---
        st.write("### 🏋️ Log Workout Results")
        
        with st.form("weights_form", clear_on_submit = True):
            logs_to_save = []
            
            # --- 1. LIFTING SECTION ---
            my_lift_input = pd.merge(my_lift, df_pool[["Exercise_Name", "Input_Type"]], on="Exercise_Name", how="left")

            if my_lift_input.empty:
                st.info("No lifts scheduled for this view.")
            else:
                st.subheader("🏋️ Weights")
                for index, row in my_lift_input.iterrows():
                    input_type = row.get("Input_Type", "Weight")
                    exercise_name = row['Exercise_Name']
                    
                    num_sets = get_set_count(row)
                    if num_sets > 10: num_sets = 3 # Safety cap
                    
                    st.markdown(f"**{exercise_name}** ({num_sets} sets)")
                    
                    cols = st.columns(num_sets)
                    
                    for i in range(num_sets):
                        with cols[i]:
                            set_label = f"Set {i+1}"
                            unique_key = f"lift_{index}_{i}"
                            
                            if input_type == "Checkbox":
                                if st.checkbox(set_label, key=unique_key): 
                                    result_val = 1
                                else:
                                    result_val = 0
                            elif input_type == "Bodyweight":
                                result_val = st.number_input(f"Reps {i+1}", min_value=0.0, step=1.0, key=unique_key)
                            else:
                                result_val = st.number_input(f"{set_label}", min_value=0.0, step=2.5, key=unique_key)
                    st.divider()


            # SUBMIT BUTTON
            if st.form_submit_button("✅ Log Lift Results"):
                current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                # --- SAVE LIFTS ---
                for index, row in my_lift_input.iterrows():
                    num_sets = get_set_count(row)
                    if num_sets > 10: num_sets = 3
                    
                    for i in range(num_sets):
                        unique_key = f"lift_{index}_{i}"
                        val = st.session_state.get(unique_key)
                        
                        if val and val > 0:
                            current_log = [
                                str(current_time), 
                                st.session_state["username"], 
                                row["Exercise_Name"], 
                                val, 
                                "", # Mods
                                "", # Notes
                                i + 1, # Set Number
                                "lbs" # Unit (Defaulting to lbs)
                            ]
                            logs_to_save.append(current_log)

        
        with st.form("Track_Form", clear_on_submit=True):
        
            # --- 2. TRACK SECTION ---
            current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if not my_practice.empty:
                st.subheader("👟 Track Work")
                
                my_practice_reset = my_practice.reset_index(drop=True)
                
                for index, row in my_practice_reset.iterrows():
                    exercise_name = row.get('Exercise_Name', 'Track Workout')
                    
                    num_sets = get_track_count(row)
                    if num_sets > 20: num_sets = 1 # Safety cap
                    
                    unit_label = row["Sets_Reps"].split()[-1]
                    st.markdown(f"**{exercise_name}**")
                    
                    cols = st.columns(num_sets)
                    for i in range(num_sets):
                        with cols[i]:
                            unique_key = f"track_{index}_{i}"
                            st.text_input(f"Rep {i+1} ({unit_label})", key=unique_key)
                st.divider()
                if st.form_submit_button("✅ Log Run Results"):
                # --- SAVE TRACK ---
                    if not my_practice.empty:
                        my_practice_reset = my_practice.reset_index(drop=True)
                        for index, row in my_practice_reset.iterrows():
                            num_sets = get_track_count(row)
                            if num_sets > 20: num_sets = 1
                            
                            for i in range(num_sets):
                                unique_key = f"track_{index}_{i}"
                                val = st.session_state.get(unique_key)
                                
                                if val: 
                                    unit = row.get("Unit", "Raw")
                                    current_log = [
                                        str(current_time), 
                                        st.session_state["username"], 
                                        row.get("Exercise_Name", "Track Run"), 
                                        val, 
                                        "", # Mods
                                        "", # Notes
                                        i + 1, # Set Number
                                        unit 
                                    ]
                                    logs_to_save.append(current_log)

                    if logs_to_save:
                        perform_worksheet.append_rows(logs_to_save)
                        st.success(f"✅ Logged {len(logs_to_save)} sets!")
                        st.cache_data.clear() # Refresh data
                    else:
                        st.warning("⚠️ No data entered to save.")

# --- COACH VIEW ---
if is_coach:
    with tab5:
        st.header("👨‍💻 Team Dashboard")
        
        # Merge Roster with Wellness to get Real Names
        df_names = pd.merge(df_well, df_roster, on="Username", how="left")
        # Merge with Performance Data
        df_names_merged = pd.merge(df_names, df_perf[["Username", "Exercise_Name", "Result", "Set_Number", "Unit"]], on="Username", how="left")
        
        unique_athletes = df_names_merged["Name"].unique()
        sel_athlete = st.selectbox("Select an athlete to analyze", unique_athletes)
        
        coach_view_data = df_names[df_names["Name"] == sel_athlete]
        
        if not coach_view_data.empty:
            sel_username = coach_view_data["Username"].iloc[0]
        else:
            sel_username = None

        st.write(f"#### 📉 ACWR: {sel_athlete}")
        
        if not coach_view_data.empty:
            # --- ACWR PLOT (Independent Filter) ---
            start_plot_coach = st.date_input("ACWR Start Date", value=datetime.date.today() - datetime.timedelta(days=28), key="date_coach_acwr")
            plot_data_acwr = coach_view_data[coach_view_data["Date"] >= pd.to_datetime(start_plot_coach)]

            fig2, ax2 = plt.subplots(figsize=(10, 4))
            ax2.plot(plot_data_acwr["Date"], plot_data_acwr["ACWR"], label="ACWR", color="white", linewidth=2)
            ax2.axhspan(0.8, 1.3, color='green', alpha=0.3, label="Sweet Spot")
            ax2.axhspan(1.5, 2.5, color='red', alpha=0.3, label="Danger Zone")
            
            fig2.patch.set_facecolor('#0E1117')
            ax2.set_facecolor('#0E1117')
            ax2.tick_params(colors='white')
            ax2.spines['bottom'].set_color('white')
            ax2.spines['left'].set_color('white')
            ax2.spines['top'].set_color('none')
            ax2.spines['right'].set_color('none')
            st.pyplot(fig2)

            st.divider()
            
            # --- WELLNESS METRICS (Independent Filter) ---
            st.write(f"#### 💤 Sleep & Soreness: {sel_athlete}")

            start_sleep_coach = st.date_input("Sleep/Soreness Start Date", value=datetime.date.today() - datetime.timedelta(days=14), key="date_coach_sleep")
            plot_data_sleep = coach_view_data[coach_view_data["Date"] >= pd.to_datetime(start_sleep_coach)]

            avg_sleep_c = plot_data_sleep["Sleep_Hours"].mean()
            avg_sore_c = plot_data_sleep["Soreness"].mean()
            
            cc1, cc2 = st.columns(2)
            cc1.metric("Avg Sleep", f"{avg_sleep_c:.1f} hrs")
            cc2.metric("Avg Soreness", f"{avg_sore_c:.1f} / 10")

            col_graph1, col_graph2 = st.columns(2)
            with col_graph1:
                st.caption("Sleep Trends")
                c_sleep_coach = alt.Chart(plot_data_sleep).mark_circle(size=60, color="#00ff00").encode(
                    x=alt.X('Date:T', axis=alt.Axis(format='%b %d')), 
                    y='Sleep_Hours', 
                    tooltip=['Date', 'Sleep_Hours']
                )
                st.altair_chart(c_sleep_coach, theme="streamlit", width="stretch")

            with col_graph2:
                st.caption("Soreness Trends")
                c_sore_coach = alt.Chart(plot_data_sleep).mark_circle(size=60, color="#ff4b4b").encode(
                    x=alt.X('Date:T', axis=alt.Axis(format='%b %d')), 
                    y='Soreness', 
                    tooltip=['Date', 'Soreness']
                )
                st.altair_chart(c_sore_coach, theme="streamlit", width="stretch")

            # --- EDIT LOGS ---
            st.write(f"**Edit Logs for {sel_athlete}:**")
            display_wellness = coach_view_data.sort_values("Date", ascending=False)
            
            edited_wellness_c = st.data_editor(
                display_wellness, 
                key="coach_well_edit",
                hide_index=True,
                column_config={
                     "Date": st.column_config.DateColumn("Date", format="YYYY-MM-DD")
                }
            )
            
            if st.button("Save Wellness Changes", key="save_well_c"):
                try:
                    for index, row in edited_wellness_c.iterrows():
                        gs_row = index + 2
                        wellness_worksheet.update_cell(gs_row, 3, row["Sleep_Hours"])
                        wellness_worksheet.update_cell(gs_row, 4, row["Soreness"])
                        wellness_worksheet.update_cell(gs_row, 5, row["Session_RPE"])
                        wellness_worksheet.update_cell(gs_row, 6, row["Session_Duration"])
                        wellness_worksheet.update_cell(gs_row, 7, row["Notes"])
                        
                    st.success(f"✅ Updated wellness logs for {sel_athlete}!")
                    st.cache_data.clear() 
                    st.rerun() 
                except Exception as e:
                    st.error(f"⚠️ Error saving data: {e}")

        else:
            st.warning("No wellness data found for this athlete.")

        st.divider()
        
        # --- PERFORMANCE SECTION (Coach View Fixes) ---
        st.write(f"#### 🏋️ Performance: {sel_athlete}")
        coach_perf_data = df_names_merged[df_names_merged["Name"] == sel_athlete]
        
        if not coach_perf_data.empty:
            athlete_perf_data = df_names_merged[df_names_merged["Name"] == sel_athlete]
            exercises_done = athlete_perf_data["Exercise_Name"].unique() 
            selected_exercise = st.selectbox("Select an exercise to analyze", exercises_done)
            
            chart_data = athlete_perf_data[athlete_perf_data["Exercise_Name"] == selected_exercise]
            
            chart_data = chart_data.copy()
            chart_data["Result"] = pd.to_numeric(chart_data["Result"], errors='coerce')
            
            max_lift = chart_data["Result"].max()
            avg_lift = chart_data["Result"].mean()
            
            # --- DYNAMIC UNIT LOGIC ---
            if "Unit" in chart_data.columns and not chart_data["Unit"].empty:
                current_unit = chart_data["Unit"].iloc[0]
            else:
                current_unit = "lbs"
            
            col_a, col_b = st.columns(2)
            col_a.metric(f"{selected_exercise} PR", f"{max_lift} {current_unit}")
            col_a.metric(f"Average", f"{avg_lift:.1f} {current_unit}")
            
            # --- FIXED DATE AXIS ---
            c_perf_chart = alt.Chart(chart_data).mark_circle(size=60).encode(
                x=alt.X('Date:T', axis=alt.Axis(format='%b %d')), 
                y=alt.Y('Result', scale=alt.Scale(zero=False)), 
                tooltip=['Date', 'Result', 'Unit']
            )
            st.altair_chart(c_perf_chart, theme="streamlit", width="stretch")

        else:
            st.info("No performance data for this athlete.")

        st.divider()

        # ==========================================
        # 🤖 AI ANALYSIS (COACH VIEW)
        # ==========================================
        st.write(f"#### 🤖 AI Analysis: {sel_athlete}")
        st.caption(f"What drives {sel_athlete}'s performance?")
        
        # 0. SAFETY CHECK: Do we have meet results to analyze?
        results_exist = (not df_results.empty) and ('Username' in df_results.columns) and ('Result' in df_results.columns)

        if sel_username and results_exist:
            # 1. Filter ALL datasets to just this athlete
            ai_meet = df_results[df_results["Username"] == sel_username].copy()

            # Check if this specific athlete has any results
            if not ai_meet.empty and len(ai_meet) > 1:
                
                # Filter other logs
                ai_weights  = df_perf[(df_perf["Unit"] == "lbs") & (df_perf["Username"] == sel_username)].copy()
                ai_track    = df_perf[(df_perf["Unit"] == "Seconds") & (df_perf["Username"] == sel_username)].copy()
                ai_wellness = df_well[df_well["Username"] == sel_username].copy()

                # 2. Process Dates -> Weeks
                ai_weights['Week']  = pd.to_datetime(ai_weights['Date'], errors='coerce').dt.to_period('W')
                ai_track['Week']    = pd.to_datetime(ai_track['Date'], errors='coerce').dt.to_period('W')
                ai_wellness['Week'] = pd.to_datetime(ai_wellness['Date'], errors='coerce').dt.to_period('W')
                ai_meet['Week']     = pd.to_datetime(ai_meet['Date'], errors='coerce').dt.to_period('W')

                # 3. Aggregation
                feat_weights = ai_weights.groupby(['Week', 'Username', 'Exercise_Name'])['Result'].max().unstack()
                feat_track   = ai_track.groupby(['Week', 'Username', 'Exercise_Name'])['Result'].min().unstack()
                feat_well    = ai_wellness.groupby(['Week', 'Username'])[['Sleep', 'Soreness', 'Exertion']].mean()
                target_y     = ai_meet.groupby(['Week', 'Username'])['Result'].min().rename("Race_Time")

                # 4. Merge & Clean
                X_features = pd.concat([feat_weights, feat_track, feat_well], axis=1)
                X_features = X_features.groupby(level='Username').ffill().fillna(0)
                
                final_dataset = X_features.join(target_y, how='inner')

                # 5. Run AI (Random Forest)
                if not final_dataset.empty and len(final_dataset) > 1:
                    X = final_dataset.drop(columns=["Race_Time"])
                    y = final_dataset["Race_Time"]

                    model = RandomForestRegressor(n_estimators=100, random_state=42)
                    model.fit(X, y)

                    importances = model.feature_importances_
                    importance_df = pd.DataFrame({
                        'Metric': X.columns,
                        'Impact': importances
                    }).sort_values(by='Impact', ascending=False)

                    # 6. Plotting
                    fig_ai, ax_ai = plt.subplots(figsize=(10, 5))
                    sns.barplot(data=importance_df.head(5), x='Impact', y='Metric', palette='viridis', ax=ax_ai)
                    ax_ai.set_title(f"Top Performance Drivers for {sel_athlete}")
                    ax_ai.set_xlabel("Impact Score")
                    st.pyplot(fig_ai)
                    
                    st.write("**Top Insight:**")
                    if not importance_df.empty:
                        top_metric = importance_df.iloc[0]['Metric']
                        st.info(f"💡 For {sel_athlete}, **{top_metric}** currently has the biggest impact on race results.")
                
                else:
                    st.warning(f"Not enough overlapping data yet for {sel_athlete} (Need Training Logs + Meet Results in the same weeks).")
            else:
                 st.info(f"AI needs at least 2 meet results to find patterns. {sel_athlete} hasn't competed enough yet.")
        else:
            st.info("🚀 AI Analysis will appear here once you upload your first Meet Results!")