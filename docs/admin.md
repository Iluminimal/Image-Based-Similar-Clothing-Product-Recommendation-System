# Admin area

The shop's back office: a dashboard, orders through their whole life (ship, deliver, cancel, refund, notes), the
catalogue, stock, customers and review moderation. Two staff roles share it (see "Who can do what"): the **administrator**
runs the shop, the **warehouse worker** (агуулахын ажилтан) looks after the products, the stock and the shipping. API under `/api/v1/admin` (interactive docs: `/api/v1/docs`), UI under
`/admin`. The customer-facing side of orders and reviews is in `docs/commerce.md`.

## Getting a staff account, and signing in

Registering through the app always creates a customer. The only way to get an administrator or a warehouse worker is the
command line, so there is no sign-up form to attack:

```bash
make create-admin EMAIL=you@example.com             # asks for a password (twice, not echoed)
make create-admin EMAIL=you@example.com ARGS=--keep-password   # promote an existing account, keep its password
ADMIN_PASSWORD=... make create-admin EMAIL=...      # non-interactive (CI); never pass a password as an argument
cd apps/api && uv run python -m angel.cli.admin revoke-admin --email you@example.com

make create-warehouse EMAIL=worker@example.com      # the same for a warehouse worker (same flags and ADMIN_PASSWORD)
cd apps/api && uv run python -m angel.cli.admin revoke-warehouse --email worker@example.com
```

Staff sign in with their password only (no one-time codes, no Google), optionally or, in production, necessarily with
two-factor sign-in; see "Staff sign-in" in [`accounts.md`](accounts.md). The commands mark the email as verified. Promoting an
account or giving it a new password **ends the logins it already had**, and an account without a password cannot be promoted
with `--keep-password` (it could never sign in). `make reset-2fa EMAIL=...` clears two-factor sign-in for someone who lost their
phone and recovery codes.

Both commands turn the account into the role you ask for, so `create-warehouse` on an administrator's email moves them
to the warehouse role (and the other way round). `revoke-*` turns either back into a customer.

A staff member who signs in (password form, register form or Google) and did not ask for a particular page lands on
their own home: `/admin` for both. The administrator gets the shop dashboard, the warehouse worker the warehouse board (see
"Dashboard" and "The warehouse board"); one who was headed somewhere else (`?next=/cart`) still goes there. Customers land where they always
did. The rule is `landingPath` / `staffHome` in `features/auth/` for the forms and `OAuthService.complete` for Google
(which sends both roles to `/admin`).

`users.role` is `customer`, `admin` or `warehouse` (a CHECK constraint). The role is **read from the database on every
admin request** and is never copied into the access token, so demoting or deactivating someone takes effect immediately,
even for a token that has not expired. Access is decided by `require_roles(...)` in `core/deps.py`, which gives three
dependencies: `AdminDep` (administrator), `WarehouseDep` (warehouse worker) and `StaffDep` (either). All of them answer 401
without a valid token (or for a deactivated account) and 403 (`urn:angel:problem:forbidden`) for the wrong role. The admin
router (`api/v1/admin/__init__.py`) puts the rate limit, `StaffDep` and `no-store` in front of everything; the customers,
reviews, stats, audit and export sections add `get_current_admin` on top, and the products, orders and fulfilment-board
endpoints name their own role.
Admin routes also have their own rate limit (`RATE_LIMIT_ADMIN`, default 120 per minute per client address). Staff cannot
use the cart or checkout (`forbid_staff_shopping`), and neither role can delete its own account from the profile page.
Their account menu, account tabs and the footer show the profile only: orders, wishlist, addresses and the bag are for
shoppers (`accountLinks` and `ShopperOnly` in `features/auth/`).

### Who can do what

| | administrator | warehouse worker |
| --- | --- | --- |
| Look at products, categories, stock | yes (read-only) | yes |
| Create, edit, replace the photo, stop or resume selling, delete a product, set stock | no (403) | **yes** |
| Look at orders | yes | yes |
| Ship, deliver | no (403) | **yes** |
| Cancel, refund, internal notes | **yes** | no (403) |
| Approve or decline a customer's request | **yes** | no (403) |
| Record that returned goods arrived (and whether they go back in stock) | no (403) | **yes** |
| Customers, reviews, dashboard figures, activity log, CSV exports | **yes** | no (403) |
| The warehouse board (`GET /admin/fulfillment`) | yes | **yes** |

The split is the point: whoever handles the goods records what happens to them, and whoever handles the money and the
customers does not touch the shelves. Every change by staff is written to the **activity log** (see below) and logged with
the actor's id, and the order timeline records who shipped or delivered. The warehouse worker's sidebar has the board,
Orders and Products; their badges come from the board's own numbers (orders to ship, products sold out or running low)
because the dashboard query is the administrator's.

## The shell

`/admin` has its own frame instead of the storefront's, in the style of a macOS window: a translucent sidebar with two groups
(Store: Dashboard, Orders, Products; People: Customers, Reviews; Oversight: Activity log; a warehouse worker sees only Dashboard, Orders and Products) and number
badges (orders to ship, products to restock, taken from the dashboard's own stats query for an administrator), a blurred top bar (global search, "View store", the theme toggle and the
account menu) and white panels on a grey canvas (`admin-canvas` / `admin-surface` in `globals.css`; inverted in dark mode). On
a phone the sidebar becomes a scrolling strip of pills and lists become cards. On a wider screen a button inside the sidebar,
beside the logo, collapses the sidebar to a rail of icons for both staff roles (names stay as tooltips and for screen readers, badges
move to the icon's corner, and the expand button takes the logo's place); the choice is remembered in the browser (`features/admin/sidebar-state.ts`). **⌘K / Ctrl+K** (or `/`, or the search box)
opens a command palette (`features/admin/command-palette.tsx`, built on `cmdk`): jump to a section, or type two characters or
more to find an order number, a product or a customer; the results come from the existing `?q=` admin list endpoints, so there
is no extra API. The storefront's header and footer are not rendered there (`ShopChrome` in the root layout checks the path), so there
is no shop navigation to get lost in. `AdminGate` shows signed-out visitors the login page (with a way back) and customers
a "no access" message, and their browser sends no admin request at all; `RoleGate` does the same inside the area for a
section that belongs to the other staff role (a warehouse worker opening the dashboard, an administrator opening "New product"). That gate is for the visitor's benefit; **the API
is what enforces access**, and the e2e suite checks both. `/admin` is `noindex`, disallowed in `robots.txt`, and covered by
the edge proxy's session check.

The brand block at the top-left (mark, "Angel", the role as a small pill) is centred vertically and starts 24px from the edge, the
same line as the icons and group titles below it.

The admin follows the site's language (Mongolian by default, English from the footer switcher; texts in `messages/*/admin.json`) and
shows prices in the shop currency (₮), the same as the storefront. Product prices are typed in whole togrog.

## Dashboard

`GET /admin/stats?days=30` (7, 30, 90 or 365 in the UI; 1 to 366 in the API) and `/admin?days=7`, or a **custom period**:
`?start=2026-11-01&end=2026-11-25` (both dates, the end inclusive and not in the future, at most 366 days; the UI has two date
fields; anything invalid falls back to 30 days). Everything is computed from the orders, order items, products and users
tables: there is no separate reporting store.

* **Revenue** is the total of orders that are `paid`, `shipped` or `delivered`, **by the day they were paid** (the shop's days, `SHOP_TIMEZONE`, `Asia/Ulaanbaatar` by
  default; times are stored in UTC). A
  refunded order is not revenue; a cancelled one never was. **Orders**, **units** and **average order** use the same set.
* **New customers** are accounts created in the period (administrators and anonymised accounts are left out).
* Each figure is compared with the **equally long period just before**: "up 12%", "unchanged", "down 40%", or, when there was
  nothing before, "new" (a percentage of zero would be meaningless).
* Each figure is a tile (`Stat`) with a small trend line; the chart is drawn by hand (no chart library): a smooth area
  curve (`RevenueChart`, monotone interpolation so a quiet day never dips below zero) with a hover tooltip, the axis labels as
  text, and the same numbers as a table under "Show the figures as a table", so it works with a screen reader and does not
  blur on a phone.
* Six tiles: revenue, orders, average order, units sold, new customers and **repeat buyers** (buyers with 2 or more orders in
  the period, of all who bought); the first five carry a trend line over the period's days (`Sparkline`).
* **Order funnel**: of the orders *placed* in the period, how many were paid, shipped, delivered, cancelled, refunded (each
  counted by its timestamp, as a share of those placed).
* **Operations**: orders paid more than `SHIP_SLA_HOURS` (default 24) ago and still not shipped, the average time from payment to
  shipping, the refund rate (of orders paid in the period) and the cancellation rate (of orders placed). A rate with nothing
  to divide is `null`, shown as "No data", never as 0%.
* **Sales by category**: revenue by top-level category, the six biggest and the rest as "Other".
* **Recent staff activity**: the last eight rows of the activity log.
* **Needs attention** links to what is waiting: customer requests that need a decision or a refund (`requests_to_handle`),
  paid orders to ship, orders awaiting payment, products low on stock
  (`LOW_STOCK_THRESHOLD`, default 5, at or below and not yet sold out) and sold out. Also: recent orders, top products by
  revenue, the low-stock products.

### CSV exports

Administrator only. `GET /admin/export/stats` (the same period parameters) is one row per day: date, revenue, currency,
orders, units, new customers. `GET /admin/export/orders` takes the order list's `q` and `status` and returns **every**
matching order, newest first. Money is in the currency's main unit as the shop shows it (`127900`, not the stored minor
units), and `created_at_local` is the shop's local time (`2026-11-26 04:00:00`).
Both come as UTF-8 with a BOM, so Excel opens Mongolian text correctly, and any text that starts with `=`, `+`, `-` or `@` is
quoted with a leading `'` so a customer's name cannot become a spreadsheet formula (`core/csv_export.py`). The buttons download through the
authenticated client, because a plain link would not carry the access token.

## Stock: available, held, on the shelf

| Number | Meaning |
| --- | --- |
| **Available** (`stock_quantity`) | what the store can sell now |
| **Held** (`committed`) | in orders that are `pending` or `paid` and not yet shipped (computed, never stored) |
| **On the shelf** (`on_hand`) | the two together: what a person counting the shelf finds |

The warehouse enters the **shelf count** (`PUT /admin/products/{id}/stock {on_hand}`, or `on_hand` in `PATCH`); the API sets
available = on hand − held. A count below what is held is refused (`409 stock-below-committed` with `committed`): if goods are
really missing, an order has to be cancelled or refunded first. Counting, checkout, cancelling, shipping and refunding all lock
the product rows, so a count made at the same moment as a sale or a shipment cannot lose either. The edit form sends the shelf
count **only when it was changed**, so saving a new name never overwrites stock with the number from when the page was opened.

## The warehouse board

`/admin` for a warehouse worker (`GET /admin/fulfillment`, open to both staff roles, with no revenue or customer figures): four
tiles (to ship, **overdue** against `SHIP_SLA_HOURS`, shipped today with the number delivered, average hours to ship over the
last 7 days), the **shipping queue** (paid orders, longest waiting first, 15 rows, a late one marked, each linking to the order
to ship it; pickup orders are tagged, and an order with an open cancellation request is marked and offers View instead of
Ship), **returns on the way** (approved returns whose goods have not arrived, shown only when there are any), **stock alerts** (sold out and low products, emptiest first, showing how many are held
for orders, with a field for the shelf count right there) and the
worker's own last ten actions. It refreshes every minute while the tab is open. "Today" is the shop's day, like the dashboard.

## Activity log

Every change by staff is one row of `staff_audit_log` (`models/audit.py`): who (`actor_id`, plus `actor_label` so the name survives
a deleted account), the action (`product.create|update|image|activate|deactivate|delete|stock`, `order.ship|deliver|cancel|refund|note|approve|decline|receive`),
the object (`product` id or `order` number) and a small JSON `data` (stock `previous` and `quantity`, the carrier, the reason).
The row is written **in the same transaction** as the change, so a refused or failed action leaves no trace and a successful one
cannot lose its row; setting a stock to the value it already has logs nothing. Rows are only ever added and are not pruned yet.
`GET /admin/audit?actor_id&entity_type&action&page` (administrator) feeds `/admin/activity`: a filterable, paged table in which
a name, an action or an object links to the matching filter or page.

## Orders

```
pending ──paid──▶ paid ──ship──▶ shipped ──deliver──▶ delivered
   │                 │              │                      │
 cancel            refund         refund                 refund
   ▼                 ▼              ▼                      ▼
cancelled          refunded      refunded               refunded
```

One state machine, `services/commerce/order_fulfillment.py`. Each action takes the order's row lock, checks the current state, writes
an event in the same transaction and then emails the customer. Anything else is a **409**
(`urn:angel:problem:invalid-order-transition`), so two administrators clicking at once get one result and one error.

| Endpoint | From | Effect |
| --- | --- | --- |
| `POST /admin/orders/{n}/ship` `{carrier, tracking_number}` | paid | `shipped_at`, tracking saved, "on its way" email with the number. A **pickup** order takes `{}`: it is *ready for pickup* and the email says where. Sending a carrier for a pickup, or omitting either for a delivery, is a 422 |
| `POST /admin/orders/{n}/deliver` | shipped | `delivered_at`, "delivered" email (a pickup order: *collected*); the customer can now be invited to review |
| `POST /admin/orders/{n}/cancel` `{reason?}` | pending | the payment is cancelled at the provider, the stock goes back (`release_order`), email. If the customer paid a moment ago the provider says so and the cancel is refused (409) |
| `POST /admin/orders/{n}/refund` `{reason, restock}` | paid, shipped, delivered | the **full** amount goes back through `PaymentGateway.refund` (idempotency key derived from the payment), payment and order become `refunded`, the items return to stock if `restock` (product rows locked in id order, like checkout), email |
| `POST /admin/orders/{n}/notes` `{text}` | any | an internal note |
| `GET /admin/orders`, `/{n}` | | list with `status_counts` for the tabs; detail with events, shipment, payment |

### Customer requests

The customer's side and the rules are in `docs/commerce.md` ("Cancelling and returning").

| Endpoint | Who | Effect |
| --- | --- | --- |
| `POST /admin/orders/{n}/requests/{id}/approve` `{note?}` | administrator | cancellation: **full refund at once**, stock back. Return: `approved`, the customer is emailed where to send the goods |
| `POST …/decline` `{note}` | administrator | from `requested` or `approved`; the note is required and reaches the customer |
| `POST …/receive` `{restock}` | warehouse | an approved return's goods are here: `received`, stock goes back if `restock` |

The request is named by its id, so a decision made on an outdated page (the customer withdrew and asked again) is a 409 and
touches nothing. To finish a received return the administrator uses the ordinary **refund** with `restock: false`: the warehouse
already decided about the stock, so `restock: true` is a 409 and the dialog does not offer it. A direct refund of an order with
an open request closes the request as `completed`. Goods already received cannot be declined; if the shop will not refund them,
that has to be settled outside the app.

`GET /admin/orders?status=requests` lists orders with an open request; `open_requests` is the count on that tab (kept out of
`status_counts` so "All" does not count an order twice) and each row has `open_request`. The sidebar's Orders badge adds returns
waiting for the administrator (or, for a warehouse worker, returns on the way) to the orders to ship.

**The payment provider is called inside the transaction**, so a provider failure is a **502** and *nothing* changes (the order
is still paid, the stock untouched) and the same click can be retried. Without a gateway the answer is a 503. Refunds are
full-amount only: partial refunds are out of scope.

**Events** (`order_events`: type, JSON `data`, `actor_id`, time) record `placed`, `paid`, `shipped`, `delivered`,
`cancelled`, `refunded`, the request events and `note`. Checkout, settlement and the expiry sweeper write them too, as does the automatic refund
of a payment that arrives for a cancelled order. The migration backfilled them for orders that existed before. The customer's
timeline shows every type but `note`, and only the carrier and tracking number, the cancel reason or a request's kind from
their data;
**notes, who did it, the refund reason and amounts stay admin-only** (tested through the API and in the browser).

**UI.** `/admin/orders` has a tab per status with counts ("To ship" is `paid`), search by number or email, and paging in the
URL. An order page has a progress stepper, the lines, a shipment panel, customer and payment, a history timeline and the note
box (administrators only). The buttons shown depend on the state and the role (`availableActions`); ship, refund and cancel open dialogs with their fields
(carrier and tracking number; reason and "put the items back in stock", which defaults to on for an order that has not left
the warehouse and off otherwise; an optional note), and a failed action keeps the dialog open.

## Stock

`PUT /admin/products/{id}/stock {quantity}` sets the number on the shelf (0 to 100 000) under the product row lock, the same
lock checkout takes to reserve stock, so a recount cannot be lost to a sale at the same moment (or the other way round).
It writes the number given, not a difference, so two people recounting cannot compound. `GET /admin/products` gained
`stock=low|out`, which the products list offers as a "Stock level" select (any / low / sold out) and the dashboard and the
sidebar badge link to (`/admin/products?stock=low`); sort by "Lowest stock first" to work through it. The number itself is set
on the product's edit page (there is no separate inventory screen). Stock stays per product, not per size. Only a warehouse
worker can change it; an administrator sees the number and the filters but the field is read-only. (A refund with "put the
items back in stock" still returns units: that is part of the administrator's order action, not a manual change.)

## Lists, selection and bulk actions

Every list uses the same pieces from `components/admin/`: `DataTable` (sticky header, sortable column headers that link to
the `sort` URL parameter and set `aria-sort`, row checkboxes, one **card list instead of the table on a phone**, never
both), `SegmentedNav` (tabs with counts, `aria-current`), `NativeSelect` (`components/ui`), `SearchForm`, `StatusDot`, `Panel`, `Stat` and
`BulkBar`. Products and reviews can be **selected and changed at once**: a floating bar offers Put on sale / Stop selling / Delete,
each with the number of products it will change (products), or Hide / Publish (reviews), runs the existing per-item endpoints four at a time (`features/admin/bulk.ts`), and reports how many
worked. Products also have a table / photo-grid switch (remembered in the browser).

## Customers

`GET /admin/customers` (search by name or email, `status`, `sort` newest / spent / orders / name), `GET /admin/customers/{id}`
(profile, how they sign in, their latest orders; the page shows tiles for orders, spent, average order and last order). "Orders" counts orders that were paid (including later refunded ones);
"spent" is what was paid for the ones that stand.

`POST /admin/customers/{id}/deactivate|activate` suspends or reinstates an account. **Suspending** sets `is_active = false`
and **revokes every refresh token** of that customer, so they are signed out everywhere (their short-lived access token stops
working at once too, because every request checks the account), cannot sign in, and cannot refresh until reinstated. Orders
and reviews are untouched. You cannot suspend yourself or another administrator (403); making someone an administrator stays a
command-line action.

## Reviews (moderation)

`GET /admin/reviews` (search by text, product or email; `status`, `rating`; counts per status) and
`POST /admin/reviews/{id}/hide|publish`. A hidden review leaves the product page and the average (recomputed in the same
transaction) and stays with its author, who is told it is hidden. The rules for writing reviews are in `docs/commerce.md`.

## Products

Everything below needs a warehouse worker, except the three `GET`s, which any staff member may call (an administrator
looks, a warehouse worker changes).

| Endpoint | |
| --- | --- |
| `GET /admin/products` | Every product, ones no longer on sale included. Each says whether it was ever `ordered`; `status_counts` gives the number in each status for the same search and stock filter. `q` (substring of the name, or an exact id), `status` (`all`/`active`/`inactive`), `stock`, `category_id`, `sort` (`newest`, `price_asc`, `price_desc`, `stock_asc`), `page`, `page_size` (up to 100). `%` and `_` in `q` are literal. |
| `GET /admin/categories` | The article types a product can be filed under (grouped by master and sub category in the UI). |
| `GET /admin/products/{id}` | One product. |
| `POST /admin/products` | Multipart: the photo plus the details. Creates the product **and its search embedding**. |
| `PATCH /admin/products/{id}` | Only the fields that are sent change; `null` clears an optional one. Changing the category copies its master/sub/article-type names onto the product. The slug never changes (URLs stay stable). |
| `PUT /admin/products/{id}/image` | Replaces the photo and recomputes the embedding. |
| `POST /admin/products/{id}/deactivate`, `/activate` | Stop selling, or sell again. |
| `DELETE /admin/products/{id}` | Delete a product that was never ordered; 409 (`urn:angel:problem:product-has-orders`) otherwise. |

**Creating from a photo** (`services/admin/products.py`) reuses what search and ingestion already trust:

1. `read_image_upload`: declared type (JPEG, PNG, WebP), size limit (8 MB, enforced while the body streams in, also for
   the admin endpoints), then the hardened `load_image` (format from the bytes, pixel limit, EXIF stripped, orientation
   applied). A bad file is a 415, 413 or 422 before anything is stored.
2. 400 px and 800 px WebP thumbnails and the blur placeholder, exactly as ingestion makes them.
3. The FashionCLIP embedding, with the same preprocessing as search, so the new product is comparable with the catalogue
   and **a search with its own photo finds it first** (covered by a test and an e2e spec).
4. Files are written first (key `products/admin/<uuid>`), then the row is inserted; if the insert fails the files are
   removed again. Replacing a photo uses a new key, so browsers and caches never keep showing the old picture, and removes
   the old files (only those under `products/admin/`; dataset photos are left alone).

**Stop selling, or delete.** A product that is **not selling** disappears from listing, search, similar products, the
sitemap and category filters and cannot be added to a cart (404); staff still see it, and it can be sold again at any
time. Existing orders are not affected. A product can be **deleted** only if no order ever contained it (one added by
mistake, say): `order_items.product_id` is `ON DELETE RESTRICT`, so past orders keep their product. Deleting removes its
cart and wishlist lines (`CASCADE`), deletes pictures that were uploaded in the back office (dataset pictures stay on
disk), drops the caches and writes `product.delete` with the name to the activity log. The product row is locked while
this happens, as checkout locks it too.

**Product screens.** The status is a switch in the list, in the photo grid, on phone cards and at the top of the product
page. One tap applies it at once, with **Undo** instead of a confirmation, and the row stays where it is even in a list
filtered by status (the tabs' counts follow); changing several at once asks first. A failed change puts the switch back
and says why. The row's "⋯" menu edits the price and shelf count without leaving the list (only the fields you changed
are sent) and deletes; for an ordered product it explains why not and offers to stop selling. The edit page puts price
and stock right after the name, keeps what you typed when the status changes, and goes back to the same list page.
Administrators see all of this read-only.

**Caches.** Every catalogue change (including stock and reviews) drops the Redis entries that could show stale data (cached
similar-product lists and the filter options, `SearchCache.invalidate_catalogue`). What is *not* invalidated: Next.js
caches the API responses behind its pages for a short time (`revalidate`: 60 s for listing and product pages, 5 min for
similar products), so the storefront can show a product, its price or its rating for up to a minute after a change (a page nobody has opened for a while may show its old copy once, then refresh: Next serves a stale entry while it revalidates). The API
refuses to sell a product that stopped selling immediately; only the page lags. A product's review list is refetched by the browser on
load, so reviews themselves are current.

## Demo data

`make seed-demo` fills a development database so the dashboard has something to show: about 25 customers
(`demo-<name>@example.com`, all with the password `DemoPass12345`) and 75 to 80 orders over 45 days in **every state**, with
addresses, payments, tracking numbers, history events, stock decrements and reviews (`src/angel/cli/seed_demo.py`; the newest few
orders are fixed: one awaiting payment, two just paid). It is deterministic for a `--seed`, **refuses `APP_ENV=prod`**, does
nothing if the demo customers already exist, and `make seed-demo-clean` removes exactly what it made, gives the stock back and
recomputes the affected ratings. Options: `make seed-demo ARGS="--customers 40 --orders 120 --days 60 --seed 7"`. Refunding a
demo order works with `PAYMENTS_MODE=offline` (the default for development); a real QPay gateway would refuse the made-up
payment ids.

## Tests

* API: `test_admin_access.py` (roles, live demotion, inactive admin, CLI), `test_admin_products_api.py` (access control for
  every endpoint, listing, create from a photo and found by search, validation and upload hardening, cleanup on failure,
  edits, photo replacement, stopping a sale everywhere, cache invalidation, rate limit), `test_admin_product_delete_api.py`
  (what deletion removes and when it refuses), `test_admin_orders_api.py`,
  `test_order_fulfillment_api.py` (every transition valid and invalid, a race, refunds with success, provider failure and
  restock on and off, cancel, emails, events, what the customer may see), `test_order_requests_api.py` (when each request can
  be made, the window, ownership, roles, refund and restock exactly once, races with shipping and withdrawal), `test_admin_dashboard_api.py` (the figures against
  hand-built orders, customers, suspending, stock, access), `test_reviews_api.py` (below), `test_demo_seed.py` (the data is
  consistent, repeatable and removable), `test_admin_units.py`.
* Web: `src/features/admin/*.test.ts(x)` (gate, nav, dashboard, orders and their dialogs, customers, reviews,
  list parameters, the figures' arithmetic), `components/layout/shop-chrome.test.tsx`, `features/auth/landing.test.ts`.
* End to end (run as an administrator and as a warehouse worker, `make e2e` creates both): `apps/web/e2e/admin.spec.ts` and `admin-panel.spec.ts`; accessibility sweeps in `a11y.spec.ts`; see
  `docs/e2e.md`.

## Limits

No product deletion, product description or gallery of several photos, no retention policy for the activity log, and
no S3 storage (photos go to local disk through the `Storage` interface, as in development). Two staff roles and no finer
permissions inside them, and nobody can be promoted from the UI. No stock movement history beyond the activity log's before/after. No discount codes, tax, partial returns, exchanges or partial refunds. Emails are logged,
not sent.
