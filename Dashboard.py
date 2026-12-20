import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy.optimize import curve_fit
from datetime import date

st.set_page_config(page_title="All-Occasion Data Dashboard", layout="wide")
st.title("Interactive All-Occasion Data Dashboard")

if "custom_data" not in st.session_state:
    st.session_state.custom_data = pd.DataFrame(columns=["Date", "Item", "Category", "Amount"])
if "chart_reset_count" not in st.session_state:
    st.session_state.chart_reset_count = 0

def michaelis_menten(S, Vmax, Km):
    return (Vmax * S) / (Km + S)

st.sidebar.header("1. Add Your Data")
input_method = st.sidebar.radio(
    "Choose data source:",
    ["Upload CSV / Excel", "Add Entries via Form", "Edit Table Manually"]
)

df = None

if input_method == "Upload CSV / Excel":
    uploaded_file = st.sidebar.file_uploader("Upload your file", type=["csv", "xlsx", "xls"])
    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file) if uploaded_file.name.endswith(".csv") else pd.read_excel(uploaded_file)
    else:
        st.info("Upload a CSV or Excel file in the sidebar, or switch to Edit Table Manually to test charts right away.")

elif input_method == "Add Entries via Form":
    st.subheader("Add a New Record")
    with st.form("entry_form", clear_on_submit=True):
        col_a, col_b, col_c, col_d = st.columns(4)
        entry_date = col_a.date_input("Date", value=date.today())
        entry_item = col_b.text_input("Item / Label", placeholder="e.g., Sample 1")
        entry_category = col_c.selectbox("Category", ["General", "Control", "Treatment A", "Treatment B", "Other"])
        entry_amount = col_d.number_input("Value", min_value=0.0, step=1.0)

        if st.form_submit_button("Add Entry"):
            if entry_item.strip() == "":
                st.warning("Please enter an Item / Label before adding.")
            else:
                new_row = pd.DataFrame([{
                    "Date": str(entry_date),
                    "Item": entry_item,
                    "Category": entry_category,
                    "Amount": entry_amount
                }])
                st.session_state.custom_data = pd.concat([st.session_state.custom_data, new_row], ignore_index=True)
                st.success(f"Added '{entry_item}'!")

    df = st.session_state.custom_data
    if not df.empty:
        if st.button("Clear All Entries"):
            st.session_state.custom_data = pd.DataFrame(columns=["Date", "Item", "Category", "Amount"])
            st.rerun()
    else:
        st.info("Fill out the form above and click Add Entry to start building your dashboard.")

else:
    st.subheader("Enter or Edit Data")
    st.caption("Click the + row at the bottom to add rows, or double-click any cell to type your own values.")
    starter_data = pd.DataFrame({
        "Substrate_mM": [0.0, 0.5, 1.0, 2.5, 5.0, 10.0, 20.0],
        "Velocity_uM_min": [0.0, 12.1, 20.4, 33.8, 43.2, 50.1, 54.6],
        "Condition": ["Control"] * 7
    })
    df = st.data_editor(starter_data, num_rows="dynamic", use_container_width=True)

if df is not None and not df.empty:
    all_cols = df.columns.tolist()
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    category_cols = df.select_dtypes(exclude=["number"]).columns.tolist()

    if not numeric_cols:
        st.warning("Your dataset needs at least one numeric column to calculate metrics and build charts.")
    else:
        st.sidebar.header("2. Choose Occasion & Chart")
        chart_type = st.sidebar.selectbox(
            "Select Graph Type:",
            [
                "Bar Chart (Compare Categories)",
                "Line Graph (Trends & Time Series)",
                "Scatter + Linear Trendline (Calibration / Correlation)",
                "Michaelis-Menten Curve (Enzyme Kinetics)",
                "Pie / Donut Chart (Share of Total)",
                "Box Plot (Spread & Outliers)",
                "Histogram (Frequency Distribution)"
            ]
        )

        chart_tips = {
            "Bar Chart (Compare Categories)": "Compares values side-by-side from highest to lowest.",
            "Line Graph (Trends & Time Series)": "Tracks changes over time or ordered steps (e.g., Absorbance vs. Time).",
            "Scatter + Linear Trendline (Calibration / Correlation)": "Plots two number columns with a best-fit straight line (y = mx + c).",
            "Michaelis-Menten Curve (Enzyme Kinetics)": "Fits a saturation curve to Substrate [S] (X) vs. Reaction Velocity v (Y) to find Vmax and Km.",
            "Pie / Donut Chart (Share of Total)": "Shows each category's percentage contribution to the 100% total.",
            "Box Plot (Spread & Outliers)": "Displays the median, quartiles, and outliers across groups.",
            "Histogram (Frequency Distribution)": "Shows how frequently values fall into numeric ranges."
        }
        st.sidebar.caption(chart_tips[chart_type])

        is_xy_numeric = any(k in chart_type for k in ["Scatter", "Michaelis-Menten"])
        if is_xy_numeric and len(numeric_cols) >= 2:
            x_options = numeric_cols
            default_x, default_y = 0, 1
        else:
            x_options = all_cols
            default_x, default_y = 0, 0

        x_axis = st.sidebar.selectbox("Horizontal Axis (X):", options=x_options, index=default_x)
        y_axis = st.sidebar.selectbox("Vertical Axis (Y - Numeric):", options=numeric_cols, index=default_y)

        color_col = st.sidebar.selectbox(
            "Group / Color By (Optional):",
            options=["None"] + category_cols,
            index=1 if len(category_cols) > 0 else 0
        )
        color_param = None if color_col == "None" else color_col

        if category_cols:
            st.sidebar.header("3. Filter Data")
            filter_col = st.sidebar.selectbox("Filter column:", category_cols)
            unique_vals = df[filter_col].dropna().unique().tolist()
            chosen_vals = st.sidebar.multiselect(f"Include {filter_col}:", options=unique_vals, default=unique_vals)
            df = df[df[filter_col].isin(chosen_vals)]

        st.divider()

        col1, col2, col3, col4 = st.columns(4)
        col1.metric(f"Total {y_axis}", f"{df[y_axis].sum():,.2f}")
        col2.metric(f"Average {y_axis}", f"{df[y_axis].mean():,.2f}")
        col3.metric(f"Max {y_axis}", f"{df[y_axis].max():,.2f}")
        col4.metric("Total Records", f"{len(df):,}")

        st.divider()

        chart_col, table_col = st.columns([2, 1])

        with chart_col:
            header_col, btn_col = st.columns([3, 1])
            header_col.subheader(f"{y_axis.replace('_', ' ')} vs. {x_axis.replace('_', ' ')}")

            if btn_col.button("Reset Axes"):
                st.session_state.chart_reset_count += 1

            clean_labels = {
                x_axis: x_axis.replace("_", " ").title(),
                y_axis: y_axis.replace("_", " ").title()
            }
            if color_param:
                clean_labels[color_param] = color_param.replace("_", " ").title()

            if chart_type == "Bar Chart (Compare Categories)":
                plot_df = df.sort_values(by=y_axis, ascending=False)
                fig = px.bar(plot_df, x=x_axis, y=y_axis, color=color_param, text_auto=".2s", labels=clean_labels, template="plotly_white")
                fig.update_traces(textposition="outside")

            elif chart_type == "Line Graph (Trends & Time Series)":
                fig = px.line(df, x=x_axis, y=y_axis, color=color_param, markers=True, text=y_axis, labels=clean_labels, template="plotly_white")
                fig.update_traces(textposition="top center")

            elif chart_type == "Scatter + Linear Trendline (Calibration / Correlation)":
                cols_to_use = [x_axis, y_axis] + ([color_param] if color_param else [])
                clean_df = df[cols_to_use].dropna()
                fig = px.scatter(clean_df, x=x_axis, y=y_axis, color=color_param, labels=clean_labels, template="plotly_white")
                fig.update_traces(marker=dict(size=11, line=dict(width=1, color="DarkSlateGrey")))

                if len(clean_df) >= 2 and pd.api.types.is_numeric_dtype(clean_df[x_axis]):
                    x_vals = clean_df[x_axis].to_numpy(dtype=float)
                    y_vals = clean_df[y_axis].to_numpy(dtype=float)
                    slope, intercept = np.polyfit(x_vals, y_vals, 1)
                    y_pred = slope * x_vals + intercept
                    ss_res = np.sum((y_vals - y_pred) ** 2)
                    ss_tot = np.sum((y_vals - np.mean(y_vals)) ** 2)
                    r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

                    x_line = np.linspace(x_vals.min(), x_vals.max(), 100)
                    y_line = slope * x_line + intercept
                    fig.add_trace(go.Scatter(x=x_line, y=y_line, mode="lines", name=f"Best Fit (y = {slope:.3f}x + {intercept:.3f})", line=dict(color="crimson", dash="dash", width=2)))
                    st.info(f"Linear Fit: y = {slope:.4f}x + {intercept:.4f}  |  R-squared = {r_squared:.4f}")

            elif chart_type == "Michaelis-Menten Curve (Enzyme Kinetics)":
                cols_to_use = [x_axis, y_axis] + ([color_param] if color_param else [])
                clean_df = df[cols_to_use].dropna()
                fig = px.scatter(clean_df, x=x_axis, y=y_axis, color=color_param, labels=clean_labels, template="plotly_white")
                fig.update_traces(marker=dict(size=11, color="#1f77b4", line=dict(width=1, color="black")))

                if len(clean_df) >= 3 and pd.api.types.is_numeric_dtype(clean_df[x_axis]):
                    x_vals = clean_df[x_axis].to_numpy(dtype=float)
                    y_vals = clean_df[y_axis].to_numpy(dtype=float)
                    try:
                        p0 = [np.max(y_vals), np.median(x_vals[x_vals > 0]) if np.any(x_vals > 0) else 1.0]
                        popt, _ = curve_fit(michaelis_menten, x_vals, y_vals, p0=p0, bounds=(0, np.inf))
                        vmax_fit, km_fit = popt

                        y_pred = michaelis_menten(x_vals, vmax_fit, km_fit)
                        ss_res = np.sum((y_vals - y_pred) ** 2)
                        ss_tot = np.sum((y_vals - np.mean(y_vals)) ** 2)
                        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

                        x_smooth = np.linspace(0, x_vals.max() * 1.05, 200)
                        y_smooth = michaelis_menten(x_smooth, vmax_fit, km_fit)
                        fig.add_trace(go.Scatter(x=x_smooth, y=y_smooth, mode="lines", name="Michaelis-Menten Fit", line=dict(color="#d62728", width=3)))
                        fig.add_hline(y=vmax_fit, line_dash="dot", line_color="gray", annotation_text=f"Vmax = {vmax_fit:.2f}")
                        fig.add_vline(x=km_fit, line_dash="dot", line_color="green", annotation_text=f"Km = {km_fit:.2f}")
                        st.success(f"Kinetic Parameters: Vmax = {vmax_fit:.2f} | Km = {km_fit:.2f} | R-squared = {r_squared:.4f}")
                    except Exception:
                        st.warning("Could not converge on a Michaelis-Menten curve. Ensure X is Substrate Concentration [S] >= 0 and Y is Reaction Velocity.")
                else:
                    st.warning("Select numeric columns for both Substrate [S] (X) and Reaction Velocity (Y) with at least 3 data points.")

            elif chart_type == "Pie / Donut Chart (Share of Total)":
                pie_df = df.groupby(x_axis, as_index=False)[y_axis].sum()
                fig = px.pie(pie_df, names=x_axis, values=y_axis, hole=0.35, labels=clean_labels, template="plotly_white")
                fig.update_traces(textposition="inside", textinfo="percent+label")

            elif chart_type == "Box Plot (Spread & Outliers)":
                fig = px.box(df, x=x_axis if x_axis != y_axis else None, y=y_axis, color=color_param, points="all", labels=clean_labels, template="plotly_white")

            elif chart_type == "Histogram (Frequency Distribution)":
                fig = px.histogram(df, x=y_axis, color=color_param, text_auto=True, labels=clean_labels, template="plotly_white")

            fig.update_layout(
                font=dict(size=14),
                legend_title_text=color_param.replace("_", " ").title() if color_param else "",
                margin=dict(t=40, b=40, l=40, r=40)
            )

            dynamic_key = f"chart_{chart_type}_{x_axis}_{y_axis}_{color_col}_{st.session_state.chart_reset_count}"
            st.plotly_chart(fig, use_container_width=True, key=dynamic_key)

        with table_col:
            st.subheader("Current Data")
            st.dataframe(df, use_container_width=True)

            csv_data = df.to_csv(index=False).encode("utf-8")
            st.download_button(label="Download Data as CSV", data=csv_data, file_name="dashboard_data.csv", mime="text/csv")

