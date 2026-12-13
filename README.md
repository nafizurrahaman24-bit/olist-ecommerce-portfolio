# Olist Marketplace Performance

**Python data analytics portfolio project** using the Brazilian E-Commerce Public Dataset by Olist.

The project investigates product-category sales and delivery experience, then presents the results in a reproducible Jupyter notebook and an interactive Streamlit dashboard.

## Chart preview

These static previews show the project’s category-sales and delivery-review analyses. The Streamlit app presents the analysis interactively with filters and hover details.

### Delivery experience

![Average review scores and review-score distributions by delivery timing](assets/delivery_review_charts.png)

### Product-category sales

![Top product categories by item sales value and delivered orders](assets/category_sales_charts.png)

## Business questions

1. **Which product categories deserve more attention?**
   Compare item-sales value and delivered-order volume by category.
2. **How can the store improve customers’ delivery experience?**
   Compare review scores and low-score rates for late versus on-time or early deliveries.

## Dataset

Source: [Brazilian E-Commerce Public Dataset by Olist on Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).

The project uses the orders, order-items, products, reviews, and optional English category-translation CSV tables. Olist item prices are in Brazilian reais (BRL). Category sales sum item prices for delivered orders and exclude freight and business costs; the metric is not profit. Returns and refunds are not analyzed.

The data is a historical snapshot. The dashboard and notebook report the date range in the loaded files, and findings should not be interpreted as current market performance.

The raw dataset is downloaded at runtime through KaggleHub or can be uploaded as a ZIP in the app. Raw data and credentials are not stored in this repository.

## Project structure

    olist-ecommerce-portfolio/
    ├── .streamlit/
    │   └── config.toml
    ├── assets/
    │   ├── category_sales_charts.png
    │   └── delivery_review_charts.png
    ├── .gitignore
    ├── app.py
    ├── Brazilian_Ecommerce_Portfolio.ipynb
    ├── README.md
    └── requirements.txt

- **Brazilian_Ecommerce_Portfolio.ipynb** — data checks, preparation, five charts, summary tables, and data-driven findings.
- **app.py** — interactive dashboard with year and category filters, KPI cards, five interactive charts, and automatic takeaways.
- **requirements.txt** — dependencies for the notebook and dashboard.
- **.streamlit/config.toml** — dashboard theme.
- **assets/** — chart-preview screenshots embedded below.
- **.gitignore** — excludes local data, environments, and credentials.

## Methodology

The analysis follows a practical descriptive workflow: define business questions, inspect relevant fields and missingness, prepare analysis tables, summarize measures, visualize comparisons, then interpret results with limitations.

### Product categories

Item rows are joined to products and categories, then matched to order status. Only delivered order items with a valid price are included. Measures are total item-sales value and distinct delivered orders by category. A monthly item-sales chart adds time context.

### Delivery experience

Review scores are aggregated to one average score per order before joining reviews to order-level delivery records. Delay is measured as the exact time difference between actual and estimated delivery, in fractional days. Positive delay means late; zero or negative means on time or early. The analysis compares average review score and the share of low scores (scores 1–2). Orders missing required dates or reviews are excluded from this comparison.

This is observational data: differences may be associated with delivery timing, but do not prove delivery timing caused a review.

## Run locally

Use Python 3.10 or newer.

1. Open a terminal in the project directory.
2. Install dependencies:

       pip install -r requirements.txt

3. Run the dashboard:

       streamlit run app.py

4. Open the notebook in Jupyter or upload it to Google Colab, then run the cells from top to bottom.

### Kaggle download access

The app and notebook use KaggleHub to retrieve the source dataset. Kaggle authentication may be required if access requires consent. Accept the dataset’s terms in your Kaggle account, then configure an API token. KaggleHub documents supported authentication options in its official repository: https://github.com/Kaggle/kagglehub

For local use, set KAGGLE_API_TOKEN in your environment or use KaggleHub’s login flow. For Streamlit Community Cloud, add the token in the app’s Secrets settings:

    KAGGLE_API_TOKEN = "your-token"

Keep this token private. Do not paste it into source code, notebook outputs, README, or a committed secrets file. If download access is not configured, the app will offer a dataset ZIP uploader.

## Publish the dashboard

1. Create a public GitHub repository and upload the files in this folder.
2. Open Streamlit Community Cloud at https://share.streamlit.io/ and connect your GitHub account.
3. Create an app from the repository, select the branch, and choose app.py as the entry point.
4. Add KAGGLE_API_TOKEN through the app’s Secrets settings if needed for download. Configure this before sharing so visitors see the dashboard immediately instead of needing to upload the dataset ZIP.
5. Wait for the app to build, open its public URL in a private browser window, and test the filters and charts.

See Streamlit’s current deployment guide at https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy, dependency setup at https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies, and sharing guide at https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app. The repository must include requirements.txt; its app entry point and dependency file are in the project root.

## Findings and recommendations

Run the notebook to generate the actual summary values and use those results in your written submission. The dashboard also displays data-driven takeaways for the selected period.

- Treat category leaders as candidates for merchandising review, then validate margin and inventory information before making investment decisions.
- If late orders show lower reviews or a larger low-score share, investigate where delivery delays occur and monitor these measures after operational changes.
- If the delivery groups do not differ clearly, examine other drivers of low reviews.

Do not invent numerical results or describe item-sales value as profit.

## Limitations

- The data covers a historical period rather than current orders.
- Item prices exclude freight, product costs, and operating expenses.
- The category analysis measures observed sales and order volume, not profitability or inventory availability.
- Delivery analysis includes only delivered orders with the required dates and a review.
- Findings are descriptive and do not establish causation.

## Required submission links

After publishing, enter each link in the course Google Sheet:

- **GitHub repository:** paste your public repository URL.
- **Dashboard:** paste your public Streamlit app URL.
- **Dataset:** paste the Kaggle Olist dataset URL: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Open all three links in a private browser window before submitting, then follow the Google Sheet’s confirmation instructions.

## Attribution

Dataset: Olist, distributed through Kaggle. Consult the Kaggle dataset page for its terms and attribution requirements.
