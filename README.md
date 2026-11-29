# ZYN independent store prototype

Private local prototype, 23 November 2026. This is not a production store and is not connected to your live Shopify store.

## Run

Requires Python 3.10 or newer, with no extra packages.

1. Unzip this folder.
2. Open a terminal in the folder.
3. Run `python server.py` (or `python3 server.py`).
4. Open `http://127.0.0.1:8765` in a browser on that same computer.
5. Stop with Ctrl+C.

Opening `index.html` directly does not start the database API. The server intentionally listens only on your computer. It is not remotely accessible.

## Included

- Responsive HTML/CSS/JavaScript storefront using your ZYN logo and existing public photos, saved locally.
- Five sample products with public catalog names and prices as observed on 23 November 2026.
- SQLite tables for products, sizes/stock, demo orders and order items.
- Category filtering, search, price sorting, size selection, cart and item removal.
- A local demo-order endpoint that recalculates prices from the database, validates stock and saves an order and stock deduction in one transaction.
- Demo sizes and quantities, explicitly not real inventory.
- Local admin: first-run password setup, sign in/sign out, one-hour sessions, creating products with uploaded images, editing names/categories/prices, replacing product images, archiving/restoring products, per-size stock, demo-order status, and recent activity.
- Admin password stored as a salted scrypt hash. Sessions use HttpOnly/SameSite cookies; admin mutations require a per-session CSRF token. Failed sign-in attempts are throttled locally.
- No Shopify scripts, APIs or hosted image dependency in the running prototype.

The product price values are integer piastres: 50000 = EGP500. This avoids floating-point price errors.

## Not included yet

This prototype is not an exact complete copy. It contains five catalog examples, not the entire shop. The Bundles tile currently shows the sample catalog, not a working bundle-discount system.

Not connected: real payments, shipping, tax, real orders, customer accounts, email/SMS, refunds, full product details and galleries, or policy/contact content. There is no production security review, deployment, monitoring or automated backup service. The Python demonstration server is not a production hosting solution. Do not expose it to the internet or enter real customer information.

The preview does not copy review counts, live-viewer counters, discount claims or service guarantees. Policies must be reviewed before migration. These omissions are intentional rather than hidden functional equivalents.

## Database

`store.sqlite3` is created automatically on first start. Remove it only if you want to discard all local demo data and return to the seeded sample catalog.

The HTTP server does not serve this file, source code or asset provenance. It serves only the frontend files and assets, plus the two demo API routes.

## Before a real launch

1. Confirm full catalog, variants, accurate stock, images, descriptions, bundles and discount rules.
2. Extend the local admin to support galleries, configurable categories/variants, roles, password changes/recovery and persistent session management. Define who can change prices, stock and orders.
3. Decide payment provider, cash-on-delivery if wanted, shipping company/rates, tax and delivery zones. Verify provider eligibility and all fees before committing.
4. Add production validation, CSRF/origin protection, rate limits, access control, audit logs, secure secrets, payment-webhook verification, order idempotency and backup/restore testing.
5. Migrate only the approved data, separately from this demo. Preserve existing order fulfilment and customer privacy.
6. Keep the current shop live while catalog images and data are imported and checked. Shopify product CSV contains image links rather than the actual image files.
7. Test the checkout, refunds, stock races, customer notifications and delivery workflow end to end in a test environment.
8. Confirm hosting/domain renewal costs, payment fees and maintenance responsibility. HTML can lower platform cost, but does not remove these operational costs.
9. Approve DNS/domain cutover and redirects, then schedule launch with a rollback plan. Do not cancel Shopify until migration and image backups are verified.

## Assets

Assets were downloaded from the public ZYN storefront at the owner's request. `assets.json` records their source URLs. They are included only for this private prototype and the owner's review. Theme source code was not copied. Existing theme/app licensing still needs review before any code is reused in a production migration.

## Local admin

Open `http://127.0.0.1:8765/admin.html` after starting the server. Choose your password on the first-run page, at least 12 characters. No default password is shipped. Do not send the password in chat. It is for this local demo only, not an existing account. The session expires after one hour and all sessions disappear when the server stops. The demo has no password reset workflow. For a clean restart of this disposable demo, stop the server and remove `store.sqlite3`, which deletes all local products, admin setup and demo orders.

This local authentication is not a production security sign-off. Cookies are intentionally not marked Secure because this is a loopback HTTP demo; a production HTTPS configuration must enforce Secure cookies. There are no recovery codes, remote administrative access, multi-user roles or real customer records.

## Product images

The local admin accepts PNG, JPEG and WebP files up to 2 MB. Uploaded files are stored with random names under `assets/uploads/`. SVG and other formats are rejected. The local prototype checks file signatures and size, not a production-grade decoder, re-encoding pipeline or malware scanner. Do not expose this upload endpoint publicly before production hardening. Archiving hides a product from the demo storefront without deleting order history; restore makes it visible again. New products start with zero stock. There is no gallery manager or image deletion tool yet.

## v4: homepage images and safe upgrade
Admin now has a "Homepage images" tab: change the main cover banner (desktop and phone), the three collection tiles and the two trending pictures. "Use original" restores the built-in picture. Uploads go to assets/uploads and nothing is deleted.
To upgrade an existing copy without losing data: stop the server, then copy the files from the update ZIP over the old folder (replace existing files). Do not delete or replace store.sqlite3 or the assets/uploads folder; the update ZIP does not contain them. Start the server again. Existing products, orders, admin password and photos stay.
Storefront change (v4): Bottoms and Tops (menu or collection tiles) now open a category page with only that category's products and no Best Sellers, banner or Trending sections. Home, the logo and "All" go back to the full homepage with Best Sellers.

## v5 note
Original (before-discount) prices are stored per product and edited in admin. Only the five products copied from the public store got their public compare-at prices (1,000 / 900 / 1,000 / 1,000 / 1,000 EGP); any other or edited product has none until you set it.

## v5 catalog import
First start after this update copies the public catalog once (names, Bottoms/Tops/Bundles, prices, original prices, photos incl. size charts, offered sizes) from live_catalog.json. Existing products are matched by name and never changed except for extra gallery photos; your own products and edits are kept. Stock is demo only: 10 units for sizes the public store showed as available, 0 otherwise. Bundle products use one size for the whole bundle. Admin: category can be Bundles, add/remove gallery photos per product, collection banners under Homepage images.

## Promo codes (v6)
Admin > Promo codes: create a code (percent off or fixed EGP off), optional minimum item total, maximum uses and expiry date. Disable, enable or delete codes there. Customers type the code in the cart. The server checks the code and works out the discount; the browser never sets a price. The order stores the discount and code. Codes and orders are demo data in the local database only.
Prices: in Products & stock, "Original price before discount" and "Sale price" are both editable, with a live preview of what customers see (struck-through original, sale price, Save %).

## Product page and cart (v7)
The product page follows https://zynathleisure.com/products/black-leggings: gallery (thumbnail strip and swipe on mobile), rating line, trust icons, struck-through price with Save %, size pills, per-size stock line and bar, review slider, Shipping & Return Policy, Us VS Them, Smooth Soft Sensational, People everywhere are Loving It, and You may like.
Choosing a size shows that size's demo stock from the stock grid in admin. Zero stock shows that size as sold out (red "Sold out", empty bar, disabled button) without showing another size's number. These numbers are demo stock, not Shopify stock.
The cart is a side drawer with quantity +/- (limited to demo stock), trash, struck-through original price, promo code field and Estimated total. Check out (demo) only saves a local demo order: no payment, delivery or real order.

## Shipping zones (v8)
Admin > Shipping edits each zone's price (and optional same-day price) and which zone each governorate belongs to. The checkout drawer has a Governorate select; shipping and the total are computed on the server from these tables. Starting values were read on 24 Nov 2026 from the live store's own shipping rates. Demo only: no real order, payment or delivery. Your existing store.sqlite3 is kept; the new tables are added automatically and only fill in missing governorates.

## Customer checkout and order workflow (v9, local demo)
Checkout asks for name, phone, address, apartment (optional), city, governorate and notes, and stores them with the order. Payment is shown as Cash on Delivery, as on the live store. Admin > Demo orders shows the customer details and a status flow (new, confirmed, shipped, delivered, cancelled, returned). Cancelling or returning puts the sizes back in demo stock once and cannot be undone. Still a local demo: no real order, payment, delivery or customer message is sent.

## Not for transfer yet
The ZYN logo, product photos, review quotes and policy text are ZYN's own content. Whether a client copy keeps, licenses or replaces them is the owner's decision. See ASSETS.md.


## Production notes (v12)
- Run for real with gunicorn, not server.py: `gunicorn -w 1 --threads 8 -b 0.0.0.0:$PORT wsgi:application` (Procfile and Dockerfile included). Use exactly one worker: admin sessions and login throttling live in memory. server.py is only a development server.
- Settings (environment): ZYN_DATA_DIR (database, uploads and backups live here, mount a persistent disk), ZYN_PUBLIC=1 (Secure cookie, HSTS, HTTPS origin check, throttle by forwarded IP), ZYN_SETUP_TOKEN (required to create the admin password in public mode), ZYN_SMTP_HOST/PORT/USER/PASSWORD/FROM (order emails), ZYN_NOTIFY_TO (owner address for new-order emails), ZYN_BACKUP_HOURS (default 24), ZYN_BACKUP_EMAIL (optional: email each backup, it contains customer data).
- Backups: automatic ZIP every ZYN_BACKUP_HOURS into DATA_DIR/backups (last 14 kept) and Admin > Audit > Download backup. Restore: stop the server, run `python3 restore.py backup.zip [data_dir]`. The old database is kept as store.sqlite3.before-restore. A backup on the same disk does not protect against losing the disk: also download or email copies off the server.
- Returned orders are not restocked automatically. Cancel (before shipping) restores stock and promo use.
- Orders stay labelled DEMO and stock is demo stock until the owner supplies real stock and decides how to go live. Payment is cash on delivery only.
