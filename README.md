# Password Strength Checker

Estimates how strong a password *really* is, not just whether it contains a symbol. Runs fully offline.

**Live demo:** https://muhammadmudasir-gif.github.io/password-strength-checker/

Project 3 of an 8-project beginner cybersecurity series.

## Why not just "8 characters + symbol"?

`Password1!` passes most sign-up forms and is cracked instantly. This tool scores what attackers actually try:

| It detects | Example |
|---|---|
| Common passwords, including decorated ones | `Password1!`, `P@ssw0rd` |
| Leet-speak words | `Tr0ub4dor&3`, `Sup3rm4n!` |
| Keyboard walks | `qwertyuiop`, `zaq12wsx` |
| Sequences and repeats | `abcd1234`, `aaaaaaaa` |
| Word + year / predictable ending | `Summer2024!`, `Mudasir@2004` |
| Dictionary words inside longer passwords | `B1ueSk7!Tiger` |
| Short length | anything under 8 characters is capped |

It reports a 0-100 score, a label (Very weak to Very strong), effective entropy in bits, an offline crack-time estimate, the specific problems found, and tips.

## Run it

Python 3.8+, standard library only.

```bash
python pwcheck.py                      # hidden prompt (recommended)
python pwcheck.py --password 'Tr0ub4dor&3' --json
```

Avoid `--password` for real passwords: it ends up in your shell history.

## Test it

```bash
python -m unittest discover -s tests -v
```

24 tests cover must-be-weak passwords, must-be-strong passwords, edge cases (empty, unicode, 20,000-character input), determinism across Python hash seeds, and the CLI. The browser demo has its own UI tests, including a **parity test against 629 golden cases** generated from the Python reference, so the web version cannot drift from the CLI.

## Bugs found by testing (and fixed)

Worth being honest about, since the point of this project is rigor:

- **Crash:** `2 ** bits` overflowed on very long passwords. Now bounded and overflow-safe.
- **False positive:** a "leet word" detector flagged truly random passwords as words. Replaced the vowel-ratio guess with a real dictionary lookup.
- **Overrating:** short random passwords and `word+year` patterns scored too high. Added length caps and structure-aware penalties.
- **Off-by-one:** the short-password cap landed exactly on a label boundary.
- **Non-determinism:** substring matching over a Python `set` gave different messages between runs. Now sorted.
- **Port mismatch:** Python's banker's rounding vs JavaScript's `Math.round` made the web score differ by 1 on 29 inputs. Both now round half up.

## Limits

- The word list is small (~150 words). A real attacker's dictionary has millions, so treat "Strong" as "no obvious weakness found", not a guarantee.
- Crack time assumes 10 billion guesses/second against a fast hash. A slow hash (bcrypt, Argon2) makes real cracking far slower.
- Best practice is not a clever rule: use a **password manager** with long, unique, random passwords, and turn on MFA.

## Author

Mudasir, BS Computer Science, IIUI. [Portfolio](https://muhammadmudasir-gif.github.io/)
