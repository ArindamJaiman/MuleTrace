from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from .schemas import Account, AccountType, Bank, Transaction

SCHEMA_VERSION = "v2.0"

BANKS: list[Bank] = [
    Bank(bank_id="INDUS", display_name="Indus Crest Bank", short_name="Indus Crest", color="#38bdf8"),
    Bank(bank_id="SOVRN", display_name="Sovereign Horizon Bank", short_name="Sovereign", color="#818cf8"),
    Bank(bank_id="KAVRI", display_name="Kaveri Digital Bank", short_name="Kaveri", color="#2dd4bf"),
    Bank(bank_id="ARAV", display_name="Aravalli Commerce Bank", short_name="Aravalli", color="#94a3b8"),
]
BANK_MAP: dict[str, Bank] = {b.bank_id: b for b in BANKS}
BANK_IDS: list[str] = [b.bank_id for b in BANKS]

SIM_START = datetime(2026, 12, 10, 0, 0, 0, tzinfo=timezone.utc)
SIM_END = datetime(2026, 12, 17, 0, 0, 0, tzinfo=timezone.utc)
DEMO_DEFAULT_AT = datetime(2026, 12, 16, 18, 0, 0, tzinfo=timezone.utc)
HERO_TX_AT = datetime(2026, 12, 14, 11, 30, 0, tzinfo=timezone.utc)

FIRST_NAMES = [
    "Aarav", "Ananya", "Rohan", "Priya", "Vikram", "Neha", "Kabir", "Meera",
    "Arjun", "Kavya", "Siddharth", "Diya", "Aditya", "Ishita", "Dev", "Riya",
    "Karan", "Nandini", "Pranav", "Shreya", "Nikhil", "Pooja", "Rahul", "Tanvi",
    "Varun", "Aditi", "Suresh", "Lakshmi", "Deepak", "Sneha", "Manish", "Anjali",
    "Harsh", "Kritika", "Gaurav", "Divya", "Tarun", "Sakshi", "Yash", "Bhavna",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Nair", "Reddy", "Iyer", "Gupta", "Mehta",
    "Kulkarni", "Joshi", "Rao", "Das", "Kapoor", "Malhotra", "Bhat", "Desai",
    "Choudhary", "Pillai", "Menon", "Bose", "Sinha", "Agarwal", "Banerjee", "Mishra",
]
MERCHANT_NAMES = [
    ("BazaarMart Retail Hub", "Groceries & Retail"),
    ("Dakshin Fresh Grocers", "Fresh Produce"),
    ("MetroPulse Pharmacy", "Healthcare"),
    ("Solstice Flash Apparel", "Apparel & Flash Sale"),
    ("Verve Electronics Depot", "Consumer Electronics"),
    ("Narmada Cloud Kitchen", "Food & Beverage"),
    ("UrbanWeave Home Goods", "Home & Living"),
    ("KisanDirect Produce", "Agri Marketplace"),
    ("CivicFuel Station Network", "Fuel & Mobility"),
    ("BrightLeaf Books & Stationery", "Books & Education"),
    ("ClearWave Telecom Recharge", "Utilities & Telecom"),
    ("HarborTech Repairs", "Services"),
]
NEUTRAL_ENTITY_NAMES = [
    "Deccan Commerce Co", "Solis Trade Works", "Navira Retail Ops", "Coromandel Goods",
    "Kaveri Supply Desk", "LoomCraft Ventures", "CedarBay Trading", "Horizon Line Mart",
    "PrismWorks Retail", "VertexLine Traders", "Malabar Fresh Co", "IndigoBay Exports",
    "Trident Mart Ops", "WestWind Supplies", "BlueRiver Commerce", "Meridian Goods Co",
    "RiverStone Ventures", "ClearLine Trading", "Vindhya Wholesale", "AmberLeaf Retail",
]


@dataclass
class GroundTruthEntry:
    scenario_id: str
    account_id: str
    is_planted_mule: bool
    pattern_id: str
    activation_time: Optional[str] = None


@dataclass
class GeneratedScenario:
    scenario_id: str
    name: str
    description: str
    seed: int
    schema_version: str
    is_evaluation: bool
    is_benchmark: bool
    is_blind_challenge: bool
    start_time: str
    end_time: str
    default_at: str
    accounts: list[Account]
    transactions: list[Transaction]
    ground_truth: list[GroundTruthEntry]
    hero_account_id: Optional[str] = None
    hero_merchant_id: Optional[str] = None
    hero_flash_merchant_id: Optional[str] = None
    hero_tx_id: Optional[str] = None
    hero_tx_at: Optional[str] = None
    hero_scope_demo: Optional[str] = None


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rand_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def _rand_ts(rng: random.Random, start: datetime, end: datetime) -> datetime:
    span = int((end - start).total_seconds())
    return start + timedelta(seconds=rng.randint(0, max(span, 1)))


def _rupees_to_paise(rupees: float) -> int:
    return int(round(rupees * 100))


def _opaque_id(scenario_id: str, bank_id: str, slot: int, used: set[str]) -> str:
    """Deterministic opaque account ID completely independent of planted role or category."""
    salt = 0
    while True:
        digest = hashlib.sha256(f"{SCHEMA_VERSION}:{scenario_id}:{bank_id}:{slot}:{salt}".encode("utf-8")).hexdigest()
        num = int(digest[:6], 16) % 9000 + 1000
        cand = f"MT-{bank_id[0]}-{num:04d}"
        if cand not in used:
            used.add(cand)
            return cand
        salt += 1


class _ScenarioBuilder:
    def __init__(self, scenario_id: str, seed: int):
        self.scenario_id = scenario_id
        self.rng = random.Random(seed)
        self.accounts: list[Account] = []
        self.acc_map: dict[str, Account] = {}
        self.transactions: list[Transaction] = []
        self.gt_map: dict[str, GroundTruthEntry] = {}
        self._used_ids: set[str] = set()
        self._slot = 1
        self._tx_counter = 1

    def next_opaque_id(self, bank_id: str) -> str:
        aid = _opaque_id(self.scenario_id, bank_id, self._slot, self._used_ids)
        self._slot += 1
        return aid

    def add_account(
        self,
        bank_id: str,
        account_type: AccountType,
        display_name: str,
        opened_days_ago: int,
        category: Optional[str] = None,
        is_planted_mule: bool = False,
        pattern_id: str = "normal",
        activation_time: Optional[datetime] = None,
    ) -> Account:
        aid = self.next_opaque_id(bank_id)
        acc = Account(
            account_id=aid,
            scenario_id=self.scenario_id,
            bank_id=bank_id,
            account_type=account_type,
            display_name=display_name,
            opened_at=_iso(SIM_START - timedelta(days=opened_days_ago)),
            category=category,
        )
        self.accounts.append(acc)
        self.acc_map[aid] = acc
        self.gt_map[aid] = GroundTruthEntry(
            scenario_id=self.scenario_id,
            account_id=aid,
            is_planted_mule=is_planted_mule,
            pattern_id=pattern_id,
            activation_time=_iso(activation_time) if activation_time else None,
        )
        return acc

    def add_tx(
        self,
        sender_id: str,
        receiver_id: str,
        amount_paise: int,
        timestamp: datetime,
        channel: str = "UPI",
        memo: Optional[str] = None,
        tx_id: Optional[str] = None,
    ) -> Transaction:
        if tx_id is None:
            tx_id = f"TX-{self._tx_counter:06d}"
            self._tx_counter += 1
        s_acc = self.acc_map[sender_id]
        r_acc = self.acc_map[receiver_id]
        tx = Transaction(
            transaction_id=tx_id,
            scenario_id=self.scenario_id,
            sender_id=sender_id,
            receiver_id=receiver_id,
            sender_bank=s_acc.bank_id,
            receiver_bank=r_acc.bank_id,
            amount_paise=max(int(amount_paise), 100),
            timestamp=_iso(timestamp),
            channel=channel,
            memo=memo,
        )
        self.transactions.append(tx)
        return tx

    def finalize_canonical(self) -> tuple[list[Account], list[Transaction], list[GroundTruthEntry]]:
        """Sort all outputs deterministically and reassign opaque sequential TX IDs (except TX-HERO-50000)."""
        self.transactions.sort(key=lambda t: (t.timestamp, t.sender_id, t.receiver_id, t.amount_paise, t.transaction_id))
        final_txs: list[Transaction] = []
        seq = 1
        for tx in self.transactions:
            if tx.transaction_id == "TX-HERO-50000":
                final_txs.append(tx)
            else:
                final_txs.append(tx.model_copy(update={"transaction_id": f"TX-{seq:06d}"}))
                seq += 1
        final_txs.sort(key=lambda t: (t.timestamp, t.transaction_id))
        self.accounts.sort(key=lambda a: a.account_id)
        gt_list = sorted(self.gt_map.values(), key=lambda g: g.account_id)
        return self.accounts, final_txs, gt_list


def generate_demo_main() -> GeneratedScenario:
    """Seeded 4-bank demo scenario with opaque pseudonymous account IDs, a ₹50,000
    cross-bank hero chain, fan-in/out hub, 3-bank loop, retail merchant, and flash sale."""
    sid = "demo_main"
    seed = 42
    b = _ScenarioBuilder(sid, seed)
    rng = b.rng

    # Settlement hubs
    hub_kav = b.add_account("KAVRI", "settlement_hub", "Kaveri Merchant Settlement", 1420, "Settlement Clearing", pattern_id="settlement_hub")
    hub_ind = b.add_account("INDUS", "settlement_hub", "Indus Retail Clearing", 1280, "Settlement Clearing", pattern_id="settlement_hub")

    # Legitimate merchants
    hero_merch = b.add_account("KAVRI", "merchant", "BazaarMart Retail Hub", 1095, "Groceries & Retail", pattern_id="legit_merchant")
    flash_merch = b.add_account("INDUS", "merchant", "Solstice Flash Apparel", 290, "Apparel & Flash Sale", pattern_id="hard_legit_flash_sale")
    other_merchants = [
        b.add_account("SOVRN", "merchant", "MetroPulse Pharmacy", 940, "Healthcare", pattern_id="legit_merchant"),
        b.add_account("ARAV", "merchant", "Dakshin Fresh Grocers", 810, "Fresh Produce", pattern_id="legit_merchant"),
        b.add_account("KAVRI", "merchant", "Narmada Cloud Kitchen", 680, "Food & Beverage", pattern_id="legit_merchant"),
        b.add_account("SOVRN", "merchant", "UrbanWeave Home Goods", 750, "Home & Living", pattern_id="legit_merchant"),
        b.add_account("ARAV", "merchant", "CivicFuel Station Network", 1180, "Fuel & Mobility", pattern_id="legit_merchant"),
        b.add_account("INDUS", "merchant", "Verve Electronics Depot", 610, "Consumer Electronics", pattern_id="legit_merchant"),
    ]

    # Normal personal accounts across 4 banks (160)
    personal_by_bank: dict[str, list[Account]] = {bid: [] for bid in BANK_IDS}
    all_personal: list[Account] = []
    for i in range(160):
        bid = BANK_IDS[i % 4]
        acc = b.add_account(bid, "personal", _rand_name(rng), rng.randint(140, 1100), "Retail Personal", pattern_id="normal")
        personal_by_bank[bid].append(acc)
        all_personal.append(acc)

    # Planted Hero Cross-Bank Pass-Through Chain (4 banks, ₹50,000 hero transfer)
    hero_start = datetime(2026, 12, 12, 6, 30, 0, tzinfo=timezone.utc)
    m_ind_1 = b.add_account("INDUS", "personal", "QuickSettle Ventures", 28, "Personal Current", True, "hero_cross_bank_chain", hero_start)
    m_sov_2 = b.add_account("SOVRN", "personal", "NovaBridge Enterprises", 34, "Personal Current", True, "hero_cross_bank_chain", hero_start)
    m_kav_3 = b.add_account("KAVRI", "personal", "ApexLink Trading", 19, "Personal Savings", True, "hero_cross_bank_chain", hero_start)
    m_ara_4 = b.add_account("ARAV", "personal", "VertexPay Services", 23, "Personal Current", True, "hero_cross_bank_chain", hero_start)
    m_ara_5 = b.add_account("ARAV", "personal", "SwiftAxis Solutions", 15, "Personal Savings", True, "hero_cross_bank_chain", hero_start)
    m_sov_6 = b.add_account("SOVRN", "personal", "OrbitFlow Logistics", 41, "Personal Savings", True, "hero_cross_bank_chain", hero_start)
    m_ind_7 = b.add_account("INDUS", "personal", "PrimeEdge Commerce", 52, "Personal Current", True, "hero_cross_bank_chain", hero_start)

    hero_feeders = [personal_by_bank["INDUS"][2], personal_by_bank["INDUS"][5], personal_by_bank["SOVRN"][3]]

    # Wave 1: Dec 12
    w1 = datetime(2026, 12, 12, 6, 30, 0, tzinfo=timezone.utc)
    b.add_tx(hero_feeders[0].account_id, m_ind_1.account_id, _rupees_to_paise(32000), w1, "IMPS", "Invoice ref 8812")
    b.add_tx(m_ind_1.account_id, m_sov_2.account_id, _rupees_to_paise(31100), w1 + timedelta(minutes=24), "IMPS", "Transfer onward")
    b.add_tx(m_sov_2.account_id, m_kav_3.account_id, _rupees_to_paise(29800), w1 + timedelta(minutes=52), "IMPS", "Clearing batch")
    b.add_tx(m_kav_3.account_id, m_ara_4.account_id, _rupees_to_paise(28600), w1 + timedelta(minutes=88), "NEFT", "Settlement relay")
    b.add_tx(m_ara_4.account_id, m_ara_5.account_id, _rupees_to_paise(15200), w1 + timedelta(minutes=118), "UPI", "Payout split A")
    b.add_tx(m_ara_4.account_id, m_sov_6.account_id, _rupees_to_paise(12700), w1 + timedelta(minutes=126), "IMPS", "Payout split B")
    b.add_tx(m_sov_6.account_id, m_ind_7.account_id, _rupees_to_paise(12200), w1 + timedelta(minutes=158), "IMPS", "Return hop")

    # Wave 2: Hero ₹50,000 Transfer on Dec 14 08:15 UTC (13:45 IST)
    w2 = datetime(2026, 12, 14, 8, 15, 0, tzinfo=timezone.utc)
    b.add_tx(hero_feeders[1].account_id, m_ind_1.account_id, 5000000, w2, "IMPS", "Urgent order payment", tx_id="TX-HERO-50000")
    b.add_tx(m_ind_1.account_id, m_sov_2.account_id, 4850000, w2 + timedelta(minutes=19), "IMPS", "Relay 1 — cross-bank")
    b.add_tx(m_sov_2.account_id, m_kav_3.account_id, 4690000, w2 + timedelta(minutes=46), "IMPS", "Relay 2 — cross-bank")
    b.add_tx(m_kav_3.account_id, m_ara_4.account_id, 4480000, w2 + timedelta(minutes=79), "IMPS", "Relay 3 — cross-bank")
    b.add_tx(m_ara_4.account_id, m_ara_5.account_id, 2410000, w2 + timedelta(minutes=104), "UPI", "Cash-out split A")
    b.add_tx(m_ara_4.account_id, m_sov_6.account_id, 1980000, w2 + timedelta(minutes=112), "IMPS", "Cash-out split B")
    b.add_tx(m_sov_6.account_id, m_ind_7.account_id, 1910000, w2 + timedelta(minutes=141), "IMPS", "Return leg")
    b.add_tx(m_ind_7.account_id, m_ind_1.account_id, 1840000, w2 + timedelta(minutes=175), "UPI", "Re-injection")

    # Wave 3: Dec 15 reinforcement
    w3 = datetime(2026, 12, 15, 10, 5, 0, tzinfo=timezone.utc)
    b.add_tx(hero_feeders[2].account_id, m_ind_1.account_id, _rupees_to_paise(41500), w3, "IMPS", "Vendor advance")
    b.add_tx(m_ind_1.account_id, m_sov_2.account_id, _rupees_to_paise(39900), w3 + timedelta(minutes=21), "IMPS", "Forward")
    b.add_tx(m_sov_2.account_id, m_kav_3.account_id, _rupees_to_paise(38400), w3 + timedelta(minutes=54), "IMPS", "Forward")
    b.add_tx(m_kav_3.account_id, m_ara_4.account_id, _rupees_to_paise(36900), w3 + timedelta(minutes=91), "IMPS", "Forward")
    b.add_tx(m_ara_4.account_id, m_ara_5.account_id, _rupees_to_paise(18800), w3 + timedelta(minutes=122), "UPI", "Split 1")
    b.add_tx(m_ara_4.account_id, m_sov_6.account_id, _rupees_to_paise(17200), w3 + timedelta(minutes=129), "IMPS", "Split 2")
    b.add_tx(m_ind_7.account_id, m_kav_3.account_id, _rupees_to_paise(14200), w3 + timedelta(minutes=190), "IMPS", "Bridge")
    b.add_tx(m_kav_3.account_id, m_ara_5.account_id, _rupees_to_paise(13700), w3 + timedelta(minutes=215), "UPI", "Exit")

    # Fan-In / Fan-Out Consolidation Cluster
    fan_start = datetime(2026, 12, 13, 4, 0, 0, tzinfo=timezone.utc)
    fan_hub = b.add_account("KAVRI", "personal", "PulseGrid Exports", 21, "Personal Current", True, "fan_in_out_cluster", fan_start)
    fan_outs = [
        b.add_account("ARAV", "personal", "CoreLine Agencies", 17, "Personal Savings", True, "fan_in_out_cluster", fan_start),
        b.add_account("SOVRN", "personal", "FluxGate Trading", 26, "Personal Savings", True, "fan_in_out_cluster", fan_start),
        b.add_account("INDUS", "personal", "DriftPeak Supplies", 30, "Personal Savings", True, "fan_in_out_cluster", fan_start),
        b.add_account("KAVRI", "personal", "RapidClear Desk", 14, "Personal Current", True, "fan_in_out_cluster", fan_start),
    ]
    fan_feeders = [
        personal_by_bank["INDUS"][10], personal_by_bank["INDUS"][11],
        personal_by_bank["SOVRN"][10], personal_by_bank["SOVRN"][11],
        personal_by_bank["KAVRI"][10], personal_by_bank["ARAV"][10],
    ]
    for day_offset in (0, 2):
        base = fan_start + timedelta(days=day_offset, hours=rng.randint(0, 4))
        total_in = 0
        for idx, feeder in enumerate(fan_feeders):
            amt = _rupees_to_paise(rng.randint(14500, 24000))
            total_in += amt
            b.add_tx(feeder.account_id, fan_hub.account_id, amt, base + timedelta(minutes=idx * 14), "UPI", "Rapid payment")
        out_base = base + timedelta(minutes=len(fan_feeders) * 14 + 16)
        for idx, (fout, share) in enumerate(zip(fan_outs, [0.27, 0.25, 0.23, 0.22])):
            b.add_tx(fan_hub.account_id, fout.account_id, int(total_in * share), out_base + timedelta(minutes=idx * 11), "IMPS", "Dispersal")
        b.add_tx(fan_outs[0].account_id, fan_outs[1].account_id, int(total_in * 0.14), out_base + timedelta(minutes=68), "IMPS", "Bounce")
        b.add_tx(fan_outs[1].account_id, fan_outs[2].account_id, int(total_in * 0.13), out_base + timedelta(minutes=95), "IMPS", "Bounce")

    # Closed Transfer Loop across 4 banks
    loop_start = datetime(2026, 12, 13, 12, 10, 0, tzinfo=timezone.utc)
    loop_nodes = [
        b.add_account("SOVRN", "personal", "ZenithLoop Holdings", 48, "Personal Current", True, "closed_loop", loop_start),
        b.add_account("KAVRI", "personal", "OmniRoute Enterprises", 36, "Personal Current", True, "closed_loop", loop_start),
        b.add_account("ARAV", "personal", "CrestLine Brokers", 44, "Personal Savings", True, "closed_loop", loop_start),
        b.add_account("INDUS", "personal", "BrightSpan Trading", 39, "Personal Current", True, "closed_loop", loop_start),
    ]
    for round_idx, day_off in enumerate((0, 1, 2)):
        t = loop_start + timedelta(days=day_off, minutes=round_idx * 37)
        amt = _rupees_to_paise(28000 - round_idx * 1200)
        for j in range(len(loop_nodes)):
            b.add_tx(loop_nodes[j].account_id, loop_nodes[(j + 1) % len(loop_nodes)].account_id, amt, t, "IMPS", f"Cycle ref L{round_idx + 1}")
            amt = int(amt * 0.965)
            t += timedelta(minutes=rng.randint(25, 55))

    # Low-signal planted mule pair
    slow_start = datetime(2026, 12, 11, 14, 0, 0, tzinfo=timezone.utc)
    slow_a = b.add_account("INDUS", "personal", "Kiran Verma", 320, "Retail Personal", True, "low_signal_mule", slow_start)
    slow_b = b.add_account("ARAV", "personal", "Harsh Malhotra", 410, "Retail Personal", True, "low_signal_mule", slow_start)
    for k in range(2):
        t0 = slow_start + timedelta(days=k * 2 + 1)
        in_amt = _rupees_to_paise(rng.randint(7500, 11500))
        b.add_tx(personal_by_bank["INDUS"][22 + k].account_id, slow_a.account_id, in_amt, t0, "UPI", "Personal transfer")
        b.add_tx(slow_a.account_id, slow_b.account_id, int(in_amt * 0.62), t0 + timedelta(hours=rng.randint(28, 38)), "UPI", "Repayment")

    # Hero Legitimate Merchant
    merchant_buyers = rng.sample(all_personal, 65)
    for day in range(7):
        day_start = SIM_START + timedelta(days=day)
        daily_total = 0
        for _ in range(rng.randint(14, 20)):
            buyer = rng.choice(merchant_buyers)
            amt = _rupees_to_paise(rng.randint(450, 3200))
            daily_total += amt
            b.add_tx(buyer.account_id, hero_merch.account_id, amt, day_start + timedelta(hours=rng.randint(4, 15), minutes=rng.randint(0, 59)), "UPI", "Retail order")
        if daily_total > 0:
            b.add_tx(hero_merch.account_id, hub_kav.account_id, int(daily_total * 0.94), day_start + timedelta(hours=18, minutes=30), "NEFT", "Daily settlement")

    # Flash-sale stress merchant
    flash_buyers = rng.sample(all_personal, 24)
    for day in range(7):
        day_start = SIM_START + timedelta(days=day)
        n_tx = 12 if day in (4, 5) else rng.randint(1, 3)
        daily_sum = 0
        for _ in range(n_tx):
            buyer = rng.choice(flash_buyers)
            amt = _rupees_to_paise(rng.randint(1200, 4800))
            daily_sum += amt
            b.add_tx(buyer.account_id, flash_merch.account_id, amt, day_start + timedelta(hours=rng.randint(5, 14), minutes=rng.randint(0, 59)), "UPI", "Flash sale checkout")
        if daily_sum > 0:
            ch = "IMPS" if day == 4 else "NEFT"
            hr = 17 if day == 4 else 19
            b.add_tx(flash_merch.account_id, hub_ind.account_id, int(daily_sum * (0.88 if day == 4 else 0.90)), day_start + timedelta(hours=hr, minutes=10 if day == 4 else 0), ch, "Sale settlement")

    # Other legitimate merchants
    for merch in other_merchants:
        target_hub = hub_kav if merch.bank_id in ("KAVRI", "ARAV") else hub_ind
        local_pool = rng.sample(all_personal, 30)
        for day in range(7):
            day_start = SIM_START + timedelta(days=day)
            daily_sum = 0
            for _ in range(rng.randint(5, 9)):
                buyer = rng.choice(local_pool)
                amt = _rupees_to_paise(rng.randint(280, 2600))
                daily_sum += amt
                b.add_tx(buyer.account_id, merch.account_id, amt, day_start + timedelta(hours=rng.randint(3, 16), minutes=rng.randint(0, 59)), "UPI", "Store purchase")
            if daily_sum > 0:
                b.add_tx(merch.account_id, target_hub.account_id, int(daily_sum * 0.92), day_start + timedelta(hours=18, minutes=45), "NEFT", "Settlement batch")

    # Normal P2P background
    for _ in range(620):
        src = rng.choice(all_personal)
        dst = rng.choice(all_personal)
        if src.account_id == dst.account_id:
            continue
        amt = _rupees_to_paise(rng.choice([350, 500, 750, 1200, 1800, 2500, 3200, 4500, 6000, 8500]) * rng.uniform(0.85, 1.18))
        b.add_tx(src.account_id, dst.account_id, amt, _rand_ts(rng, SIM_START, SIM_END), rng.choice(["UPI", "UPI", "UPI", "IMPS", "NEFT"]), "Personal payment")

    for i in range(0, 40, 2):
        p1, p2 = all_personal[i], all_personal[i + 1]
        base_amt = _rupees_to_paise(rng.randint(3500, 15000))
        b.add_tx(p1.account_id, p2.account_id, base_amt, SIM_START + timedelta(days=1, hours=4, minutes=i), "NEFT", "Monthly transfer")
        b.add_tx(p1.account_id, p2.account_id, base_amt, SIM_START + timedelta(days=5, hours=4, minutes=i), "NEFT", "Recurring transfer")

    accounts, transactions, gt = b.finalize_canonical()

    return GeneratedScenario(
        scenario_id=sid,
        name="Demo Scenario — Cross-Bank Mule Ring",
        description=(
            "Four fictional banks over 7 simulated days with opaque account IDs, a ₹50,000 cross-bank "
            "pass-through chain, fan-in/out hub, 3-bank closed loop, high-volume retail merchant, and flash-sale stress case."
        ),
        seed=seed,
        schema_version=SCHEMA_VERSION,
        is_evaluation=False,
        is_benchmark=False,
        is_blind_challenge=False,
        start_time=_iso(SIM_START),
        end_time=_iso(SIM_END),
        default_at=_iso(DEMO_DEFAULT_AT),
        accounts=accounts,
        transactions=transactions,
        ground_truth=gt,
        hero_account_id=m_ind_1.account_id,
        hero_merchant_id=hero_merch.account_id,
        hero_flash_merchant_id=flash_merch.account_id,
        hero_tx_id="TX-HERO-50000",
        hero_tx_at=_iso(HERO_TX_AT),
        hero_scope_demo="INDUS",
    )


def generate_procedural_scenario(
    scenario_id: str,
    name: str,
    description: str,
    seed: int,
    n_personal: int = 210,
    n_merchants: int = 18,
    n_chains: int = 4,
    n_fan_clusters: int = 3,
    n_loops: int = 3,
    n_low_signal_pairs: int = 3,
    n_hard_merchants: int = 3,
    bg_tx_count: int = 1000,
    is_evaluation: bool = True,
    is_benchmark: bool = False,
) -> GeneratedScenario:
    """Independent procedural generator with opaque role-free account IDs."""
    b = _ScenarioBuilder(scenario_id, seed)
    rng = b.rng

    hubs = [
        b.add_account(bid, "settlement_hub", f"{BANK_MAP[bid].short_name} Settlement Hub", rng.randint(1000, 1800), "Settlement Clearing", pattern_id="settlement_hub")
        for bid in BANK_IDS
    ]
    personal = [
        b.add_account(BANK_IDS[i % 4], "personal", _rand_name(rng), rng.randint(60, 1200), "Retail Personal", pattern_id="normal")
        for i in range(n_personal)
    ]
    merchants = [
        b.add_account(BANK_IDS[i % 4], "merchant", f"{MERCHANT_NAMES[i % len(MERCHANT_NAMES)][0]} #{i + 1}", rng.randint(420, 1500), MERCHANT_NAMES[i % len(MERCHANT_NAMES)][1], pattern_id="legit_merchant")
        for i in range(n_merchants)
    ]
    hard_merchants = [
        b.add_account(BANK_IDS[(i + 1) % 4], "merchant", f"{NEUTRAL_ENTITY_NAMES[i % len(NEUTRAL_ENTITY_NAMES)]} #{i + 1}", rng.randint(140, 380), "Flash Sale Retail", pattern_id="hard_legit_flash_sale")
        for i in range(n_hard_merchants)
    ]

    # Planted pass-through chains
    for c in range(n_chains):
        chain_len = rng.choice([3, 4])
        banks_order = BANK_IDS.copy()
        rng.shuffle(banks_order)
        start_t = SIM_START + timedelta(days=rng.randint(1, 3), hours=rng.randint(2, 16))
        chain_nodes = [
            b.add_account(banks_order[h % 4], "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(10, 95) if rng.random() < 0.78 else rng.randint(150, 420), "Personal Current", True, f"chain_{c + 1}", start_t)
            for h in range(chain_len)
        ]
        for ep in range(rng.randint(2, 3)):
            t = start_t + timedelta(days=ep, hours=rng.randint(0, 6))
            amt = _rupees_to_paise(rng.randint(18000, 62000))
            b.add_tx(rng.choice(personal).account_id, chain_nodes[0].account_id, amt, t, "IMPS", "Payment")
            for h in range(chain_len - 1):
                t += timedelta(minutes=rng.randint(15, 110))
                amt = int(amt * rng.uniform(0.92, 0.985))
                b.add_tx(chain_nodes[h].account_id, chain_nodes[h + 1].account_id, amt, t, rng.choice(["IMPS", "UPI"]), "Onward")
            if ep == 1 and rng.random() < 0.7:
                t += timedelta(minutes=rng.randint(25, 90))
                b.add_tx(chain_nodes[-1].account_id, chain_nodes[0].account_id, int(amt * rng.uniform(0.85, 0.96)), t, "IMPS", "Settle")

    # Planted fan-in/out clusters
    for f in range(n_fan_clusters):
        hub_bank = BANK_IDS[f % 4]
        start_t = SIM_START + timedelta(days=rng.randint(1, 3), hours=rng.randint(3, 14))
        hub_acc = b.add_account(hub_bank, "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(12, 85), "Personal Current", True, f"fan_{f + 1}", start_t)
        n_outs = rng.randint(3, 4)
        outs = [
            b.add_account(BANK_IDS[(f + j + 1) % 4], "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(12, 120), "Personal Savings", True, f"fan_{f + 1}", start_t)
            for j in range(n_outs)
        ]
        feeders = rng.sample(personal, rng.randint(4, 6))
        for ep in range(2):
            t_base = start_t + timedelta(days=ep * 2)
            total_in = 0
            for idx, fd in enumerate(feeders):
                a = _rupees_to_paise(rng.randint(11000, 26000))
                total_in += a
                b.add_tx(fd.account_id, hub_acc.account_id, a, t_base + timedelta(minutes=idx * rng.randint(10, 22)), "UPI", "Inbound")
            out_t = t_base + timedelta(minutes=len(feeders) * 18 + rng.randint(15, 45))
            w = [rng.uniform(0.7, 1.3) for _ in outs]
            ws = sum(w)
            for idx, o_acc in enumerate(outs):
                b.add_tx(hub_acc.account_id, o_acc.account_id, int(total_in * 0.94 * (w[idx] / ws)), out_t + timedelta(minutes=idx * 12), "IMPS", "Split payout")

    # Closed loops
    for lp in range(n_loops):
        start_t = SIM_START + timedelta(days=rng.randint(1, 3), hours=rng.randint(1, 14))
        size = rng.choice([3, 4])
        lnodes = [
            b.add_account(BANK_IDS[(lp + j) % 4], "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(18, 130), "Personal Current", True, f"loop_{lp + 1}", start_t)
            for j in range(size)
        ]
        for r in range(rng.randint(2, 3)):
            t = start_t + timedelta(days=r, minutes=rng.randint(0, 120))
            amt = _rupees_to_paise(rng.randint(16000, 38000))
            for j in range(size):
                b.add_tx(lnodes[j].account_id, lnodes[(j + 1) % size].account_id, amt, t, "IMPS", "Loop transfer")
                amt = int(amt * rng.uniform(0.93, 0.985))
                t += timedelta(minutes=rng.randint(22, 70))

    # Low-signal stealth mule pairs
    for ls in range(n_low_signal_pairs):
        start_t = SIM_START + timedelta(days=1, hours=rng.randint(0, 18))
        a1 = b.add_account(BANK_IDS[ls % 4], "personal", _rand_name(rng), rng.randint(210, 620), "Retail Personal", True, f"low_signal_{ls + 1}", start_t)
        a2 = b.add_account(BANK_IDS[(ls + 1) % 4], "personal", _rand_name(rng), rng.randint(240, 720), "Retail Personal", True, f"low_signal_{ls + 1}", start_t)
        for k in range(2):
            t = start_t + timedelta(days=k * 2 + 1)
            amt = _rupees_to_paise(rng.randint(6000, 14000))
            b.add_tx(rng.choice(personal).account_id, a1.account_id, amt, t, "UPI", "Transfer")
            b.add_tx(a1.account_id, a2.account_id, int(amt * rng.uniform(0.55, 0.80)), t + timedelta(hours=rng.randint(24, 44)), "UPI", "Transfer")

    # Regular merchants
    m_daily_lo, m_daily_hi = (3, 6) if is_benchmark else (4, 10)
    for merch in merchants:
        hub = hubs[BANK_IDS.index(merch.bank_id)]
        buyers = rng.sample(personal, min(len(personal), 24))
        for day in range(7):
            ds = SIM_START + timedelta(days=day)
            daily_sum = 0
            for _ in range(rng.randint(m_daily_lo, m_daily_hi)):
                amt = _rupees_to_paise(rng.randint(250, 3400))
                daily_sum += amt
                b.add_tx(rng.choice(buyers).account_id, merch.account_id, amt, ds + timedelta(hours=rng.randint(3, 16), minutes=rng.randint(0, 59)), "UPI", "Purchase")
            if daily_sum > 0:
                b.add_tx(merch.account_id, hub.account_id, int(daily_sum * rng.uniform(0.89, 0.96)), ds + timedelta(hours=18, minutes=rng.randint(10, 50)), "NEFT", "Settlement")

    # Hard legitimate merchants
    for hmerch in hard_merchants:
        hub = hubs[BANK_IDS.index(hmerch.bank_id)]
        buyers = rng.sample(personal, min(len(personal), 22))
        burst_day = rng.randint(3, 5)
        for day in range(7):
            ds = SIM_START + timedelta(days=day)
            n_tx = rng.randint(9, 14) if day == burst_day else rng.randint(1, 3)
            daily_sum = 0
            for _ in range(n_tx):
                amt = _rupees_to_paise(rng.randint(900, 4800))
                daily_sum += amt
                b.add_tx(rng.choice(buyers).account_id, hmerch.account_id, amt, ds + timedelta(hours=rng.randint(5, 13), minutes=rng.randint(0, 59)), "UPI", "Sale checkout")
            if daily_sum > 0:
                b.add_tx(hmerch.account_id, hub.account_id, int(daily_sum * rng.uniform(0.86, 0.95)), ds + timedelta(hours=15 if day == burst_day else 19, minutes=rng.randint(0, 45)), "IMPS" if day == burst_day else "NEFT", "Supplier payout")

    # Hard legitimate personal accounts (one-off deposit pass-through)
    for idx in range(min(4, max(1, n_personal // 60))):
        p_mid, p_src, p_dst = personal[idx], personal[-1 - idx], personal[-10 - idx]
        t = SIM_START + timedelta(days=rng.randint(2, 5), hours=8)
        amt = _rupees_to_paise(rng.randint(22000, 45000))
        b.add_tx(p_src.account_id, p_mid.account_id, amt, t, "IMPS", "Family support")
        b.add_tx(p_mid.account_id, p_dst.account_id, int(amt * 0.90), t + timedelta(minutes=rng.randint(60, 180)), "IMPS", "Rent advance")

    # Background normal P2P traffic
    for _ in range(bg_tx_count):
        s = rng.choice(personal)
        d = rng.choice(personal)
        if s.account_id == d.account_id:
            continue
        amt = _rupees_to_paise(rng.choice([300, 500, 850, 1200, 1750, 2400, 3500, 5000, 7500]) * rng.uniform(0.8, 1.2))
        b.add_tx(s.account_id, d.account_id, amt, _rand_ts(rng, SIM_START, SIM_END), rng.choice(["UPI", "UPI", "IMPS", "NEFT"]), "Personal")

    accounts, transactions, gt = b.finalize_canonical()
    return GeneratedScenario(
        scenario_id=scenario_id,
        name=name,
        description=description,
        seed=seed,
        schema_version=SCHEMA_VERSION,
        is_evaluation=is_evaluation,
        is_benchmark=is_benchmark,
        is_blind_challenge=False,
        start_time=_iso(SIM_START),
        end_time=_iso(SIM_END),
        default_at=_iso(SIM_END),
        accounts=accounts,
        transactions=transactions,
        ground_truth=gt,
    )


def generate_challenge_blind() -> GeneratedScenario:
    """Novelty C — Independent Blind Merchant Challenge cohort (seed 314159).

    Constructed with genuinely harder overlapping distributions:
      - New legitimate businesses (35-95 days old) with sparse prior history
      - Flash-sale bursts with rapid same-day IMPS supplier settlements (60-150 min dwell)
      - Concentrated wholesale B2B merchants (only 4-7 buyers, ₹6k-₹18k tickets)
      - Planted mules with mixed older tenure (250-650 days) and realistic timing jitter
    """
    sid = "challenge_blind"
    seed = 314159
    b = _ScenarioBuilder(sid, seed)
    rng = b.rng

    hubs = [
        b.add_account(bid, "settlement_hub", f"{BANK_MAP[bid].short_name} Clearing Hub", rng.randint(1000, 1600), "Clearing", pattern_id="settlement_hub")
        for bid in BANK_IDS
    ]
    personal = [
        b.add_account(BANK_IDS[i % 4], "personal", _rand_name(rng), rng.randint(80, 1100), "Personal", pattern_id="normal")
        for i in range(180)
    ]

    # Diverse legitimate merchants (regular, new sparse, rapid-settle flash sale, concentrated B2B wholesale)
    legit_regular = [
        b.add_account(BANK_IDS[i % 4], "merchant", f"{NEUTRAL_ENTITY_NAMES[i]}", rng.randint(500, 1200), "Retail", pattern_id="legit_regular")
        for i in range(10)
    ]
    legit_sparse_new = [
        b.add_account(BANK_IDS[i % 4], "merchant", f"{NEUTRAL_ENTITY_NAMES[10 + i]}", rng.randint(35, 95), "New Business", pattern_id="hard_legit_new_sparse")
        for i in range(4)
    ]
    legit_rapid_settle = [
        b.add_account(BANK_IDS[(i + 1) % 4], "merchant", f"{NEUTRAL_ENTITY_NAMES[14 + i]}", rng.randint(120, 420), "Flash Retail", pattern_id="hard_legit_rapid_settle")
        for i in range(4)
    ]
    legit_wholesale = [
        b.add_account(BANK_IDS[(i + 2) % 4], "merchant", f"{NEUTRAL_ENTITY_NAMES[18 - i]}", rng.randint(240, 900), "Wholesale B2B", pattern_id="hard_legit_wholesale")
        for i in range(4)
    ]

    # Regular retail
    for merch in legit_regular:
        hub = hubs[BANK_IDS.index(merch.bank_id)]
        buyers = rng.sample(personal, 24)
        for day in range(7):
            ds = SIM_START + timedelta(days=day)
            daily_sum = 0
            for _ in range(rng.randint(5, 9)):
                amt = _rupees_to_paise(rng.randint(350, 3200))
                daily_sum += amt
                b.add_tx(rng.choice(buyers).account_id, merch.account_id, amt, ds + timedelta(hours=rng.randint(4, 15), minutes=rng.randint(0, 59)), "UPI", "Order")
            b.add_tx(merch.account_id, hub.account_id, int(daily_sum * 0.93), ds + timedelta(hours=18, minutes=30), "NEFT", "Batch settlement")

    # Hard new sparse merchants (young tenure, sudden launch day spike)
    for merch in legit_sparse_new:
        hub = hubs[BANK_IDS.index(merch.bank_id)]
        buyers = rng.sample(personal, 16)
        for day in range(4, 7):
            ds = SIM_START + timedelta(days=day)
            daily_sum = 0
            for _ in range(rng.randint(6, 10)):
                amt = _rupees_to_paise(rng.randint(800, 4200))
                daily_sum += amt
                b.add_tx(rng.choice(buyers).account_id, merch.account_id, amt, ds + timedelta(hours=rng.randint(6, 13), minutes=rng.randint(0, 59)), "UPI", "Launch sale")
            b.add_tx(merch.account_id, hub.account_id, int(daily_sum * 0.91), ds + timedelta(hours=17, minutes=20), "IMPS", "Merchant settle")

    # Hard rapid-settlement flash-sale merchants (fast IMPS supplier payout 65-140m after sale!)
    for merch in legit_rapid_settle:
        hub = hubs[BANK_IDS.index(merch.bank_id)]
        buyers = rng.sample(personal, 14)
        for day in (2, 4, 5):
            ds = SIM_START + timedelta(days=day, hours=7)
            daily_sum = 0
            last_t = ds
            for idx in range(rng.randint(5, 8)):
                amt = _rupees_to_paise(rng.randint(1500, 5800))
                daily_sum += amt
                last_t = ds + timedelta(minutes=idx * 22)
                b.add_tx(rng.choice(buyers).account_id, merch.account_id, amt, last_t, "UPI", "Checkout")
            b.add_tx(merch.account_id, hub.account_id, int(daily_sum * 0.92), last_t + timedelta(minutes=rng.randint(65, 135)), "IMPS", "Rapid vendor payout")

    # Hard concentrated B2B wholesale (few buyers, high ticket ₹6k–₹18k — overlaps strongly with mule hubs!)
    for merch in legit_wholesale:
        hub = hubs[BANK_IDS.index(merch.bank_id)]
        suppliers = rng.sample(personal, rng.randint(4, 6))
        for day in (1, 3, 5):
            ds = SIM_START + timedelta(days=day, hours=8)
            daily_sum = 0
            for idx, sup in enumerate(suppliers):
                amt = _rupees_to_paise(rng.randint(6500, 17500))
                daily_sum += amt
                b.add_tx(sup.account_id, merch.account_id, amt, ds + timedelta(minutes=idx * 35), "IMPS", "Wholesale invoice")
            b.add_tx(merch.account_id, hub.account_id, int(daily_sum * 0.94), ds + timedelta(hours=3, minutes=15), "NEFT", "Supplier clear")

    # Planted suspicious patterns (including aged compromised accounts & mixed dwell jitter)
    for c in range(4):
        banks_order = BANK_IDS.copy()
        rng.shuffle(banks_order)
        start_t = SIM_START + timedelta(days=rng.randint(1, 2), hours=rng.randint(4, 12))
        nodes = [
            b.add_account(banks_order[h % 4], "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(250, 680) if h == 0 else rng.randint(18, 120), "Current", True, f"blind_chain_{c + 1}", start_t)
            for h in range(4)
        ]
        for ep in range(3):
            t = start_t + timedelta(days=ep, hours=rng.randint(0, 5))
            amt = _rupees_to_paise(rng.randint(20000, 55000))
            b.add_tx(rng.choice(personal).account_id, nodes[0].account_id, amt, t, "IMPS", "Settlement ref")
            for h in range(3):
                t += timedelta(minutes=rng.randint(18, 125))
                amt = int(amt * rng.uniform(0.90, 0.98))
                b.add_tx(nodes[h].account_id, nodes[h + 1].account_id, amt, t, rng.choice(["IMPS", "UPI"]), "Onward")
            if ep == 2:
                b.add_tx(nodes[3].account_id, nodes[0].account_id, int(amt * 0.92), t + timedelta(minutes=45), "IMPS", "Return")

    # Merchant-like planted mule accounts (many small inflows, rapid cross-bank split exits!)
    for m_idx in range(3):
        start_t = SIM_START + timedelta(days=2, hours=m_idx * 3)
        hub_m = b.add_account(BANK_IDS[m_idx % 4], "merchant", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(180, 520), "Online Store", True, f"blind_merchant_mule_{m_idx + 1}", start_t)
        exits = [
            b.add_account(BANK_IDS[(m_idx + 1) % 4], "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(14, 65), "Personal", True, f"blind_merchant_mule_{m_idx + 1}", start_t),
            b.add_account(BANK_IDS[(m_idx + 2) % 4], "personal", rng.choice(NEUTRAL_ENTITY_NAMES), rng.randint(14, 65), "Personal", True, f"blind_merchant_mule_{m_idx + 1}", start_t),
        ]
        feeders = rng.sample(personal, 10)
        for ep in range(2):
            tb = start_t + timedelta(days=ep * 2, hours=5)
            tot = 0
            for idx, fd in enumerate(feeders):
                amt = _rupees_to_paise(rng.randint(2500, 6200))
                tot += amt
                b.add_tx(fd.account_id, hub_m.account_id, amt, tb + timedelta(minutes=idx * 12), "UPI", "Order")
            # Rapid split exit to personal accounts across banks (NOT batched daily clearing!)
            b.add_tx(hub_m.account_id, exits[0].account_id, int(tot * 0.48), tb + timedelta(minutes=130), "IMPS", "Transfer")
            b.add_tx(hub_m.account_id, exits[1].account_id, int(tot * 0.47), tb + timedelta(minutes=142), "IMPS", "Transfer")
            b.add_tx(exits[0].account_id, exits[1].account_id, int(tot * 0.35), tb + timedelta(minutes=185), "IMPS", "Bounce")
            b.add_tx(exits[1].account_id, hub_m.account_id, int(tot * 0.31), tb + timedelta(minutes=215), "IMPS", "Loop")

    # Background P2P
    for _ in range(880):
        s, d = rng.choice(personal), rng.choice(personal)
        if s.account_id == d.account_id:
            continue
        amt = _rupees_to_paise(rng.choice([300, 500, 900, 1400, 2200, 3400, 4800, 7200]) * rng.uniform(0.82, 1.18))
        b.add_tx(s.account_id, d.account_id, amt, _rand_ts(rng, SIM_START, SIM_END), rng.choice(["UPI", "UPI", "IMPS", "NEFT"]), "Transfer")

    accounts, transactions, gt = b.finalize_canonical()
    return GeneratedScenario(
        scenario_id=sid,
        name="Blind Merchant Challenge Cohort (v2)",
        description=(
            "Independent seed 314159 stress cohort featuring new sparse merchants, rapid-settlement flash sales, "
            "concentrated B2B wholesale vendors, aged compromised mules, and merchant-fronted mule loops."
        ),
        seed=seed,
        schema_version=SCHEMA_VERSION,
        is_evaluation=True,
        is_benchmark=False,
        is_blind_challenge=True,
        start_time=_iso(SIM_START),
        end_time=_iso(SIM_END),
        default_at=_iso(SIM_END),
        accounts=accounts,
        transactions=transactions,
        ground_truth=gt,
        hero_merchant_id=legit_wholesale[0].account_id,
        hero_flash_merchant_id=legit_rapid_settle[0].account_id,
    )


def build_all_scenarios() -> list[GeneratedScenario]:
    return [
        generate_demo_main(),
        generate_procedural_scenario(
            scenario_id="eval_dev",
            name="Development Calibration Set",
            description="Seed 101 calibration scenario used to tune/freeze operational policy and train the experimental Isolation Forest without labels.",
            seed=101,
            n_personal=200,
            n_merchants=18,
            n_chains=4,
            n_fan_clusters=3,
            n_loops=3,
            n_low_signal_pairs=3,
            n_hard_merchants=3,
            bg_tx_count=1000,
            is_evaluation=True,
        ),
        generate_procedural_scenario(
            scenario_id="eval_heldout",
            name="Held-Out Evaluation Set (Seed 2026)",
            description="Independent held-out synthetic scenario with opaque account IDs and overlapping distributions.",
            seed=2026,
            n_personal=220,
            n_merchants=20,
            n_chains=5,
            n_fan_clusters=3,
            n_loops=3,
            n_low_signal_pairs=3,
            n_hard_merchants=4,
            bg_tx_count=1150,
            is_evaluation=True,
        ),
        generate_procedural_scenario(
            scenario_id="eval_heldout_b",
            name="Held-Out Evaluation Set B (Seed 777)",
            description="Second independent held-out seed for multi-seed generalization verification.",
            seed=777,
            n_personal=215,
            n_merchants=19,
            n_chains=4,
            n_fan_clusters=4,
            n_loops=2,
            n_low_signal_pairs=3,
            n_hard_merchants=4,
            bg_tx_count=1100,
            is_evaluation=True,
        ),
        generate_challenge_blind(),
        generate_procedural_scenario(
            scenario_id="benchmark_1k",
            name="Scale Benchmark (~1,005 Accounts / ~10,000 Tx)",
            description="Large synthetic benchmark verifying end-to-end graph construction and scoring latency under 2 seconds.",
            seed=9001,
            n_personal=840,
            n_merchants=65,
            n_chains=10,
            n_fan_clusters=6,
            n_loops=5,
            n_low_signal_pairs=5,
            n_hard_merchants=8,
            bg_tx_count=7250,
            is_evaluation=True,
            is_benchmark=True,
        ),
    ]
