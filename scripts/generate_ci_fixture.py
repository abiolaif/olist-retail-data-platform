import csv
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path("ci_fixture")
OUT.mkdir(parents=True, exist_ok=True)

base_ts = datetime(2017, 1, 10, 10, 0, 0)

with open(OUT / "olist_customers_dataset.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"])
    for i in range(1, 51):
        w.writerow([f"cust_{i:027d}", f"uniq_{i%40:027d}", f"{1000 + (i % 10):05d}", "sao paulo", "SP"])

with open(OUT / "olist_sellers_dataset.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"])
    for i in range(1, 11):
        w.writerow([f"sell_{i:027d}", f"{2000 + i:05d}", "curitiba", "PR"])

with open(OUT / "olist_products_dataset.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow([
        "product_id", "product_category_name", "product_name_lenght", "product_description_lenght",
        "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"
    ])
    cats = ["bed_bath_table", "health_beauty", "sports_leisure", "computers_accessories", "watches_gifts"]
    for i in range(1, 21):
        w.writerow([f"prod_{i:027d}", cats[i % len(cats)], 40, 250, 2, 500, 20, 10, 15])

with open(OUT / "olist_orders_dataset.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow([
        "order_id", "customer_id", "order_status", "order_purchase_timestamp",
        "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ])
    for i in range(1, 51):
        t0 = base_ts + timedelta(hours=i * 6)
        w.writerow([
            f"ordr_{i:027d}", f"cust_{i:027d}", "delivered",
            t0.strftime("%Y-%m-%d %H:%M:%S"),
            (t0 + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
            (t0 + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"),
            (t0 + timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"),
            (t0 + timedelta(days=12)).strftime("%Y-%m-%d %H:%M:%S"),
        ])

with open(OUT / "olist_order_items_dataset.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"])
    for i in range(1, 51):
        t_ship = base_ts + timedelta(hours=i * 6, days=4)
        w.writerow([
            f"ordr_{i:027d}", 1, f"prod_{(i % 20) + 1:027d}", f"sell_{(i % 10) + 1:027d}",
            t_ship.strftime("%Y-%m-%d %H:%M:%S"), f"{49.90 + i:.2f}", "14.50"
        ])
        if i % 5 == 0:
            w.writerow([
                f"ordr_{i:027d}", 2, f"prod_{((i + 3) % 20) + 1:027d}", f"sell_{(i % 10) + 1:027d}",
                t_ship.strftime("%Y-%m-%d %H:%M:%S"), "25.00", "9.00"
            ])
