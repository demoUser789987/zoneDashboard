
import pandas as pd
import streamlit as st
import datetime 
import calendar
from utils import get_access_token, get_site_id, get_dataframe
import os

client_id = st.secrets["CLIENT_ID"]
client_secret = st.secrets["CLIENT_SECRET"]
tenant_id = st.secrets["TENANT_ID"]

# ===============================
# PAGE SETUP
# ===============================
st.set_page_config(layout="wide")

st.markdown(
    """
    <style>
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
        max-width: 100%;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# ===============================
# LOAD MAIN DATA
# ===============================
access_token = get_access_token(client_id, client_secret, tenant_id)
site_id = get_site_id(access_token)

df = get_dataframe(
    access_token=access_token,
    site_id=site_id,
    file_path="General/7)%20Analytics/3.FY_2026-2027/Reporting/2.%20Generation%20Numbers/Actual%20Generation/Portfolio_Daywise_raw data-2026_27.xlsx",   # or full SharePoint path if needed
    sheet_name="ComanDGR",
    head_col=1
)

df.columns = df.columns.str.strip()
df.rename(columns={df.columns[1]: 'Date'}, inplace=True)
df.rename(columns={df.columns[2]: 'sitename'}, inplace=True)
df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
df["Date_only"] = df["Date"].dt.date


# ===============================
# MAIN ZONE LOGIC (DO NOT CHANGE)
# ===============================
def assign_zone(site):
    site = str(site).upper()

    if site.startswith("PB"):
        return "North_1"
    elif site.startswith("UP"):
        return "North_2"
    elif site.startswith(("AS", "BR", "CG")):
        return "East"
    elif site.startswith(("RJ", "GJ")):
        return "Rajasthan_1"
    elif site.startswith("SECI"):
        return "Rajasthan_2"
    elif site.startswith(("AP", "KA", "TG", "MH")):
        return "South"
    else:
        return "Unknown Zone"

df["Zone"] = df["sitename"].apply(assign_zone)

# ===============================
# LOAD BUDGET SHEET (NEW FILE)
# ===============================
budget_df = get_dataframe(
    access_token=access_token,
    site_id=site_id,
    file_path="General/7)%20Analytics/1.%20FY_2024-2025/11.Analytics%20Employee/1.%20Vaibhav/VaibhavSingla/BudgetSheet.xlsx",
    sheet_name="Sheet2",
    head_col=1
)

# st.write(budget_df.columns.tolist())

budget_df.columns = budget_df.columns.astype(str).str.strip()


# ===============================
# BUDGET ZONE LOGIC
# ===============================
def assign_budget_zone(site):
    site = str(site).upper()

    if "PUNJAB" in site:
        return "North_1"
    elif "UTTAR PRADESH" in site:
        return "North_2"
    elif any(x in site for x in ["ASSAM", "BIHAR", "CHHATTISGARH"]):
        return "East"
    elif "RAJASTHAN" in site:
        return "Rajasthan_1"
    elif "SECI" in site:
        return "Rajasthan_2"
    elif any(x in site for x in ["ANDHRA PRADESH", "KARNATAKA", "TELANGANA", "MAHARASHTRA"]):
        return "South"
    else:
        return "Unknown Zone"

# ===============================
# UI
# ===============================
st.title("📊 Zone Wise Energy Dashboard")

selected_date = st.date_input("Select Date")
days_in_month = calendar.monthrange(selected_date.year, selected_date.month)[1]



report_type = st.selectbox(
    "Select Report Type",
    ["Daily", "MTD", "YTD"]
)

# ===============================
# FILTER MAIN DATA
# ===============================
filtered_df = df[df["Date_only"] == selected_date]

# ===============================
# COLUMN SELECTION
# ===============================
if report_type == "Daily":
    gen_col = "Net Export Generation (MWh)"
    ins_col = "Titl Insolation\nKWh/Sq.m"
    bdp_col = "BD_Plant (MWh)"
    bdg_col = "BD_Grid (MWh)"
    dc_col = "DC Capacity (MWp)"

elif report_type == "MTD":
    gen_col = "Net Export Generation (MWh).1"
    ins_col = "Titl Insolation\nKWh/Sq.m.1"
    bdp_col = "BD_Plant (MWh).1"
    bdg_col = "BD_Grid (MWh).1"
    dc_col = "DC Capacity (MWp).1"

else:
    gen_col = "Net Export Generation (MWh).2"
    ins_col = "Titl Insolation\nKWh/Sq.m.2"
    bdp_col = "BD_Plant (MWh).2"
    bdg_col = "BD_Grid (MWh).2"
    dc_col = "DC Capacity (MWp).2"

# ===============================
# ===============================
# FILTER BUDGET BY MONTH + DAILY CONVERSION
# ===============================

selected_month = selected_date.strftime("%b").strip()

# keep only selected month
budget_df["Month"] = budget_df["Month"].astype(str).str.strip()
budget_df = budget_df[budget_df["Month"] == selected_month]



# convert monthly → daily per plant
budget_df["Daily Ex"] = budget_df["Ex"] / days_in_month

# assign zone per plant
budget_df["Zone"] = budget_df["Plant"].apply(assign_budget_zone)

# group by zone using DAILY values
budget_zone = (
    budget_df.groupby("Zone")["Daily Ex"]
    .sum()
    .reset_index()
)

budget_zone.rename(columns={"Daily Ex": "Budget Ex"}, inplace=True)


# ===============================
# POA CALCULATION (ADD ONLY)
# ===============================

# DC conversion
budget_df["DC_kW"] = budget_df["DC Capacity"] / 1000

# daily POA
budget_df["Daily_POA"] = budget_df["POA"] / days_in_month

# weighted POA per site
budget_df["Weighted_POA"] = budget_df["Daily_POA"] * budget_df["DC_kW"]

# zone assign (same function you already use)
budget_df["Zone"] = budget_df["Plant"].apply(assign_budget_zone)

# zone aggregation
budget_zone_poa = budget_df.groupby("Zone").agg(
    POA_num=("Weighted_POA", "sum"),
    DC_total=("DC_kW", "sum")
).reset_index()

# final POA per zone
budget_zone_poa["Budget POA"] = budget_zone_poa.apply(
    lambda x: 0 if x["DC_total"] == 0 else x["POA_num"] / x["DC_total"],
    axis=1
)

budget_zone_poa = budget_zone_poa[
    ["Zone", "DC_total", "Budget POA"]
]

# ===============================
# BUDGET PA CALCULATION (ADD THIS BLOCK ONLY)
# ===============================

# ensure numeric safety
budget_df["PA"] = pd.to_numeric(budget_df["PA"], errors="coerce").fillna(0)
budget_df["Ex"] = pd.to_numeric(budget_df["Ex"], errors="coerce").fillna(0)




budget_pa_zone = budget_df.groupby("Zone").apply(
    lambda x: 0 if (x["PA"].sum() + x["Ex"].sum()) == 0
    else (1 - (x["PA"].sum() / (x["PA"].sum() + x["Ex"].sum()))) * 100
).reset_index(name="Budget PA")


budget_ga_zone = budget_df.groupby("Zone").apply(
    lambda x: 0 if (x["GA"].sum() + x["Ex"].sum()) == 0
    else (1 - (x["GA"].sum() / (x["GA"].sum() + x["Ex"].sum()))) * 100
).reset_index(name="Budget GA")


budget_zone_poa.rename(
    columns={"DC_total": "Budget DC Capacity"},
    inplace=True
)

# ===============================
# MAIN ZONE CALCULATION
# ===============================
zone_data = []

for zone, group in filtered_df.groupby("Zone"):

    total_generation = group[gen_col].sum()

    bd_plant_sum = group[bdp_col].sum()
    total_bd_plant = 0 if (bd_plant_sum + total_generation) == 0 else (1 - (bd_plant_sum / (bd_plant_sum + total_generation))) * 100

    bd_grid_sum = group[bdg_col].sum()
    total_bd_grid = 0 if (bd_grid_sum + total_generation) == 0 else (1 - (bd_grid_sum / (bd_grid_sum + total_generation))) * 100

    total_dc = group[dc_col].sum()

    weighted_insolation = 0 if total_dc == 0 else (group[ins_col] * group[dc_col]).sum() / total_dc

    pr = 0 if (weighted_insolation == 0 or total_dc == 0) else (total_generation / (weighted_insolation * total_dc)) * 100

    zone_data.append({
        "Zone": zone,
        "Generation (MWh)": round(total_generation, 2),
        "Insolation (kWh/m²)": round(weighted_insolation, 3),
        "PR": round(pr, 3),
        "BD Plant (MWh)": round(total_bd_plant, 2),
        "BD Grid (MWh)": round(total_bd_grid, 2),
        "DC Capacity (MWp)": round(total_dc, 2)
    })

zone_result = pd.DataFrame(zone_data)

# ===============================
# MERGE BUDGET (FINAL FIX)
# ===============================
zone_result = zone_result.merge(budget_zone, on="Zone", how="left")
zone_result = zone_result.merge(budget_zone_poa, on="Zone", how="left")
zone_result = zone_result.merge(budget_pa_zone, on="Zone", how="left")
zone_result = zone_result.merge(budget_ga_zone, on="Zone", how="left")


zone_result["Budget PA"] = zone_result["Budget PA"].fillna(0)
zone_result["Budget GA"] = zone_result["Budget GA"].fillna(0)
zone_result["Budget Ex"] = zone_result["Budget Ex"].fillna(0)
zone_result["Budget POA"] = zone_result["Budget POA"].fillna(0)
zone_result["Budget DC Capacity"] = zone_result["Budget DC Capacity"].fillna(0)


zone_result["Budget PR"] = zone_result.apply(
    lambda x: 0
    if x["Budget POA"] == 0 or x["Budget DC Capacity"] == 0
    else (
        x["Budget Ex"] /
        (x["Budget POA"] * x["Budget DC Capacity"])
    ) * 100,
    axis=1
)

# ===============================
# OUTPUT
# ===============================
if zone_result.empty:
    st.warning("No data available for selected date.")
else:

    st.success(f"{report_type} Zone Wise Data")

    col1, col2, col3 = st.columns([1, 4, 1])

    with col1:
        st.image("azlogo.png", width=170)

    with col2:
        st.markdown(
            "<h3 style='text-align:center;'>Portfolio Daily Generation Report</h3>",
            unsafe_allow_html=True
        )

    with col3:
        st.markdown(
            f"<div style='text-align:right;'><b>Date</b><br>{selected_date.strftime('%d-%b-%Y')}</div>",
            unsafe_allow_html=True
        )

    zone_result = zone_result.rename(columns={
        "Generation (MWh)": "Actual Energy Generation",
        "Insolation (kWh/m²)": "Actual Insolation",
        "PR": "PR%",
        "BD Plant (MWh)": "Actual PA %",
        "BD Grid (MWh)": "Actual GA %",
        "DC Capacity (MWp)": "DC Capacity"
    })

    zone_result["Actual Energy Generation"] = zone_result["Actual Energy Generation"] / 1000
    zone_result["Budget Ex"] = zone_result["Budget Ex"] / 1000

    zone_result["Ex_Variance_%"] = zone_result.apply(
    lambda x: 0 if x["Budget Ex"] == 0
    else ((x["Actual Energy Generation"] / x["Budget Ex"]) - 1) * 100,
    axis=1
    )
    
    zone_result["POA_Variance_%"] = zone_result.apply(
    lambda x: 0 if x["Budget POA"] == 0
    else ((x["Actual Insolation"] / x["Budget POA"]) - 1) * 100,
    axis=1
    )
    
    zone_result["PR_Variance_%"] = zone_result.apply(
    lambda x: 0 if x["Budget PR"] == 0
    else ((x["PR%"] / x["Budget PR"]) - 1) * 100,
    axis=1
    )
    
    zone_result["PA_Variance_%"] = zone_result.apply(
    lambda x: 0 if x["Budget PA"] == 0
    else ((x["Actual PA %"] / x["Budget PA"]) - 1) * 100,
    axis=1
    )
    
    zone_result["GA_Variance_%"] = zone_result.apply(
    lambda x: 0 if x["Budget GA"] == 0
    else ((x["Actual GA %"] / x["Budget GA"]) - 1) * 100,
    axis=1
    )


    

    desired_order = [
    "Zone",
    "Budget Ex",
    "Actual Energy Generation",
    "Ex_Variance_%",

    "Budget POA",
    "Actual Insolation",
    "POA_Variance_%",

    "Budget PR",
    "PR%",
    "PR_Variance_%",

    "Budget PA",
    "Actual PA %",
    "PA_Variance_%",

    "Budget GA",
    "Actual GA %",
    "GA_Variance_%"
    ]

    zone_result = zone_result.reindex(columns=desired_order)

    zone_result = zone_result.round(2)
    # Final column names for display
    zone_result = zone_result.rename(columns={
    "Budget Ex": "Bud Gen (GWh)",
    "Actual Energy Generation": "Act Gen (GWh)",
    "Ex_Variance_%": "Energy Variance (%)",

    "Budget POA": "Bud. Ins (KWh/m2)",
    "Actual Insolation": "Act. Ins (KWh/m2)",
    "POA_Variance_%": "POA Variance (%)",

    "Budget PR": "Bud. PR (%)",
    "PR%": "Act. PR (%)",
    "PR_Variance_%": "PR Variance (%)", 
    "Budget PA": "Bud. PA (%)",
    "Actual PA %": "Act. PA (%)",
    "PA_Variance_%": "PA Variance (%)",

    "Budget GA": "Bud. GA (%)",
    "Actual GA %": "Act. GA (%)",
    "GA_Variance_%": "GA Variance (%)"
    })
    
    st.dataframe(
    zone_result.style.format({
        "Bud Gen (GWh)": "{:.2f}",
        "Act Gen (GWh)": "{:.2f}",
        "Energy Variance (%)": "{:.2f}",

        "Bud. Ins (KWh/m2)": "{:.2f}",
        "Act. Ins (KWh/m2)": "{:.2f}",
        "POA Variance (%)": "{:.2f}",

        "Bud. PR (%)": "{:.2f}",
        "Act. PR (%)": "{:.2f}",
        "PR Variance (%)": "{:.2f}",

        "Bud. PA (%)": "{:.2f}",
        "Act. PA (%)": "{:.2f}",
        "PA Variance (%)": "{:.2f}",

        "Bud. GA (%)": "{:.2f}",
        "Act. GA (%)": "{:.2f}",
        "GA Variance (%)": "{:.2f}"
    }),
        use_container_width=True,
        hide_index=True
    )
    # zone_result = zone_result.round(2)
    # st.table(zone_result)

