"""Labeled test records for ACCTPROC, laid out byte by byte from ACCTREC_A2.cpy."""
import random
import struct

RECORD_LENGTH = 79


def packed(unscaled, size, sign=None):
    """COMP-3: two digits a byte, sign in the last half byte (C plus, D minus)."""
    if sign is None:
        sign = "D" if unscaled < 0 else "C"
    digits = str(abs(unscaled)).zfill(size * 2 - 1)
    if len(digits) > size * 2 - 1:
        raise ValueError(f"{unscaled} does not fit in {size} packed bytes")
    return bytes.fromhex(digits + sign)


def record(number="D000000001", kind="D", balance=100000, apr=3500, days=0, date="20260801",
           name=b"TEST HOLDER", ytd=12345, tier=b"T1", balance_bytes=None, ytd_bytes=None, detail=None):
    """One 79-byte record. balance is in cents; apr is in hundred-thousandths,
    so 3500 is stored as 0.03500."""
    if isinstance(number, str):
        number = number.encode("ascii")
    if detail is None:
        if kind == "L":
            detail = packed(5000000, 6) + b"360"
        else:
            detail = (ytd_bytes or packed(ytd, 5)) + tier
    out = b"".join([
        number.ljust(10),                       # ACCT-NUMBER         X(10)
        name.ljust(30),                         # ACCT-HOLDER-NAME    X(30)
        kind.encode("ascii"),                   # ACCT-TYPE-CODE      X(01)
        balance_bytes or packed(balance, 6),    # CURR-BAL            S9(9)V99 COMP-3
        packed(apr, 4),                         # APR-RATE            S9(2)V9(5) COMP-3
        struct.pack(">h", days),                  # OVERDRAFT-DAYS      S9(4) COMP
        date.encode("ascii"),                   # LAST-ACTIVITY-DATE  9(08)
        detail.ljust(18),                       # ACCT-DETAIL         X(18)
    ])
    if len(out) != RECORD_LENGTH:
        raise ValueError(f"record is {len(out)} bytes, expected {RECORD_LENGTH}")
    return out


FIRST = record("FIRST00001")
LAST = record("LAST000001")


def cases():
    """(name, what it tests, file bytes). Most put the record under test between
    two ordinary ones, so a program that stops early shows what it lost."""
    def between(rec):
        return FIRST + rec + LAST

    max_balance = 99999999999
    return [
        ("deposit", "An ordinary deposit account", between(record())),
        ("loan", "A loan, which earns no interest", between(record("L000000001", "L", 2500000, 6500))),
        ("overdrawn", "A deposit account below zero", between(record(balance=-15025))),
        ("half-cent-up", "Interest of exactly half a cent", between(record(balance=50, apr=12000))),
        ("half-cent-down", "Interest of exactly minus half a cent", between(record(balance=-50, apr=12000))),
        ("rate-order", "A cent changes if the monthly rate is not rounded first",
         between(record(balance=20057, apr=3500))),
        ("zero", "A zero balance", between(record(balance=0))),
        ("negative-zero", "Zero stored with a minus sign", between(record(balance_bytes=packed(0, 6, "D")))),
        ("small-negative", "Minus five cents at a zero rate", between(record(balance=-5, apr=0))),
        ("largest-balance", "The largest balance the field holds, at a zero rate",
         between(record(balance=max_balance, apr=0))),
        ("overflow", "Interest pushes the balance past the size of its field",
         between(record(balance=max_balance))),
        ("rate-as-percent", "The same 3.5% rate stored as 3.50000", between(record(apr=350000))),
        ("newline-byte", "Ten overdraft days, stored as the bytes 00 0A, and 0A is a line feed",
         between(record(days=10))),
        ("return-byte", "An overdrawn balance ending in the byte 0D, a carriage return",
         between(record(balance=-15020))),
        ("short-number", "An account number padded with spaces", between(record("D8"))),
        ("accent-in-name", "A byte above 0x7F in the holder name", between(record(name=b"JOS\xc9 TEST"))),
        ("accent-in-number", "A byte above 0x7F in the account number", between(record(b"D00\xe9000009"))),
        ("unknown-type", "A type code the program does not name", between(record("X000000001", "X"))),
        ("ytd-large", "A different year-to-date total, which the program never reads",
         between(record(ytd=999999999))),
        ("ytd-text", "Text in the year-to-date field", between(record(ytd_bytes=b"AAAAA"))),
        ("ytd-spaces", "Spaces in the year-to-date field", between(record(ytd_bytes=b"     "))),
        ("blank-balance", "Spaces in the balance field", between(record(balance_bytes=b"      "))),
        ("cut-off-file", "The last record stops halfway", FIRST + record() + LAST[:40]),
        ("empty-file", "No records at all", b""),
    ]


def random_accounts(count=10000, seed=1):
    """Ordinary deposit and loan records. The seed is fixed, so the bytes never change.

    ACCTPROC never reads the name, overdraft days, date, year-to-date total or tier. They
    vary here so that a translation using one of them to decide something gives itself away.
    They have their own generator, so changing them never changes a balance or a rate."""
    rng, unused = random.Random(seed), random.Random(seed + 1)
    return b"".join(
        record(f"{i:010d}", rng.choice("DL"), rng.randint(-10**8, 10**9), rng.randint(0, 12000),
               name=unused.choice([b"A SMITH", b"B JONES", b"C LEE"]),
               days=unused.choice([0, 0, 0, 5, 30, 95, 120]),
               date=f"{unused.randint(2019, 2026)}{unused.randint(1, 12):02d}{unused.randint(1, 28):02d}",
               ytd=unused.randint(0, 999999),
               tier=unused.choice([b"T1", b"T2", b"T3"]))
        for i in range(count))


def many_accounts(count=100000):
    """One more account than the COBOL's five-digit counter can count."""
    return record() * count


# The fields that hold text: number, name and type, then the date. ACCT-DETAIL is left
# alone. It mixes text with packed digits, and ACCTPROC never reads it.
TEXT_FIELDS = ((0, 41), (53, 61))


def mainframe_format(data):
    """The same records with their text in EBCDIC (code page 037), as a mainframe stores it.
    The packed and binary fields are the same bytes on both."""
    out = bytearray(data)
    for start in range(0, len(data), RECORD_LENGTH):
        for first, end in TEXT_FIELDS:
            text = data[start + first:start + end].decode("ascii")
            out[start + first:start + end] = text.encode("cp037")
    return bytes(out)
