"""Хөгжүүлэлтийн demo өгөгдөл: customer, review болон 1.5 сарын турш бүх төлөвт орсон захиалгууд.
Ингэснээр admin dashboard дээр харах зүйлтэй болно.

Бүх өгөгдөл зохиомол. Ижил `--seed` өгвөл яг ижил өгөгдөл гарна. Customer-ууд
`demo-<name>@example.com` хаягтай, бүгд нэг ил мэдэгдсэн нууц үгтэй. `clean` нь зөвхөн энэ
command-ын үүсгэснийг устгаж, stock-ийг буцаана.

Захиалгыг checkout-ийн бичдэг хүснэгтүүдэд, түүхийг нь event болгон бичдэг. Тиймээс admin дэлгэц
болон customer-ийн захиалгын хуудас тэднийг жинхэнэ захиалга шиг харуулна. Production дээр хэзээ ч
ажиллахгүй.
"""

import argparse
import asyncio
import random
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from angel.core.config import Settings, get_settings
from angel.core.security import hash_password
from angel.db.engine import create_engine
from angel.models import (
    Address,
    Order,
    OrderEvent,
    OrderItem,
    Payment,
    Product,
    Review,
    User,
)
from angel.models.user import ROLE_CUSTOMER
from angel.schemas.commerce.order import ShippingMethodId
from angel.services.catalog.sizes import sizes_for
from angel.services.commerce.shipping import shipping_cost, zone_for

# Хүргэгдсэн бараа бүрийн хэдэн хувьд нь худалдан авагч review бичих вэ.
REVIEW_CHANCE = 0.5
FRESH_STATUSES = {0: "pending", 1: "paid", 2: "paid"}
FRESH_STATUSES_END = 8
DEMO_PASSWORD = "DemoPass12345"  # noqa: S105 - зөвхөн хөгжүүлэлтэд, скрипт хэвлэдэг
EMAIL_PREFIX = "demo-"
EMAIL_DOMAIN = "@example.com"
CARRIERS = {
    "Монгол шуудан": lambda r: f"MP{r.randrange(10**8, 10**9)}MN",
    "Дэлгүүрийн хүргэлт": lambda r: f"LK{r.randrange(10**6, 10**7)}",
}

# Имэйлд латин нэрийг, дэлгэцэнд кирилл нэрийг ашиглана.
FIRST = {
    "Bilguun": "Билгүүн",
    "Enkhjin": "Энхжин",
    "Temuulen": "Тэмүүлэн",
    "Nomin": "Номин",
    "Ganbold": "Ганболд",
    "Oyun": "Оюун",
    "Tuvshin": "Түвшин",
    "Saruul": "Саруул",
    "Anand": "Ананд",
    "Khulan": "Хулан",
    "Dorj": "Дорж",
    "Munkh": "Мөнх",
    "Altan": "Алтан",
    "Narantuya": "Нарантуяа",
    "Batsaikhan": "Батсайхан",
    "Zaya": "Заяа",
}
LAST = {
    "Batbayar": "Батбаяр",
    "Ganbat": "Ганбат",
    "Erdene": "Эрдэнэ",
    "Dorjsuren": "Доржсүрэн",
    "Purev": "Пүрэв",
    "Tumur": "Төмөр",
    "Sukhbat": "Сүхбат",
    "Bold": "Болд",
    "Chuluun": "Чулуун",
    "Damdin": "Дамдин",
    "Lkhagva": "Лхагва",
    "Naran": "Наран",
}
# (аймаг/хот, дүүрэг/сум, хороо/баг, гудамж-байр-тоот, нэмэлт)
ADDRESSES = (
    ("Улаанбаатар", "Баянгол", "3-р хороо", "Энхтайваны өргөн чөлөө 12", "45 тоот, 3-р орц"),
    ("Улаанбаатар", "Сүхбаатар", "1-р хороо", "Жигжиджавын гудамж 7", "12 тоот"),
    ("Улаанбаатар", "Хан-Уул", "11-р хороо", "Зайсан, 25-р байр", "2-р давхар"),
    ("Улаанбаатар", "Баянзүрх", "20-р хороо", "Нарны зам 31", "8 тоот"),
    ("Улаанбаатар", "Чингэлтэй", "4-р хороо", "Бага тойруу 14", None),
    ("Улаанбаатар", "Сонгинохайрхан", "9-р хороо", "Дунд гол, 3-р байр", "67 тоот"),
    ("Дархан-Уул", "Дархан", "5-р баг", "10-р дэнж, 4-р байр", "21 тоот"),
    ("Орхон", "Баян-Өндөр", "2-р баг", "Найрамдлын гудамж 9", None),
    ("Өмнөговь", "Даланзадгад", "1-р баг", "Төв талбайн хойд 5", "3 тоот"),
    ("Хөвсгөл", "Мөрөн", "3-р баг", "Сүхбаатарын гудамж 18", None),
    ("Төв", "Зуунмод", "2-р баг", "Хотхон, 6-р байр", "14 тоот"),
)
REVIEW_TEXT: dict[int, list[tuple[str, str]]] = {
    5: [
        ("Маш таалагдлаа", "Зурагтай яг адилхан, даавуу нь сайн. Дахин авна."),
        ("Яг тохирлоо", "Хэмжээ нь яг таарсан, хурдан ирсэн. Маш их баяртай байна."),
        ("Чанартай", "Үнэндээ хүлээснээс илүү сайн чанартай байлаа."),
    ],
    4: [
        ("Сайн байна", "Чанар сайн. Өнгө нь зурагнаас бага зэрэг өөр байна."),
        ("Ерөнхийдөө сайн", "Таарч байна, гоё харагдана. Хүргэлт нэг өдөр хоцорсон."),
    ],
    3: [
        ("Дунд зэрэг", "Хэрэгтэй ч үнэдээ онцгой зүйл алга."),
        ("Болж байна", "Бага зэрэг жижиг сайтай, бусад нь тайлбарын дагуу."),
    ],
    2: [("Бага зэрэг урам хугарав", "Даавуу нь онлайнаар харагдсанаасаа нимгэн байна.")],
    1: [("Надад таарсангүй", "Хэмжээ таараагүй, нэг удаа угаахад оёдол нь суларсан.")],
}


@dataclass(frozen=True)
class Summary:
    customers: int
    orders: int
    reviews: int
    statuses: dict[str, int]

    def __str__(self) -> str:
        by_status = ", ".join(f"{n} {s}" for s, n in sorted(self.statuses.items()))
        return (
            f"seeded {self.customers} customers, {self.orders} orders ({by_status}) and "
            f"{self.reviews} reviews. Sign in as demo customers with password {DEMO_PASSWORD}."
        )


DEMO_EMAILS = {"pattern": f"{EMAIL_PREFIX}%{EMAIL_DOMAIN}"}


async def seed_demo(
    engine: AsyncEngine,
    settings: Settings,
    *,
    customers: int = 25,
    orders: int = 80,
    days: int = 45,
    seed: int = 2026,
) -> Summary | None:
    """Demo өгөгдөл нэмнэ. Аль хэдийн байвал None (шинээр эхлэхийн тулд эхлээд `clean` ажиллуул)."""
    if settings.app_env == "prod":
        raise SystemExit("refusing to seed demo data when APP_ENV=prod")
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session, session.begin():
        existing = await session.execute(
            text("SELECT 1 FROM users WHERE email LIKE :pattern LIMIT 1"), DEMO_EMAILS
        )
        if existing.first() is not None:
            return None
        pool = await _products(session)
        if not pool:
            raise SystemExit("there are no products to order: run `make ingest` first")
        # Захиалгын event-д үйлдэл хийсэн хүнийг бичнэ. Илгээх нь агуулахын ажилтны ажил тул тэднээс
        # сонгоно. Агуулахын ажилтан байхгүй бол админыг авна.
        admin = (
            await session.execute(
                text(
                    "SELECT id, email FROM users WHERE role IN ('warehouse', 'admin') "
                    "ORDER BY (role = 'warehouse') DESC, id LIMIT 1"
                )
            )
        ).first()
        rng = random.Random(seed)  # noqa: S311 - demo өгөгдөл, аюулгүй байдалд биш
        maker = _Maker(session, settings, rng, days, pool, admin)
        await maker.run(customers, orders)
    return Summary(customers, maker.orders_made, maker.reviews_made, dict(maker.statuses))


async def clean_demo(engine: AsyncEngine) -> str:
    """Demo customer-ийг захиалга, review-тэй нь устгаж, stock-ийг буцааж, review бичсэн
    бүтээгдэхүүний rating-ийг дахин бодно."""
    async with engine.begin() as connection:
        found = await connection.execute(
            text("SELECT id FROM users WHERE email LIKE :pattern"), DEMO_EMAILS
        )
        ids = found.scalars().all()
        if not ids:
            return "no demo data to remove"
        params: dict[str, Any] = {"ids": list(ids)}
        # Цуцлагдаагүй захиалга бүр stock эзэлдэг. Төлбөрийг нь буцаасан захиалга бараагаа буцааж
        # өгөөгүй бол л stock эзэлсэн хэвээр.
        await connection.execute(
            text(
                """
                UPDATE products p SET stock_quantity = p.stock_quantity + t.units
                FROM (
                    SELECT oi.product_id, SUM(oi.quantity) AS units
                    FROM order_items oi JOIN orders o ON o.id = oi.order_id
                    WHERE o.user_id = ANY(:ids) AND (
                        o.status IN ('pending', 'paid', 'shipped', 'delivered')
                        OR (o.status = 'refunded' AND EXISTS (
                            SELECT 1 FROM order_events e
                            WHERE e.order_id = o.id AND e.type = 'refunded'
                              AND e.data ->> 'restock' = 'false'))
                    )
                    GROUP BY oi.product_id
                ) t WHERE p.id = t.product_id
                """
            ),
            params,
        )
        reviewed = (
            (
                await connection.execute(
                    text("SELECT DISTINCT product_id FROM reviews WHERE user_id = ANY(:ids)"),
                    params,
                )
            )
            .scalars()
            .all()
        )
        orders = (
            await connection.execute(text("DELETE FROM orders WHERE user_id = ANY(:ids)"), params)
        ).rowcount
        await connection.execute(text("DELETE FROM users WHERE id = ANY(:ids)"), params)
        await _recompute_ratings(connection, list(reviewed))
    return f"removed {len(ids)} demo customers and {orders} orders"


async def _recompute_ratings(connection: Any, product_ids: list[int]) -> None:
    if not product_ids:
        return
    await connection.execute(
        text(
            """
            UPDATE products SET
              rating_count = (SELECT COUNT(*) FROM reviews r
                              WHERE r.product_id = products.id AND r.status = 'published'),
              rating_average = COALESCE((SELECT ROUND(AVG(r.rating), 2) FROM reviews r
                              WHERE r.product_id = products.id AND r.status = 'published'), 0)
            WHERE id = ANY(:ids)
            """
        ),
        {"ids": product_ids},
    )


@dataclass
class _Item:
    product: Product
    size: str
    quantity: int


async def _products(session: AsyncSession) -> list[Product]:
    from sqlalchemy import select

    rows = await session.execute(
        select(Product)
        .where(Product.is_active.is_(True), Product.stock_quantity > 0)
        .order_by(Product.id)
        .limit(400)
    )
    return list(rows.scalars())


class _Maker:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        rng: random.Random,
        days: int,
        pool: list[Product],
        admin: Any,
    ) -> None:
        self.session, self.settings, self.rng, self.days = session, settings, rng, days
        self.now = datetime.now(UTC).replace(microsecond=0)
        self.admin = admin
        shuffled = list(pool)
        rng.shuffle(shuffled)
        self.pool = shuffled
        # Цөөн хэдэн барааг бусдаасаа хамаагүй их зарагдахаар хийсэн. Ингэснээр "top products" бодит
        # эрэмбэ шиг харагдана.
        self.weights = [1 / (rank + 1) ** 0.9 for rank in range(len(shuffled))]
        self.stock = {p.id: p.stock_quantity for p in shuffled}
        self.sold: Counter[int] = Counter()
        self.statuses: Counter[str] = Counter()
        self.numbers: set[str] = set()
        self.orders_made = 0
        self.reviews_made = 0
        self.touched: set[int] = set()

    # --- хэрэглэгч -----------------------------------------------------------------------------

    async def run(self, customers: int, orders: int) -> None:
        people = await self._customers(customers)
        reviewed: set[tuple[int, int]] = set()
        for index in range(orders):
            await self._order(people, reviewed, index)
        await self.session.flush()
        for product_id, units in self.sold.items():
            await self.session.execute(
                text("UPDATE products SET stock_quantity = stock_quantity - :u WHERE id = :i"),
                {"u": units, "i": product_id},
            )
        await _recompute_ratings(await self.session.connection(), sorted(self.touched))

    async def _customers(self, count: int) -> list["_Person"]:
        password_hash = hash_password(DEMO_PASSWORD)
        names: set[str] = set()
        people: list[_Person] = []
        while len(people) < count:
            first, last = self.rng.choice(list(FIRST)), self.rng.choice(list(LAST))
            if (first, last) in {(p.first, p.last) for p in people}:
                continue
            email = f"{EMAIL_PREFIX}{first}.{last}{EMAIL_DOMAIN}".lower()
            if email in names:
                continue
            names.add(email)
            # Ихэнх хэрэглэгч эрт бүртгүүлсэн, гуравны нэг нь энэ хугацаанд бүртгүүлсэн.
            joined_days_ago = (
                self.rng.uniform(0.2, self.days)
                if self.rng.random() < 0.3
                else self.rng.uniform(self.days + 1, self.days + 60)
            )
            joined = self.now - timedelta(days=joined_days_ago)
            user = User(
                email=email,
                password_hash=password_hash,
                full_name=f"{LAST[last]} {FIRST[first]}",
                role=ROLE_CUSTOMER,
                is_active=len(people) != count - 1 or count < 5,
                created_at=joined,
                updated_at=joined,
            )
            self.session.add(user)
            await self.session.flush()
            region, city, khoroo, street, extra = self.rng.choice(ADDRESSES)
            prefix = self.rng.choice((99, 95, 94, 91, 88, 85, 80))
            phone = f"+976{prefix}{self.rng.randrange(10**5, 10**6)}"
            address = Address(
                user_id=user.id,
                full_name=user.full_name,
                region=region,
                city=city,
                khoroo=khoroo,
                line1=street,
                line2=extra,
                postal_code="",
                country="MN",
                phone=phone,
                is_default=True,
                created_at=joined,
                updated_at=joined,
            )
            self.session.add(address)
            people.append(
                _Person(
                    user,
                    first,
                    last,
                    joined_days_ago,
                    address,
                    self.rng.choice((0.3, 1, 1, 1, 3, 6)),
                )
            )
        return people

    # --- захиалга -----------------------------------------------------------------------------

    def _status_for(self, age_hours: float) -> str:
        table: list[tuple[float, dict[str, float]]] = [
            (1, {"pending": 0.6, "paid": 0.4}),
            (24, {"paid": 0.65, "shipped": 0.25, "cancelled": 0.07, "refunded": 0.03}),
            (
                72,
                {
                    "paid": 0.25,
                    "shipped": 0.45,
                    "delivered": 0.2,
                    "cancelled": 0.05,
                    "refunded": 0.05,
                },
            ),
            (192, {"shipped": 0.25, "delivered": 0.6, "cancelled": 0.05, "refunded": 0.1}),
            (float("inf"), {"delivered": 0.85, "refunded": 0.07, "cancelled": 0.08}),
        ]
        for limit, odds in table:
            if age_hours < limit:
                return self.rng.choices(list(odds), weights=list(odds.values()))[0]
        raise AssertionError("unreachable")

    def _items(self) -> list[_Item]:
        chosen: dict[int, _Item] = {}
        for _ in range(self.rng.choices((1, 2, 3), weights=(5, 3, 1))[0]):
            product = self.rng.choices(self.pool, weights=self.weights)[0]
            quantity = self.rng.choices((1, 2), weights=(4, 1))[0]
            if product.id in chosen or self.stock[product.id] < quantity:
                continue
            sizes = sizes_for(product)
            chosen[product.id] = _Item(product, self.rng.choice(sizes) if sizes else "", quantity)
        return list(chosen.values())

    def _number(self) -> str:
        while True:
            # new_order_number() санамсаргүй утга өгдөг тул оронд нь seed-тэй generator-оос сонгоно.
            number = "LK-" + "".join(
                self.rng.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(8)
            )
            if number not in self.numbers:
                self.numbers.add(number)
                return number

    async def _order(
        self, people: list["_Person"], reviewed: set[tuple[int, int]], index: int
    ) -> None:
        rng = self.rng
        # Хамгийн шинэ цөөн захиалгын төлөвийг тогтмол өгнө: төлбөр хүлээж байгаа, дөнгөж төлсөн,
        # дараа нь өнөөдрийн хэдэн захиалга (бодит дэлгүүр ийм харагддаг). Бусад нь хуучин байх
        # тусам цөөрнө.
        fresh = FRESH_STATUSES.get(index)
        if fresh:
            age_days = rng.uniform(0.003, 0.03)
        elif index < FRESH_STATUSES_END:
            age_days = rng.uniform(0.05, 1.0)
        else:
            age_days = self.days * rng.random() ** 1.3
        created = self.now - timedelta(days=age_days)
        eligible = [p for p in people if p.joined_days_ago > age_days and p.user.is_active]
        items = self._items()
        if not eligible or not items:
            return
        person = rng.choices(eligible, weights=[p.weight for p in eligible])[0]
        status = fresh or self._status_for(age_days * 24)
        number = self._number()

        subtotal = sum(i.product.price_cents * i.quantity for i in items)
        zone = zone_for(person.address.region)
        method: ShippingMethodId = rng.choice(
            ("standard", "standard", "express", "pickup")
            if zone == "ub"
            else ("standard", "standard", "pickup")
        )
        shipping = shipping_cost(self.settings, method, subtotal, zone)
        # Алхам бүр хэзээ болсныг тооцно. Цаг нь ирээдүйд таарвал тэр алхамд хараахан хүрээгүй гэж
        # үзнэ.
        paid_at = created + timedelta(minutes=rng.uniform(1, 6))
        shipped_at = paid_at + timedelta(hours=rng.uniform(3, 30))
        delivered_at = shipped_at + timedelta(days=rng.uniform(1, 5))
        horizon = self.now - timedelta(minutes=1)
        refund_after = rng.choices(("paid", "shipped", "delivered"), weights=(2, 3, 5))[0]
        if status == "refunded":
            refund_after = _reachable(refund_after, shipped_at, delivered_at, horizon)
            status_of_chain = refund_after
        else:
            status_of_chain = status
        if status in ("shipped", "delivered"):
            status = status_of_chain = _reachable(status, shipped_at, delivered_at, horizon)
        if status == "pending":
            # Захиалга expiry sweep-ийн хугацаанаас удаан pending байж болохгүй (тийм бол аль хэдийн
            # цуцлагдах байсан).
            created = self.now - timedelta(minutes=rng.uniform(2, 12))
            paid_at = created
        if status in ("paid", "refunded") and paid_at > horizon:
            created = self.now - timedelta(minutes=30)
            paid_at = created + timedelta(minutes=2)

        order = Order(
            number=number,
            user_id=person.user.id,
            status=status,
            idempotency_key=f"demo-{number}",
            currency=self.settings.currency,
            subtotal_cents=subtotal,
            shipping_cents=shipping,
            total_cents=subtotal + shipping,
            shipping_method=method,
            shipping_address={
                "full_name": person.address.full_name,
                "region": person.address.region,
                "city": person.address.city,
                "khoroo": person.address.khoroo,
                "line1": person.address.line1,
                "line2": person.address.line2,
                "postal_code": person.address.postal_code,
                "country": person.address.country,
                "phone": person.address.phone,
            },
            contact_email=person.user.identifier,
            created_at=created,
        )
        events: list[tuple[str, datetime, dict[str, Any], bool]] = [("placed", created, {}, False)]
        restock = rng.random() < 0.6
        last = created
        if status not in ("pending", "cancelled"):
            order.paid_at = paid_at
            last = paid_at
            events.append(("paid", paid_at, {"amount_cents": order.total_cents}, False))
            reached = status_of_chain
            if reached in ("shipped", "delivered"):
                shipment: dict[str, Any] = {}
                if order.shipping_method != "pickup":  # дэлгүүрээс авах захиалга: тээвэрлэгчгүй
                    carrier = rng.choice(list(CARRIERS))
                    order.carrier, order.tracking_number = carrier, CARRIERS[carrier](rng)
                    shipment = {"carrier": carrier, "tracking_number": order.tracking_number}
                order.shipped_at = last = shipped_at
                events.append(("shipped", shipped_at, shipment, True))
            if reached == "delivered":
                order.delivered_at = last = delivered_at
                events.append(("delivered", delivered_at, {}, True))
            if status == "refunded":
                refunded_at = min(last + timedelta(hours=rng.uniform(2, 70)), horizon)
                order.refunded_at = last = max(refunded_at, last)
                reason = rng.choice(
                    ("Arrived damaged", "Did not fit", "Changed their mind", "Wrong item sent")
                )
                events.append(
                    (
                        "refunded",
                        last,
                        {"reason": reason, "restock": restock, "amount_cents": order.total_cents},
                        True,
                    )
                )
        if status == "cancelled":
            expired = rng.random() < 0.7
            cancelled_at = created + timedelta(
                minutes=rng.uniform(31, 90) if expired else rng.uniform(5, 600)
            )
            order.cancelled_at = last = min(cancelled_at, horizon)
            order.cancel_reason = "expired" if expired else "admin"
            events.append(("cancelled", last, {"reason": order.cancel_reason}, not expired))
        order.updated_at = last

        self.session.add(order)
        await self.session.flush()
        for item in items:
            self.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=item.product.id,
                    product_name=item.product.name,
                    product_slug=item.product.slug,
                    image_key=item.product.image_key,
                    size=item.size,
                    unit_price_cents=item.product.price_cents,
                    quantity=item.quantity,
                    created_at=created,
                    updated_at=created,
                )
            )
        payment_status = {
            "pending": "requires_payment",
            "cancelled": "canceled",
            "refunded": "refunded",
        }.get(status, "succeeded")
        self.session.add(
            Payment(
                order_id=order.id,
                provider="offline",
                provider_payment_id=f"pay_offline_demo_{number.lower()}",
                status=payment_status,
                amount_cents=order.total_cents,
                currency=order.currency,
                # Offline demo төлбөр дэлгүүрийн үндсэн валютаар, 1:1 ханшаар.
                charge_currency=order.currency,
                charge_minor=order.total_cents,
                exchange_rate=Decimal(1),
                refund_id=f"re_offline_demo_{number.lower()}" if status == "refunded" else None,
                created_at=created,
                updated_at=last,
            )
        )
        for event_type, at, data, by_admin in events:
            if by_admin and self.admin is not None:
                data = {**data, "actor": self.admin.email}
            self.session.add(
                OrderEvent(
                    order_id=order.id,
                    type=event_type,
                    data=data,
                    actor_id=self.admin.id if by_admin and self.admin is not None else None,
                    created_at=at,
                    updated_at=at,
                )
            )

        holds_stock = status in ("pending", "paid", "shipped", "delivered") or (
            status == "refunded" and not restock
        )
        for item in items:
            self.stock[item.product.id] -= item.quantity
            if holds_stock:
                self.sold[item.product.id] += item.quantity
            else:
                # Захиалга stock эзлээгүй (цуцлагдсан) эсвэл бараагаа буцааж өгсөн бол stock-ийг
                # буцааж нэмнэ.
                self.stock[item.product.id] += item.quantity
        self.orders_made += 1
        self.statuses[status] += 1
        await self._reviews(order, person, items, reviewed)

    async def _reviews(
        self, order: Order, person: "_Person", items: list[_Item], reviewed: set[tuple[int, int]]
    ) -> None:
        if order.status != "delivered" or order.delivered_at is None:
            return
        for item in items:
            key = (person.user.id, item.product.id)
            if key in reviewed or self.rng.random() >= REVIEW_CHANCE:
                continue
            posted = order.delivered_at + timedelta(days=self.rng.uniform(1, 10))
            if posted > self.now - timedelta(minutes=1):
                continue
            rating = self.rng.choices((5, 4, 3, 2, 1), weights=(50, 28, 12, 6, 4))[0]
            title, body = self.rng.choice(REVIEW_TEXT[rating])
            reviewed.add(key)
            self.session.add(
                Review(
                    product_id=item.product.id,
                    user_id=person.user.id,
                    order_id=order.id,
                    rating=rating,
                    title=title,
                    body=body if self.rng.random() < 0.8 else None,
                    status="hidden" if self.rng.random() < 0.04 else "published",
                    created_at=posted,
                    updated_at=posted,
                )
            )
            self.touched.add(item.product.id)
            self.reviews_made += 1


@dataclass
class _Person:
    user: User
    first: str
    last: str
    joined_days_ago: float
    address: Address
    weight: float


def _reachable(wanted: str, shipped: datetime, delivered: datetime, horizon: datetime) -> str:
    """`wanted` хүртэлх шатуудаас (paid, shipped, delivered) одоо болсон хамгийн сүүлийнх."""
    if wanted == "delivered" and delivered <= horizon:
        return "delivered"
    if wanted in ("delivered", "shipped") and shipped <= horizon:
        return "shipped"
    return "paid"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="seed_demo", description=__doc__)
    parser.add_argument("--clean", action="store_true", help="remove the demo data instead")
    parser.add_argument("--customers", type=int, default=25)
    parser.add_argument("--orders", type=int, default=80)
    parser.add_argument("--days", type=int, default=45, help="how far back orders go")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args(argv)
    print(asyncio.run(_run(args)))
    return 0


async def _run(args: argparse.Namespace) -> str:
    settings = get_settings()
    if settings.app_env == "prod":
        raise SystemExit("refusing to touch demo data when APP_ENV=prod")
    engine = create_engine(settings.database_url)
    try:
        if args.clean:
            return await clean_demo(engine)
        summary = await seed_demo(
            engine,
            settings,
            customers=args.customers,
            orders=args.orders,
            days=args.days,
            seed=args.seed,
        )
    finally:
        await engine.dispose()
    return (
        str(summary) if summary else "demo data is already there (make seed-demo-clean removes it)"
    )
