import streamlit as st
import pandas as pd
from datetime import datetime # <--- New tool for handling dates!
from database import get_worksheet
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth

# --- 🔒 THE GATEKEEPER CHECK ---
# Check if the "authentication_status" key exists in the backpack AND if it is True
if not st.session_state.get("authentication_status"):
    st.info("🚫 Please log in from the Home page first.")
    st.stop()  # This halts the code right here! No one passes.

# --- 🟢 IF WE GET HERE, THE USER IS LOGGED IN ---
st.set_page_config(page_title="Manage Roster", page_icon="📝")
st.title("Manage Roster 📝")

# --- CONNECT TO DATABASE ---
# (This is the same code as app.py. Later we can clean this up!)
worksheet = get_worksheet("Roster")

st.success("Connected to Roster Database 🟢")

# --- HELPER FUNCTION: GENERATE USERNAME ---
def get_unique_username(full_name, grad_year, existing_users):
    # 1. Clean the input
    name_parts = full_name.lower().split()
    first_initial = name_parts[0][0]
    last_name = name_parts[-1].replace("'", "").replace("-", "") # Remove special chars
    year_suffix = str(grad_year)[-2:] # Get last 2 digits (e.g., "25")
    
    # 2. Form the base username (e.g., "jdoe25")
    base_username = f"{first_initial}{last_name}{year_suffix}"
    
    # 3. Check for duplicates
    new_username = base_username
    counter = 1
    
    while new_username in existing_users:
        new_username = f"{base_username}_{counter}"
        counter += 1
        
    return new_username

# --- 1. THE LOGIC BRAIN 🧠 ---
def calculate_class(grad_year):
    current_date = datetime.now()
    
    # If we are in Jan-July (before month 8), we are still in the previous academic year
    if current_date.month < 8:
        current_academic_year = current_date.year - 1
    else:
        current_academic_year = current_date.year
        
    years_remaining = grad_year - current_academic_year
    
    # Map the number to a name
    if years_remaining == 4: return "Freshman"
    elif years_remaining == 3: return "Sophomore"
    elif years_remaining == 2: return "Junior"
    elif years_remaining == 1: return "Senior"
    elif years_remaining < 1: return "Alumni/Grad"
    else: return "High School/Recruit"

# --- 2. THE INPUT FORM 📝 ---
st.subheader("Add New Athlete")

with st.form("add_athlete_form"):
    col1, col2 = st.columns(2)
    
    with col1:
        name = st.text_input("Full Name")
        group = st.selectbox("Event Group", ["S Sprints", "L Sprints", "Hurdles", "Distance", "Jumps", "Throws", "Multi"])
        
    with col2:
        grad_year = st.number_input("Graduation Year", min_value=2024, max_value=2030, step=1)
        status = st.selectbox("Status", ["Active", "Injured", "Redshirt", "Ineligible"])
        
    # The Submit Button
    submitted = st.form_submit_button("Add Athlete")

       
        
# --- INSIDE YOUR FORM SUBMISSION LOGIC ---
if submitted:
    # 1. Calculate the class logic again
    current_grade = calculate_class(grad_year)
    if name: # Simple validation
        try:
            # A. LOAD CONFIG TO CHECK USERS
            with open('config.yaml') as file:
                config = yaml.load(file, Loader=SafeLoader)
            
            # Get list of current usernames for our checker
            existing_usernames = config['credentials']['usernames'].keys()
            
            # B. GENERATE CREDENTIALS
            # 1. Calculate Class (Your existing function)
            current_grade = calculate_class(grad_year)
            
            # 2. Generate Unique Username
            final_username = get_unique_username(name, grad_year, existing_usernames)
            
            # 3. Hash the Default Password
            # Note: We need a Hasher object. We can create a temporary one.
            # (In production, you might pass the main hasher from app.py)
            hashed_password = stauth.Hasher.hash('Welcome123!')
            
            # C. UPDATE CONFIG.YAML (The "VIP List")
            # Create the new user structure
            new_user_entry = {
                "name": name,
                "password": hashed_password,
                "email": "", # Optional
                "logged_in": False
            }
            
            # Add to the dictionary
            config['credentials']['usernames'][final_username] = new_user_entry
            
            # Save back to file
            with open('config.yaml', 'w') as file:
                yaml.dump(config, file, default_flow_style=False)
                
            # D. UPDATE GOOGLE SHEETS
            # Now we use 'final_username' instead of a random ID!
            new_athlete_data = [
                final_username, # <--- The new ID
                name,
                current_grade,
                group,
                status,
                grad_year
            ]
            
            worksheet.append_row(new_athlete_data)
            
            st.success(f"✅ Added **{name}**! Their username is `{final_username}` and default password is `Welcome123!`")
            st.cache_data.clear()
            
        except Exception as e:
            st.error(f"Error saving data: {e}")
    else:
        st.warning("⚠️ Please enter a name.")
st.divider() # Adds a visual line separator
st.subheader("Remove Athlete")

# Step 1: Choose the Group to filter by
delete_group = st.selectbox("Filter by Group", ["S Sprints", "L Sprints", "Hurdles", "Distance", "Jumps", "Throws", "Multi"])

# Step 2: Filter the Dataframe
# We need to create a new variable called 'filtered_df'
# Get the data fresh from Google

data = worksheet.get_all_records()
df = pd.DataFrame(data)

# Filter
filtered_df = df[df["Group"] == delete_group]

# Step 3: Display names of athletes from filtered group
remove_list = st.selectbox("Select an athlete", filtered_df["Name"])

if st.button("❌ Remove Athlete"):
    # 1. Find the specific row using the NAME (since that's what is in the dropdown)
    # We filter by Name to find the row...
    athlete_row = filtered_df[filtered_df["Name"] == remove_list].iloc[0]
    
    # ...THEN we grab the unique Username from that row
    athlete_to_remove = athlete_row["Name"]
    
    try:
        # 2. DELETE FROM GOOGLE SHEETS
        # Find the cell with that Username
        cell = worksheet.find(athlete_to_remove)
        worksheet.delete_rows(cell.row)
        
        # 3. DELETE FROM CONFIG.YAML (The Login System)
        with open('config.yaml') as file:
            config = yaml.load(file, Loader=SafeLoader)
        
        # Check if they exist in the file before trying to delete
        # We use strict bracket notation since we know the structure
        if athlete_to_remove in config['credentials']['usernames']:
            del config['credentials']['usernames'][athlete_to_remove]
            
            # Save the file
            with open('config.yaml', 'w') as file:
                yaml.dump(config, file, default_flow_style=False)
        
        st.success(f"✅ Removed {remove_list} (Username: {athlete_to_remove}) from roster and login system.")
        st.cache_data.clear()
        st.rerun()
    except Exception as e:
        st.error(f"Error removing athlete: {e}")