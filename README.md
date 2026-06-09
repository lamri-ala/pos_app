# POS & Inventory Management

A professional, multi-store **Point of Sale (POS)** and **inventory management**
desktop application built with **Python**, **CustomTkinter**, and **SQLite**.

Each store keeps its own isolated data (single database file partitioned by
`store_id`), making it easy to manage several independent shops from one app.

---

## ✨ Features

- **Multi-store management** — create / select / delete stores, each with its own
  name, address, phone, currency symbol and tax rate.
- **Authentication & roles** — login screen with `admin` (full access) and
  `cashier` (sales only) roles. Passwords are salted + hashed (PBKDF2).
- **Dashboard** — today's sales, transaction count, top-sellers bar chart
  (matplotlib embedded) and a low-stock alerts panel.
- **Point of Sale (Sales)** — auto-focused barcode field (works with USB scanners
  that act as a keyboard), manual search, editable cart, discount (% or fixed),
  tax, payment method, and optional **PDF receipt**.
- **Purchases / Restock** — supplier selection (with inline "add supplier"),
  barcode/manual entry, automatic stock increase on completion.
- **Products & Inventory** — searchable/sortable table, add/edit/delete, **CSV
  import**, **barcode generation** (EAN-13), colour-coded stock levels
  (🟢 in stock / 🟠 low / 🔴 out), and category management.
- **Suppliers** — full CRUD plus per-supplier purchase history.
- **Reports** — Sales, Purchases, Profit and Inventory tabs with date presets
  (Today / Week / Month / Year / Custom), pie/bar charts, and **export to PDF
  (reportlab)** or **Excel (openpyxl)**.
- **Settings** — store profile editor, user management, tax/currency config,
  database **backup & restore**, and **light/dark theme** toggle.
- **Keyboard shortcuts** — `F2` new sale, `F5` refresh, `Esc` close modal.
- **Quality** — parameterised SQL (no injection), atomic sale/purchase
  transactions, input validation, friendly error messages, and money stored as
  **integer cents** (never float). RTL-friendly via system fonts.

---

## 📦 Project structure

```
pos_app/
├── main.py                 # Entry point (navigation + main window)
├── database/
│   ├── db_manager.py       # Connection, schema, migrations, transactions
│   ├── models.py           # All SQL query functions (parameterised)
│   └── seed.py             # Demo data seeder
├── ui/
│   ├── state.py            # Shared app state
│   ├── theme.py            # Colours, fonts, helpers
│   ├── widgets.py          # Reusable DataTable + dialogs
│   ├── store_manager.py    # Create/select/delete stores
│   ├── login.py
│   ├── dashboard.py
│   ├── sales.py
│   ├── purchases.py
│   ├── products.py
│   ├── suppliers.py
│   ├── reports.py
│   └── settings.py
├── utils/
│   ├── money.py            # Integer-cents money helpers
│   ├── security.py         # PBKDF2 password hashing
│   ├── dates.py            # Report date ranges
│   ├── barcode_utils.py    # EAN-13 numbers + barcode images
│   ├── pdf_generator.py    # Receipts & report PDFs (reportlab)
│   └── excel_exporter.py   # Excel export (openpyxl)
├── tests/                  # Headless pytest suite for the logic layer
├── assets/                 # Icons, logo (placeholder)
└── requirements.txt
```

---

## 🚀 Setup

Requires **Python 3.10+**.

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. (Optional) seed a demo store with sample data
python -m database.seed

# 4. Run the app
python main.py
```

> On Linux, the GUI needs an X server / display. On a headless machine you can
> run it under `xvfb-run python main.py` for testing.

### First run

1. The **Store Manager** opens. Click **Create New Store** and fill in the
   details. A default admin user is created automatically:
   - **username:** `admin`  **password:** `admin`
2. Click **Open** on the store, then log in.
3. (Recommended) Go to **Settings → Users** and change the admin password.

If you ran the seeder, log into **Demo Mart** with `admin` / `admin`
(or `cashier` / `cashier`).

---

## 📥 CSV import format

Products can be imported from a CSV with these headers (only `name` is required):

```csv
name,barcode,category,cost_price,sell_price,stock_quantity,low_stock_threshold,unit,description
Water 500ml,6111000000017,Drinks,0.20,0.50,100,20,pcs,Bottled water
```

Prices are entered in normal units (e.g. `0.50`) and stored internally as cents.

---

## 🧪 Tests & linting

```bash
pip install pytest ruff
ruff check .
pytest
```

The test suite covers the database/models/utility layers and runs fully headless
(no GUI required).

---

## 🏗 Building a standalone executable (PyInstaller)

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --name POSApp main.py
```

The bundled app is written to `dist/POSApp/`. The SQLite database is created in a
per-user data directory (override with the `POS_APP_DATA_DIR` environment
variable).

---

## 🖼 Screenshots

_Add screenshots here._

| Dashboard | Sales | Reports |
| --- | --- | --- |
| _placeholder_ | _placeholder_ | _placeholder_ |
