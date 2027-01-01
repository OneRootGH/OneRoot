# OneRoot Website Improvements: Pre-Deployment Report

## Status and Safeguards

Implemented in the existing Flask-backed OneRoot project. Not deployed or pushed to a production branch as part of this redesign.

All write tests ran against disposable SQLite databases or mocked browser requests. The manual browser preview used a separate temporary database. No live orders were submitted, payments recorded, inventory edited, customer records changed, or promotions created. Normal prices and the existing approved promotion calculations are unchanged.

## Customer Experience

- One shared public header, with the exact requested eleven menu names and order. The logo links home. Offers & Deals is highlighted in warm orange. Desktop links wrap instead of overflowing; mobile uses an accessible, in-flow two-column menu.
- Department and category filters are open on desktop but collapsed on mobile, keeping products closer to the top without removing filtering functionality.
- Homepage uses the requested headline, Shop Now and View Offers actions, business-area image cards, actual catalogue-priced everyday picks, a wholesale enquiry action, and a deals section shown only when verified offers exist.
- Dedicated Cold Store separates frozen stock from prepared meals, ingredients and other kitchen supplies. Departments, Categories and the redundant Area selector are hidden there. Existing frozen-stock bookmarks continue to work.
- Prepared meals retain the existing food route, catalogue, ordering flow and service classification. Purchase buttons read Order Now; stock purchase buttons read Add to Cart.
- Deals display original price, offer price and savings. Expired and unavailable offers are hidden. When no verified offers exist, the page explains this and displays a separate, clearly labelled selection at normal prices. It does not create discounts.
- Wholesale retains the existing pack-order workflow and adds business/location fields. General quote requests use the existing enquiry/CRM endpoint and capture business, phone, location, products and quantities without posting financial transactions.
- Apartment viewing actions retain the existing vacant-suite and photo/privacy rules. Missing rent, amenities, photos and opening hours are not invented.
- Public catalogue responses no longer expose internal cost prices or notes. Expired products and shared options backed by expired stock cannot be ordered. Broken third-party illustration URLs fall back to locally generated illustrations without changing stored product images.

## Routes

New GET routes: `/cold-store` and `/cold-store.html`, both reusing `website/shop.html` and the existing catalogue/cart/backend. `/cold-store` is included in the sitemap.

Existing routes and bookmarks retained: `/shop`, `/shop.html`, `/shop?offers=1`, the legacy `frozen=1` query, `/food`, `/laundry`, `/equipment`, `/apartments`, `/wholesale`, `/home-maintenance`, `/track-order`, `/contact`, staff and tenant portals. No duplicate product records or new accounting endpoints were introduced.

## Verification Results

- JavaScript suite: **44 passed, 0 failed**. Functional cases exercise desktop 1440px and mobile 390px/320px environments: all menu labels, search, filters, pagination, new/legacy Cold Store URLs, approved offer prices, expired/sold-out exclusions, no-offer fallback, cart bindings, meal checkout review, laundry/rental review and Back navigation, wholesale requests, read-only order tracking, value collections, WhatsApp estimates and Buy Again review/one-time cart addition.
- Python suite: **208 run, 202 passed, 6 failed**. The six failures match the pre-existing baseline listed below. New route/privacy/expiry/price-preservation and discovery/reorder tests pass, along with existing wholesale, tenant, inventory, dashboard and promotion coverage.
- Offer calculations: December offer tests **14 passed**; monthly offer tests **18 passed**. The 10%/20% margin tiers are unchanged. The owner-approved monthly eligibility revision is described below.
- Real-browser inspection: desktop Safari and a 375px iPhone SE Chrome preview. Mobile menu labels fit without horizontal scrolling or overlapping. In the disposable preview, approved-rule fixture prices of GH₵80 (20% off GH₵100) and GH₵90 (10% off GH₵100) carried into the cart and totalled GH₵170. No order was submitted. These numbers are test fixtures, not changes to live prices.
- JavaScript syntax checks, Python compilation and `git diff --check`: passed.
- Full production container build: **not run**. Docker is installed, but its engine is not running. This project has no separate frontend compilation/build script; production runs the Flask app using its existing Dockerfile and Gunicorn.

## Existing Regression Failures

All in `tests/test_service_edit_save.py`, also present before this redesign:

- `test_equipment_advance_and_part_payments_keep_rental_open`: expected profit 80, existing result 100.
- `test_inventory_value_separates_services_and_unusable_stock`: expects an obsolete stock-value label.
- `test_new_accounts_are_visible_once_in_open_menu`: expects an obsolete staff-menu label.
- `test_private_property_sites_have_separate_balances_and_editable_status`: expects a field on the old project overview.
- `test_property_construction_registers_and_linked_spending`: expects a section on the old project overview.
- `test_property_name_choices_use_existing_records_and_allow_custom_names`: expects a field on the old project overview.

These unrelated accounting/admin tests were not weakened or rewritten to hide their failures.

## Additional Customer Discovery Features

- `GH₵5 & Under` and `GH₵10 & Under` use current catalogue selling prices, excluding unavailable and unpriced items. These are price filters, not promotions.
- `Best Sellers` ranks in-stock products by recorded sellable units in the previous 30 completed calendar days. Item-level POS and fulfilled/paid website orders are used. Summary records, free gifts, today's incomplete period and POS-linked duplicate website entries are excluded. No estimates are inferred from aggregate receipts.
- `Value Packs` uses existing sellable pack SKUs linked to physical stock. It shows quantity, current pack price, current separate-unit total and mathematically verified savings. It creates no new bundles or POS discounts. Unknown or negative savings are not published as a deal.
- `Clearance Corner` shows only active, approved clearance prices already returned by the existing promotion engine. Sales-history reviews are not bypassed.
- `Back in Stock` requires a dated inventory audit showing exactly zero changing to a positive quantity within the last seven calendar days. New product listings and ordinary top-ups do not count. A current available balance is also required.
- `Buy Again` verifies one previous order using its order number and matching phone number. It does not enumerate a customer's history. Only completed or paid orders qualify. It reprices against the current catalogue, excludes expired/unavailable and date-based rental items, caps stock quantities, and requires an explicit cart-add action. It adds to rather than overwrites the current basket and does not submit an order. Verification is receipt-based, not an SMS OTP or authenticated customer-account system.
- `Order via WhatsApp` builds an encoded message for the configured OneRoot number containing the current selected items, quantities and estimated goods total. It identifies quote-required items, excludes delivery fees from the estimate and requests confirmation. It does not send a message automatically or create a sale/payment.
- `Delivery & Pickup` shows the saved Medie pickup note and only explicitly approved public delivery settings. Missing areas/fees are labelled for confirmation, never assumed free. No delivery settings were created or changed.
- `Become a Reseller` opens the existing private wholesale enquiry form for shops, vendors and institutions. Submitting it uses the existing lead workflow, not a stock or financial posting.

Additional read-only endpoint: `POST /api/public/orders/reorder-preview`. Verification errors and successful previews use `Cache-Control: no-store`. Customer phone/name/history are not returned by this endpoint.

Additional catalogue fields are aggregate units sold, a verified restock date, an existing pack comparison and clearance status. They contain no customer-specific data. Public configuration now has a whitelisted delivery-details object sourced from an already-approved setting if one exists.

## Revised Monthly Offer Eligibility

The owner requested products with no sales for more than one month, replacing the former never-sold/two-month listing-age rule.

Eligibility is reviewed at the start of each monthly campaign. A product must have been listed for more than one calendar month, remain active, unexpired, tracked and available, and have no recorded sales in the lookback month. For a 1 January campaign, the cutoff is 1 December: a sale on 1 December or later disqualifies the product; a last sale on 30 November or earlier can qualify. Older sales and older unitemized records no longer block eligibility forever.

Recent POS sales, shared stock options, manual/credit sales and fulfilled website orders are checked. Website supply dates take precedence over an earlier order-entry date. Unclear sales inside the lookback month still require review; no missing history is fabricated.

Approved discounts remain 20% where the resulting gross margin is at least 20%, otherwise 10% where it remains at least 10%. Items failing those safeguards retain their normal price. Offers still run from the 1st through the 15th, remain stable during that campaign, and are selected again next month. Base prices, existing orders, stock, sales, payments and accounting totals are not edited by this rule change. The revised live eligibility count has not been assumed or verified before deployment.

## Remaining Limitations

- Deployment and production-container validation remain pending. A live post-deployment check is still required.
- The last live check reported zero eligible monthly offers and 42 sales-history reviews. This redesign does not override those reviews or approve discounts. Normal-priced suggestions keep the deals page useful without misleading customers.
- Real suite photos, rent, amenities, service turnaround times and opening hours remain dependent on verified saved information. Missing details prompt confirmation instead of displaying fabricated values.
- Native browser visual inspection covered desktop and 375px mobile. Additional 320px/390px cases are automated functional tests, not screenshots from physical handsets.

## Files Changed

- `oneroot_erp/app.py`
- `oneroot_erp/storefront_features.py` (new)
- `oneroot_erp/black_friday.py`
- `oneroot_erp/static/public-wholesale.js`
- `oneroot_erp/templates/apartment_availability.html`
- `oneroot_erp/templates/public_wholesale.html`
- `oneroot_erp/templates/inventory.html`
- `website/app.js`
- `website/customer-header.js`
- `website/customer-header.css`
- `website/styles.css`
- `website/index.html`
- `website/shop.html`
- `website/food.html`
- `website/laundry.html`
- `website/equipment-rentals.html`
- `website/home-maintenance.html`
- `website/contact.html`
- `website/track-order.html`
- `website/services.html`
- `website/vacancies.html`
- `tests/test_customer_navigation.py`
- `tests/test_public_wholesale.cjs`
- `tests/test_storefront_market.cjs`
- `tests/test_storefront_value.py` (new)
- `tests/test_storefront_discovery.py` (new)
- `tests/test_monthly_offers.py`
- `docs/WEBSITE_IMPROVEMENTS_QA.md` (this report)

Existing unrelated spreadsheet/output changes in the working directory were left untouched.
