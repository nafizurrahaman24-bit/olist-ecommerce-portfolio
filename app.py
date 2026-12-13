from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import kagglehub
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

DATASET_HANDLE = "olistbr/brazilian-ecommerce"
REQUIRED_TABLES = {
    "olist_orders_dataset",
    "olist_order_items_dataset",
    "olist_products_dataset",
    "olist_order_reviews_dataset",
}


@st.cache_data(show_spinner="Downloading the Olist dataset from Kaggle...")
def load_from_kaggle() -> dict[str, pd.DataFrame]:
    """Download the public Olist dataset and load the tables used by this project."""
    token = os.getenv("KAGGLE_API_TOKEN", "")
    try:
        token = token or st.secrets.get("KAGGLE_API_TOKEN", "")
    except Exception:
        pass

    if token:
        os.environ["KAGGLE_API_TOKEN"] = str(token)

    dataset_path = Path(kagglehub.dataset_download(DATASET_HANDLE))
    tables = {
        file.stem: pd.read_csv(file, low_memory=False)
        for file in dataset_path.rglob("*.csv")
        if file.stem in REQUIRED_TABLES
        or file.stem == "product_category_name_translation"
    }
    missing = REQUIRED_TABLES.difference(tables)
    if missing:
        raise FileNotFoundError(
            "The Kaggle download is missing required tables: "
            + ", ".join(sorted(missing))
        )
    return tables


@st.cache_data
def load_from_zip(zip_bytes: bytes) -> dict[str, pd.DataFrame]:
    """Load the required CSV files from a Kaggle dataset ZIP upload."""
    tables = {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        for member in archive.namelist():
            if not member.lower().endswith(".csv"):
                continue
            table_name = Path(member).stem
            if table_name in REQUIRED_TABLES or table_name == "product_category_name_translation":
                with archive.open(member) as csv_file:
                    tables[table_name] = pd.read_csv(csv_file, low_memory=False)

    missing = REQUIRED_TABLES.difference(tables)
    if missing:
        raise ValueError(
            "This ZIP does not contain the required Olist CSV files: "
            + ", ".join(sorted(missing))
        )
    return tables


def prepare_analysis_tables(
    tables: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create item-level sales and order-level delivery/review analysis tables."""
    orders = tables["olist_orders_dataset"].copy()
    order_items = tables["olist_order_items_dataset"].copy()
    products = tables["olist_products_dataset"].copy()
    reviews = tables["olist_order_reviews_dataset"].copy()

    date_columns = [
        "order_purchase_timestamp",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for column in date_columns:
        orders[column] = pd.to_datetime(orders[column], errors="coerce", utc=True)

    orders["purchase_year"] = orders["order_purchase_timestamp"].dt.year
    orders["purchase_month"] = orders["order_purchase_timestamp"].dt.strftime("%Y-%m")

    product_categories = products[
        ["product_id", "product_category_name"]
    ].copy()

    translation = tables.get("product_category_name_translation")
    if translation is not None:
        translation = translation[
            ["product_category_name", "product_category_name_english"]
        ].drop_duplicates("product_category_name")
        product_categories = product_categories.merge(
            translation,
            on="product_category_name",
            how="left",
            validate="many_to_one",
        )
        product_categories["category"] = (
            product_categories["product_category_name_english"]
            .fillna(product_categories["product_category_name"])
        )
    else:
        product_categories["category"] = product_categories["product_category_name"]

    product_categories["category"] = product_categories["category"].fillna("Unknown")

    sales = order_items.merge(
        product_categories[["product_id", "category"]],
        on="product_id",
        how="left",
        validate="many_to_one",
    )
    sales = sales.merge(
        orders[
            [
                "order_id",
                "order_status",
                "order_purchase_timestamp",
                "purchase_year",
                "purchase_month",
            ]
        ],
        on="order_id",
        how="left",
        validate="many_to_one",
    )
    sales = sales[
        (sales["order_status"] == "delivered")
        & sales["price"].notna()
    ].copy()

    reviews_by_order = (
        reviews.groupby("order_id", as_index=False)
        .agg(review_score=("review_score", "mean"))
    )
    delivery = orders.merge(
        reviews_by_order,
        on="order_id",
        how="left",
        validate="one_to_one",
    )
    delivery = delivery[
        delivery["order_status"] == "delivered"
    ].dropna(
        subset=[
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
            "review_score",
        ]
    ).copy()

    delivery["delay_days"] = (
        (
            delivery["order_delivered_customer_date"]
            - delivery["order_estimated_delivery_date"]
        ).dt.total_seconds()
        / 86_400
    )
    delivery["delivery_group"] = np.where(
        delivery["delay_days"] > 0,
        "Late",
        "On time or early",
    )

    return sales, delivery


def currency_scale(max_value: float) -> tuple[float, str]:
    """Select an axis unit that keeps currency labels readable."""
    if max_value >= 1_000_000:
        return 1_000_000, "R$ millions"
    if max_value >= 1_000:
        return 1_000, "R$ thousands"
    return 1, "R$"


st.set_page_config(
    page_title="Olist E-Commerce Analysis",
    page_icon="🛒",
    layout="wide",
)

st.title("Olist Marketplace Performance")
st.caption(
    "A Python portfolio analysis of product-category sales and delivery "
    "experience in Brazil’s historical e-commerce marketplace data."
)

try:
    tables = load_from_kaggle()
except Exception as download_error:
    st.info(
        "The automatic Kaggle download was unavailable. Configure a Kaggle "
        "API token in Streamlit Secrets or upload the dataset ZIP below."
    )
    with st.expander("Kaggle download details and setup"):
        st.caption(f"Download error: {download_error}")
        st.markdown(
            "If Kaggle requests consent, accept the dataset terms while "
            "signed in to Kaggle, then configure an API token for this app."
        )
    with st.expander("How to configure a Kaggle token"):
        st.markdown(
            "Create a Kaggle API token, accept the dataset terms on Kaggle, "
            "then add this secret in your Streamlit app settings:"
        )
        st.code('KAGGLE_API_TOKEN = "your-token"', language="toml")
        st.caption("Keep the token in Streamlit Secrets; never commit it to GitHub.")

    uploaded_zip = st.file_uploader(
        "Upload the Olist Brazilian E-Commerce dataset ZIP",
        type=["zip"],
    )
    if uploaded_zip is None:
        st.stop()

    try:
        tables = load_from_zip(uploaded_zip.getvalue())
    except Exception as upload_error:
        st.error(f"Could not read that ZIP file: {upload_error}")
        st.stop()

try:
    sales, delivery = prepare_analysis_tables(tables)
except Exception as data_error:
    st.error(f"Could not prepare the Olist tables: {data_error}")
    st.stop()

period_start = sales["order_purchase_timestamp"].min()
period_end = sales["order_purchase_timestamp"].max()
if pd.notna(period_start) and pd.notna(period_end):
    st.caption(
        "Purchase period in the loaded data: "
        f"{period_start:%b %Y} to {period_end:%b %Y}."
    )

st.sidebar.header("Dashboard filters")
st.sidebar.caption(
    "The year filter affects both analysis sections. "
    "The category filter affects category sales charts only."
)
available_years = sorted(
    sales["purchase_year"].dropna().astype(int).unique().tolist()
)
year_options: list[str | int] = ["All years"] + available_years
selected_year = st.sidebar.selectbox("Purchase year", year_options)
top_n = st.sidebar.slider("Categories to display", min_value=5, max_value=15, value=10)

category_options = sorted(sales["category"].dropna().unique().tolist())
selected_categories = st.sidebar.multiselect(
    "Product categories",
    options=category_options,
    help="Leave empty to include all categories.",
)

sales_period = sales.copy()
delivery_period = delivery.copy()
if selected_year != "All years":
    year_value = int(selected_year)
    sales_period = sales_period[sales_period["purchase_year"] == year_value]
    delivery_period = delivery_period[
        delivery_period["purchase_year"] == year_value
    ]

sales_for_categories = sales_period.copy()
if selected_categories:
    sales_for_categories = sales_for_categories[
        sales_for_categories["category"].isin(selected_categories)
    ]

total_sales = sales_period["price"].sum()
delivered_orders = sales_period["order_id"].nunique()
late_rate = (
    (delivery_period["delay_days"] > 0).mean() * 100
    if not delivery_period.empty
    else np.nan
)
average_review = (
    delivery_period["review_score"].mean()
    if not delivery_period.empty
    else np.nan
)

metric_columns = st.columns(4)
metric_columns[0].metric(
    "Delivered orders (all categories)", f"{delivered_orders:,}"
)
metric_columns[1].metric(
    "Item sales value (all categories)", f"R$ {total_sales:,.0f}"
)
metric_columns[2].metric(
    "Late delivery rate (reviewed orders)",
    f"{late_rate:.1f}%" if pd.notna(late_rate) else "N/A",
)
metric_columns[3].metric(
    "Average review score",
    f"{average_review:.2f} / 5" if pd.notna(average_review) else "N/A",
)
st.caption(
    "Item sales value sums product prices in Brazilian reais (BRL); "
    "it excludes freight and business costs, so it is not profit."
)

# Question 1: category sales
category_summary = (
    sales_for_categories.groupby("category", as_index=False)
    .agg(
        item_sales_value=("price", "sum"),
        delivered_orders=("order_id", "nunique"),
    )
)
if category_summary.empty:
    st.warning(
        "No category sales match this year and category selection. "
        "Change the filters to see category results."
    )
else:
    max_category_sales = float(category_summary["item_sales_value"].max())
    divisor, currency_label = currency_scale(max_category_sales)
    category_summary["sales_scaled"] = (
        category_summary["item_sales_value"] / divisor
    )

    top_sales = category_summary.nlargest(top_n, "item_sales_value")
    top_orders = category_summary.nlargest(top_n, "delivered_orders")

    st.subheader("Question 1 — Which product categories deserve more attention?")
    st.caption(
        "Compare delivered-order item sales value and order volume. "
        "The highest-ranked categories appear first."
    )

    left, right = st.columns(2)

    with left:
        revenue_figure = px.bar(
            top_sales,
            x="sales_scaled",
            y="category",
            orientation="h",
            hover_data={
                "item_sales_value": ":,.2f",
                "delivered_orders": ":,",
                "sales_scaled": False,
            },
            title="Top Categories by Item Sales Value",
            color_discrete_sequence=["#2A9D8F"],
            template="plotly_white",
        )
        revenue_figure.update_yaxes(
            categoryorder="array",
            categoryarray=top_sales["category"].tolist(),
            autorange="reversed",
            title_text="Product category",
        )
        revenue_figure.update_xaxes(
            title_text=f"Item sales value ({currency_label})",
            tickformat=",.1f",
        )
        revenue_figure.update_layout(showlegend=False, margin=dict(l=10, r=20))
        st.plotly_chart(revenue_figure, use_container_width=True)

    with right:
        orders_figure = px.bar(
            top_orders,
            x="delivered_orders",
            y="category",
            orientation="h",
            title="Top Categories by Delivered Orders",
            color_discrete_sequence=["#457B9D"],
            template="plotly_white",
        )
        orders_figure.update_yaxes(
            categoryorder="array",
            categoryarray=top_orders["category"].tolist(),
            autorange="reversed",
            title_text="Product category",
        )
        orders_figure.update_xaxes(
            title_text="Delivered orders (count)",
            tickformat=",",
        )
        orders_figure.update_layout(showlegend=False, margin=dict(l=10, r=20))
        st.plotly_chart(orders_figure, use_container_width=True)

    monthly_summary = (
        sales_for_categories.dropna(subset=["purchase_month"])
        .groupby("purchase_month", as_index=False)
        .agg(item_sales_value=("price", "sum"))
        .sort_values("purchase_month")
    )
    if not monthly_summary.empty:
        monthly_max = float(monthly_summary["item_sales_value"].max())
        monthly_divisor, monthly_currency_label = currency_scale(monthly_max)
        monthly_summary["sales_scaled"] = (
            monthly_summary["item_sales_value"] / monthly_divisor
        )
        monthly_figure = px.line(
            monthly_summary,
            x="purchase_month",
            y="sales_scaled",
            markers=True,
            title="Monthly Item Sales Value",
            color_discrete_sequence=["#8E7DBE"],
            template="plotly_white",
        )
        monthly_figure.update_xaxes(title_text="Purchase month")
        monthly_figure.update_yaxes(
            title_text=f"Item sales value ({monthly_currency_label})",
            tickformat=",.1f",
        )
        monthly_figure.update_layout(showlegend=False)
        st.plotly_chart(monthly_figure, use_container_width=True)

    sales_leader = category_summary.loc[
        category_summary["item_sales_value"].idxmax()
    ]
    orders_leader = category_summary.loc[
        category_summary["delivered_orders"].idxmax()
    ]
    if sales_leader["category"] == orders_leader["category"]:
        category_takeaway = (
            f"**Category takeaway:** {sales_leader['category']} ranks first by "
            "both item-sales value and delivered-order volume. Consider it a "
            "candidate for merchandising attention, then check margin and stock "
            "data before making investment decisions."
        )
    else:
        category_takeaway = (
            f"**Category takeaway:** {sales_leader['category']} leads item-sales "
            f"value, while {orders_leader['category']} leads delivered-order "
            "volume. Review both revenue and order demand, then check margin and "
            "stock data before deciding where to invest."
        )
    st.info(category_takeaway)

# Question 2: delivery experience
st.subheader("Question 2 — How can the store improve delivery experience?")
st.caption(
    "Late means the actual delivery date was after the estimated date. "
    "Review differences show association, not proof of cause."
)

if delivery_period.empty:
    st.warning("No reviewed delivered orders match the selected year.")
else:
    delivery_summary = (
        delivery_period.groupby("delivery_group", as_index=False)
        .agg(
            reviewed_orders=("order_id", "nunique"),
            average_review_score=("review_score", "mean"),
            median_review_score=("review_score", "median"),
            low_score_percent=(
                "review_score",
                lambda scores: (scores <= 2).mean() * 100,
            ),
        )
        .sort_values("average_review_score", ascending=False)
    )

    left, right = st.columns(2)

    with left:
        review_figure = px.bar(
            delivery_summary,
            x="delivery_group",
            y="average_review_score",
            hover_data=[
                "reviewed_orders",
                "median_review_score",
                "low_score_percent",
            ],
            title="Review Scores by Delivery Timing",
            color="delivery_group",
            color_discrete_map={
                "Late": "#E76F51",
                "On time or early": "#2A9D8F",
            },
        )
        review_figure.update_xaxes(title_text="Delivery timing")
        review_figure.update_yaxes(
            title_text="Average review score (1–5)",
            range=[0, 5],
        )
        review_figure.update_layout(showlegend=False)
        st.plotly_chart(review_figure, use_container_width=True)

    with right:
        delay_figure = px.histogram(
            delivery_period,
            x="delay_days",
            color="delivery_group",
            nbins=40,
            barmode="overlay",
            opacity=0.75,
            title="Delivery Days Relative to Estimate",
            color_discrete_map={
                "Late": "#E76F51",
                "On time or early": "#2A9D8F",
            },
        )
        delay_figure.add_vline(
            x=0,
            line_dash="dash",
            line_color="#263238",
            annotation_text="Estimated date",
        )
        delay_figure.update_xaxes(
            title_text="Days from estimated date (negative = early, positive = late)"
        )
        delay_figure.update_yaxes(title_text="Number of reviewed orders")
        delay_figure.update_layout(legend_title_text="Delivery timing")
        st.plotly_chart(delay_figure, use_container_width=True)

    st.dataframe(
        delivery_summary.round(2),
        hide_index=True,
        use_container_width=True,
    )

    delivery_lookup = delivery_summary.set_index("delivery_group")
    if {"Late", "On time or early"}.issubset(delivery_lookup.index):
        late_row = delivery_lookup.loc["Late"]
        on_time_row = delivery_lookup.loc["On time or early"]
        if (
            late_row["average_review_score"]
            < on_time_row["average_review_score"]
            or late_row["low_score_percent"]
            > on_time_row["low_score_percent"]
        ):
            delivery_takeaway = (
                f"**Delivery takeaway:** Late orders have an average score of "
                f"{late_row['average_review_score']:.2f}/5 and "
                f"{late_row['low_score_percent']:.1f}% low scores, compared "
                f"with {on_time_row['average_review_score']:.2f}/5 and "
                f"{on_time_row['low_score_percent']:.1f}% for on-time or "
                "early orders. Investigate where delays occur and monitor "
                "whether service changes improve these measures."
            )
        else:
            delivery_takeaway = (
                "**Delivery takeaway:** These groups do not show a clear "
                "worse rating pattern for late deliveries on the selected "
                "measures. Examine other drivers of low reviews before "
                "prioritizing delivery timing."
            )
        st.info(delivery_takeaway)

with st.expander("Data and interpretation notes"):
    st.markdown(
        """
        - The dataset is a historical snapshot of Brazilian e-commerce orders.
        - Category sales use delivered order items and sum item prices; freight and costs are excluded.
        - Multiple review rows for an order are averaged before comparing delivery timing.
        - Orders missing an actual/estimated delivery date or review score are excluded from the delivery comparison.
        - Late delivery and review score are observationally associated; this analysis does not establish causation.
        """
    )

st.caption(
    "Dataset: Olist Brazilian E-Commerce Public Dataset on Kaggle. "
    "Use the README for setup, attribution, and deployment instructions."
)

