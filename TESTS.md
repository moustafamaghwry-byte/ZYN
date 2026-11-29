# Local checks, 23 November 2026

Eight backend tests passed: catalog, invalid quantities, unavailable sizes, unknown products, duplicate-line stock overdraw rejection, authoritative server totals, and prevention of database/source downloads, plus admin first-run setup, duplicate-setup rejection, authentication, CSRF/origin checks, edits, sign-in and sign-out.

Browser checks passed: catalog loading, no horizontal page overflow at 320/390/1280 widths, no failed image decodes, product dialog, cart dialog, local demo-order save, empty search state and search reset. Actual pixels inspected for full page and mobile cart. Admin pages checked at 320/390/1280; browser-tested first-run setup, product save, demo-order status save, and logout. Responsive hero was corrected after the first review: wide three-model desktop image, tall single-model mobile image.

These checks are not a production security audit, real payment test, shipping test, accessibility certification, or full feature-parity sign-off. No customer data or live orders were used.

Run backend tests with `python -m unittest test_store -v`.

Catalog extension tests also passed: upload valid product photo, reject SVG, create a product with zero stock, replace its image, archive/hide and restore it. Browser form tests confirmed product creation (catalog count 5 to 6), archive label, and restore. Temporary images and the database were removed before packaging.
