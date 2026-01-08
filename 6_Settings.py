import streamlit as st
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth
import time
from database import get_worksheet
import pandas as pd

# --- 🔒 THE GATEKEEPER CHECK ---
# Check if the "authentication_status" key exists in the backpack AND if it is True
if not st.session_state.get("authentication_status"):
    st.info("🚫 Please log in from the Home page first.")
    st.stop()  # This halts the code right here! No one passes.

# --- 1. SETUP & AUTHENTICATION ---
# We need to load the config to initialize the authenticator
with open('config.yaml') as file:
    config = yaml.load(file, Loader=SafeLoader)

# Initialize the authenticator (just like in the other pages)
authenticator = stauth.Authenticate(
    config['credentials'],
    config['cookie']['name'],
    config['cookie']['key'],
    config['cookie']['expiry_days']
)

# --- 🟢 IF WE GET HERE, THE USER IS LOGGED IN ---
st.set_page_config(page_title="Settings", page_icon="⚙️")
st.title("User Settings ⚙️")

try:
    # 1. RENDER THE WIDGET
    # The widget returns True only if the user successfully changes their password
    if authenticator.reset_password(st.session_state["username"]):
        
        # 2. UPDATE THE FILE (This only runs if the step above was True)
        with open('config.yaml', 'w') as file:
            yaml.dump(config, file, default_flow_style=False)
            
        # 3. SHOW SUCCESS MESSAGE
        st.success('Password modified successfully! Please log in again with your new password.')
        
except Exception as e:
    st.error(e)

st.divider()
st.subheader("App Preferences 🎨")

# 1. Get the current user's specific data dictionary
current_user_data = config['credentials']['usernames'][st.session_state["username"]]

# 2. Find their existing default (or use "S Sprint" if they don't have one yet)
# We use .get() so the app doesn't crash if the key doesn't exist yet
current_default = current_user_data.get('default_group', "S Sprint")

# 3. The Dropdown Widget
# We define the list of options
groups = ["S Sprint", "L Sprint",  "Hurdles", "Distance", "Jumps", "Throws", "Multi"]

# We find the index of their current default so the box starts on the right item
default_index = groups.index(current_default) if current_default in groups else 0

selected_group = st.selectbox("Choose your Default Event Group:", groups, index=default_index)

# 4. Save if changed
if st.button("Save Preference"):
    # ---------------------------------------------------------
    # ❓ QUESTION: How do we update the config variable in memory?
    # We need to assign 'selected_group' to the 'default_group' key 
    # inside the 'current_user_data' dictionary.
    # Write that line of code here:
    current_user_data["default_group"] = selected_group
    
    # 5. Write to Disk (The part you already know!)
    with open('config.yaml', 'w') as file:
        yaml.dump(config, file, default_flow_style=False)
        
    st.success(f"✅ Default group saved as **{selected_group}**!")
    time.sleep(1)
    st.rerun()
