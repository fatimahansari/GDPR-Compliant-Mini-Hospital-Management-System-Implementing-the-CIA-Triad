import streamlit as st
from database import log_action, get_raw_patient_data
import pandas as pd

if not st.session_state.authenticated or st.session_state.userrole != "doctor":
    st.error("Access Denied: Doctors only. ")
    st.stop()
    
#logging page viewed 
if st.session_state.userid:
    log_action(st.session_state.userid, st.session_state.userrole, 'Viewed Doctor Dashboard')
    
st.title(f"Doctor View - Welcome {st.session_state.username}")

#displaying patient records
st.header("Patient Records")
got_data, data = get_raw_patient_data()
if got_data:
    # Show only relevant columns for doctors
    display_columns = ['patient_id', 'name', 'contact', 'diagnosis', 'date_added']
    available_columns = [col for col in display_columns if col in data.columns]
    
    # Create display dataframe with only relevant columns
    display_data = data[available_columns].copy()
    
    st.dataframe(display_data, use_container_width=True, hide_index=True)
    
    # Show statistics
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Patients", len(display_data))
    with col2:
        if 'diagnosis' in display_data.columns:
            unique_diagnoses = display_data['diagnosis'].nunique()
            st.metric("Unique Diagnoses", unique_diagnoses)
    with col3:
        if 'date_added' in display_data.columns:
            recent_patients = len(display_data)
            st.metric("All Patients", recent_patients)
    
else:
    st.info(data)