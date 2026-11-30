#!/usr/bin/env python3
"""Password Strength Checker.

Estimates real strength (not just "has a symbol") by penalising common
passwords, keyboard walks, sequences, repeats, years and leet-speak tricks.
Runs entirely offline; the password never leaves your machine.

Usage:
    python pwcheck.py                 # prompts securely (hidden input)
    python pwcheck.py --password 'Tr0ub4dor&3'   (visible in shell history!)
"""
import argparse
import getpass
import json
import math
import re
import sys

COMMON = {
    "password", "123456", "123456789", "12345678", "12345", "1234567", "qwerty", "abc123",
    "password1", "111111", "iloveyou", "admin", "welcome", "monkey", "login", "letmein",
    "dragon", "football", "baseball", "master", "sunshine", "princess", "shadow", "superman",
    "qwerty123", "1q2w3e4r", "passw0rd", "trustno1", "000000", "123123", "654321", "666666",
    "hello", "freedom", "whatever", "qazwsx", "michael", "charlie", "jesus", "ninja",
    "mustang", "696969", "starwars", "123321", "batman", "zaq12wsx", "pakistan", "islamabad",
    "allah", "muhammad", "ahmed", "ali123", "lahore", "karachi", "changeme", "default",
    "secret", "access", "love", "test", "guest", "root", "toor", "pass", "student", "iiui",
}
WORDS = set("""
troubador troubadour trouble tiger dragon monkey shadow summer winter spring autumn sunshine princess
football baseball soccer cricket hockey master super superman batman spiderman ironman hello welcome
freedom whatever internet computer security student teacher doctor engineer london paris karachi lahore
islamabad pakistan india america friend family mother father sister brother love lover hate happy
angel devil heaven hell secret private access login admin user guest root pass password passw0rd
house garden flower purple orange yellow green black white silver golden diamond rocket thunder
lightning ninja pirate wizard knight warrior hunter killer gamer player winner champion legend
coffee chocolate cookie banana apple cherry lemon pepper pizza burger monday friday sunday
elephant horse battery staple correct purple
""".split())
KEY_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm", "1234567890"]
LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i", "8": "b"})
YEAR_RE = re.compile(r"(19[5-9]\d|20[0-4]\d)")
GUESSES_PER_SEC = 1e10  # offline GPU attack on a fast hash


def pool_size(pw):
    size = 0
    if re.search(r"[a-z]", pw): size += 26
    if re.search(r"[A-Z]", pw): size += 26
    if re.search(r"\d", pw): size += 10
    if re.search(r"[^A-Za-z0-9]", pw): size += 33
    return size


def has_sequence(pw, n=4):
    low = pw.lower()
    for i in range(len(low) - n + 1):
        chunk = low[i:i + n]
        if not chunk.isalnum():
            continue
        steps = [ord(chunk[j + 1]) - ord(chunk[j]) for j in range(n - 1)]
        if all(s == 1 for s in steps) or all(s == -1 for s in steps):
            return chunk
    return None


def keyboard_walk(pw, n=4):
    low = pw.lower()
    for row in KEY_ROWS:
        for r in (row, row[::-1]):
            for i in range(len(r) - n + 1):
                if r[i:i + n] in low:
                    return r[i:i + n]
    return None


def repeats(pw):
    m = re.search(r"(.)\1{2,}", pw)
    if m:
        return m.group(0)
    m = re.search(r"(.{2,4})\1+", pw)
    return m.group(0) if m else None


def normalise(pw):
    return pw.lower().translate(LEET)


def common_hit(pw):
    low = pw.lower()
    norm = normalise(pw)
    stripped = re.sub(r"[^a-z]", "", norm)
    for cand in (low, norm, re.sub(r"\d+$", "", low), re.sub(r"\d+$", "", norm), stripped):
        if cand in COMMON:
            return cand
    for w in sorted(COMMON, key=lambda x: (-len(x), x)):
        if len(w) >= 5 and (w in low or w in norm):
            return w
    return None


def format_time(seconds):
    if seconds == float("inf"): return "millennia+"
    if seconds < 1: return "instantly"
    units = [("seconds", 60), ("minutes", 60), ("hours", 24), ("days", 365), ("years", 100),
             ("centuries", 10)]
    val = seconds
    for name, div in units:
        if val < div:
            n = int(val)
            return f"{max(n, 1)} {name}" if n != 1 else f"1 {name[:-1]}"
        val /= div
    return "millennia+"


def sequence_chars(pw, n=3):
    """Count characters that sit inside ascending/descending runs of length >= n."""
    low = pw.lower()
    covered = set()
    i = 0
    while i < len(low) - n + 1:
        j = i
        for d in (1, -1):
            k = i
            while k + 1 < len(low) and low[k].isalnum() and low[k + 1].isalnum() and ord(low[k + 1]) - ord(low[k]) == d:
                k += 1
            if k - i + 1 >= n:
                covered.update(range(i, k + 1))
                j = max(j, k)
        i = max(i + 1, j)
    return len(covered)


def leet_word(pw):
    """Detect a dictionary word hidden by common substitutions (Tr0ub4dor -> troubador).
    Returns the word found, or None. Requires an actual substitution AND a known word,
    so random strings of letters/symbols are not misclassified."""
    low = pw.lower()
    un = low.translate(LEET)
    if un == low:
        return None  # no substitutions used, not a leet disguise
    letters = re.sub(r"[^a-z]", "", un)
    best = None
    for w in sorted(WORDS):
        if len(w) >= 5 and w in letters and (best is None or len(w) > len(best)):
            best = w
    # the word must cover a meaningful part of the password, or it's coincidence
    if best and len(best) >= 0.5 * len(re.sub(r"[^A-Za-z0-9@$!]", "", pw)):
        return best
    return None


def predictable_split(pw):
    """If the password is a word (letters) plus a predictable tail (digits/symbols/year),
    return (word, tail). Attackers try these 'word + decoration' forms first."""
    m = re.match(r"^([A-Za-z]{3,})([^A-Za-z]{1,6})$", pw)
    if m:
        return m.group(1), m.group(2)
    return None


def check(pw):
    """Return dict(score 0-100, label, entropy_bits, crack_time, issues, tips)."""
    if not isinstance(pw, str):
        raise TypeError("password must be a string")
    if pw == "":
        return {"score": 0, "label": "Empty", "entropy_bits": 0.0, "crack_time": "instantly",
                "issues": ["No password entered"], "tips": ["Enter a password to check"], "length": 0}
    issues, tips = [], []
    pw_full_len = len(pw)
    if len(pw) > 256:
        pw = pw[:256]  # bound work; anything this long is far past 'strong' anyway
    pool = pool_size(pw)
    naive = len(pw) * math.log2(pool) if pool else 0.0
    effective = naive

    hit = common_hit(pw)
    if hit:
        issues.append(f"Based on a very common password ('{hit}')")
        effective = min(effective, 12.0)

    seq = has_sequence(pw)
    seq_chars = sequence_chars(pw)
    if seq or seq_chars:
        issues.append(f"Contains a sequence ('{seq or 'run of consecutive characters'}')")
        # characters inside a run are nearly free to guess
        effective -= seq_chars * math.log2(max(pool, 2)) * 0.85

    walk = keyboard_walk(pw)
    if walk:
        issues.append(f"Contains a keyboard pattern ('{walk}')")
        effective -= len(walk) * math.log2(max(pool, 2)) * 0.85

    rep = repeats(pw)
    if rep:
        issues.append(f"Contains repeated characters ('{rep}')")
        effective -= (len(rep) - 1) * math.log2(max(pool, 2)) * 0.9

    if YEAR_RE.search(pw):
        issues.append("Contains a year, which attackers try first")
        effective -= 4 * math.log2(10) - 6.0  # a year is only ~6 bits of real choice

    split = predictable_split(pw)
    if split and not hit:
        word, tail = split
        issues.append(f"Looks like a word ('{word}') plus a predictable ending ('{tail}')")
        # Dictionary word ~ 16 bits; short tail ~ 3.3 bits per digit, ~5 per symbol
        tail_bits = sum(3.3 if c.isdigit() else 5.0 for c in tail)
        effective = min(effective, 16.0 + tail_bits + 4.0)  # +4 for capitalisation choice

    lw = leet_word(pw)
    if lw and not hit:
        issues.append(f"Looks like the word '{lw}' with common letter substitutions")
        # a dictionary word is ~17 bits; each substitution adds ~1 bit; plus a few for the tail
        tail = re.sub(r"[A-Za-z0-9@$!]", "", pw) + "".join(re.findall(r"\d+$", pw))
        subs = sum(1 for a, b in zip(pw.lower(), pw.lower().translate(LEET)) if a != b)
        effective = min(effective, 17.0 + subs * 1.5 + len(tail) * 4.0)

    embedded = sorted({w for w in WORDS if len(w) >= 4 and w in re.sub(r"[^a-z]", "", normalise(pw))}, key=lambda x: (-len(x), x))
    if embedded and not hit and not lw:
        issues.append(f"Contains a dictionary word ('{embedded[0]}')")
        effective -= 12.0
        if len(pw) < 16:
            effective = min(effective, 60.0)

    if len(set(pw)) <= max(2, len(pw) // 3):
        issues.append("Very few unique characters")
        effective -= 10

    effective = max(effective, 0.0)
    if len(pw) < 8:
        issues.append(f"Too short ({len(pw)} characters)")
        effective = min(effective, 20.0)
    elif len(pw) < 10:
        effective = min(effective, 45.0)   # 8-9 chars: at best 'Fair' (days to crack offline)
    elif len(pw) < 12:
        effective = min(effective, 58.0)   # 10-11 chars: at best 'Fair/Strong' boundary

    score = int(math.floor(min(effective / 80.0, 1.0) * 100 + 0.5))
    if hit:
        score = min(score, 15)
    if len(pw) < 8:
        score = min(score, 19)

    if score < 20: label = "Very weak"
    elif score < 40: label = "Weak"
    elif score < 60: label = "Fair"
    elif score < 80: label = "Strong"
    else: label = "Very strong"

    if len(pw) < 14: tips.append("Use 14+ characters; length matters more than symbols")
    if not re.search(r"[A-Z]", pw) or not re.search(r"[a-z]", pw): tips.append("Mix upper and lower case")
    if not re.search(r"\d", pw): tips.append("Add numbers")
    if not re.search(r"[^A-Za-z0-9]", pw): tips.append("Add a symbol")
    if hit or seq or walk or split: tips.append("Avoid words, names, sequences and keyboard patterns")
    tips.append("Best: a passphrase of 4+ random words, unique per site, in a password manager")
    seconds = float("inf") if effective > 200 else (2 ** effective) / GUESSES_PER_SEC / 2
    return {"score": score, "label": label, "entropy_bits": math.floor(effective * 10 + 0.5) / 10,
            "crack_time": format_time(seconds), "issues": issues, "tips": tips, "length": pw_full_len}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check password strength offline.")
    ap.add_argument("--password", help="Password to check (visible in shell history; prefer the prompt)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    pw = args.password if args.password is not None else getpass.getpass("Password (hidden): ")
    r = check(pw)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        bar = "#" * (r["score"] // 5) + "-" * (20 - r["score"] // 5)
        print(f"Strength : {r['label']}  [{bar}] {r['score']}/100")
        print(f"Entropy  : ~{r['entropy_bits']} bits (after penalties)")
        print(f"Crack est: {r['crack_time']} (offline fast-hash attack)")
        if r["issues"]:
            print("Issues:")
            for i in r["issues"]: print("  -", i)
        print("Tips:")
        for t in r["tips"]: print("  -", t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
