# Retail Redesign QA

## Scope

Public website presentation only. Existing logo, catalogue, prices, promotion engine, stock, POS, payments, staff and tenant records are retained. No new products, promotions, orders or payments were created.

Deep green #14532D, warm orange #F97316, white/light grey surfaces and charcoal #172033 are scoped to public pages through the shared header and retail.css. Existing Inter font support is retained. Mobile navigation uses inline SVG icons without an icon library or additional network requests.

Homepage now includes budget cards, approved deals, catalogue product imagery, real 30-day best sellers, department links, wholesale and service sections. Homepage Add to Cart uses the existing stored basket and approved catalogue selling price. Checkout continues on the existing shop route. WhatsApp messages are previews only and are not sent automatically.

Owner-confirmed opening hours: every day, 6:30am to 11:00pm. Shown in the footer and contact page. Missing product photos are identified honestly rather than replaced with unrelated stock photographs. No return or privacy policy was invented; the footer links to existing shopping information.

## Verification Before Deployment

- JavaScript functional suite: 49 passed. Includes shared menus, mobile More and Cart controls, 10%/20% prices, homepage basket persistence, seller ranking, unavailable stock exclusion, search, Cold Store separation, meal checkout review, laundry/equipment booking review, wholesale and tracking.
- Offer suite: 32 passed. No promotion computation changes.
- Navigation Python tests: 2 passed.
- JavaScript syntax and git diff whitespace checks passed.
- Desktop screenshot captured and reviewed in Chrome. The final clean read-only preview showed the retained logo, search, cart, complete navigation, bright banner and budget cards without overlap.
- Mobile screenshots captured and reviewed using iPhone SE emulation, 375 x 667. Confirmed visible search, two-column cards, compact bottom navigation, expandable More links and homepage cart preview. An initial header stacking issue and faint captions were corrected before release preparation.
- Preview used a public catalogue snapshot and rejected all POST requests. No live records were changed during preview.

## Limitations

No physical handset test or local Docker production build was performed. Existing catalogue photography quality varies; no stored images were changed. Full-page captures do not force every lazy image to load. Production deployment and live verification must be recorded after completion.

## Changed Files

website/index.html, website/customer-header.js, website/retail.css, website/app.js, website/contact.html, tests/test_storefront_market.cjs and this report. No backend or database files changed.
