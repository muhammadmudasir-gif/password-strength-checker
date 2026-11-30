// Browser port of pwcheck.py. Data tables are generated from the Python source so they stay identical.
(function (root) {
  const COMMON = new Set(["000000", "111111", "123123", "123321", "12345", "123456", "1234567", "12345678", "123456789", "1q2w3e4r", "654321", "666666", "696969", "abc123", "access", "admin", "ahmed", "ali123", "allah", "baseball", "batman", "changeme", "charlie", "default", "dragon", "football", "freedom", "guest", "hello", "iiui", "iloveyou", "islamabad", "jesus", "karachi", "lahore", "letmein", "login", "love", "master", "michael", "monkey", "muhammad", "mustang", "ninja", "pakistan", "pass", "passw0rd", "password", "password1", "princess", "qazwsx", "qwerty", "qwerty123", "root", "secret", "shadow", "starwars", "student", "sunshine", "superman", "test", "toor", "trustno1", "welcome", "whatever", "zaq12wsx"]);
  const WORDS = ["access", "admin", "america", "angel", "apple", "autumn", "banana", "baseball", "batman", "battery", "black", "brother", "burger", "champion", "cherry", "chocolate", "coffee", "computer", "cookie", "correct", "cricket", "devil", "diamond", "doctor", "dragon", "elephant", "engineer", "family", "father", "flower", "football", "freedom", "friday", "friend", "gamer", "garden", "golden", "green", "guest", "happy", "hate", "heaven", "hell", "hello", "hockey", "horse", "house", "hunter", "india", "internet", "ironman", "islamabad", "karachi", "killer", "knight", "lahore", "legend", "lemon", "lightning", "login", "london", "love", "lover", "master", "monday", "monkey", "mother", "ninja", "orange", "pakistan", "paris", "pass", "passw0rd", "password", "pepper", "pirate", "pizza", "player", "princess", "private", "purple", "rocket", "root", "secret", "security", "shadow", "silver", "sister", "soccer", "spiderman", "spring", "staple", "student", "summer", "sunday", "sunshine", "super", "superman", "teacher", "thunder", "tiger", "troubador", "troubadour", "trouble", "user", "warrior", "welcome", "whatever", "white", "winner", "winter", "wizard", "yellow"];
  const KEY_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm", "1234567890"];
  const LEET = {"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i", "8": "b"};
  const YEAR_RE = /(19[5-9]\d|20[0-4]\d)/;
  const GUESSES_PER_SEC = 1e10;
  const log2 = Math.log2;

  function poolSize(pw) {
    let s = 0;
    if (/[a-z]/.test(pw)) s += 26;
    if (/[A-Z]/.test(pw)) s += 26;
    if (/\d/.test(pw)) s += 10;
    if (/[^A-Za-z0-9]/.test(pw)) s += 33;
    return s;
  }
  const leetify = (s) => s.split("").map((c) => (LEET[c] !== undefined ? LEET[c] : c)).join("");
  const normalise = (pw) => leetify(pw.toLowerCase());

  function hasSequence(pw, n = 4) {
    const low = pw.toLowerCase();
    for (let i = 0; i + n <= low.length; i++) {
      const chunk = low.slice(i, i + n);
      if (!/^[a-z0-9]+$/.test(chunk)) continue;
      const steps = [];
      for (let j = 0; j < n - 1; j++) steps.push(chunk.charCodeAt(j + 1) - chunk.charCodeAt(j));
      if (steps.every((x) => x === 1) || steps.every((x) => x === -1)) return chunk;
    }
    return null;
  }
  function sequenceChars(pw, n = 3) {
    const low = pw.toLowerCase();
    const covered = new Set();
    let i = 0;
    while (i < low.length - n + 1) {
      let j = i;
      for (const d of [1, -1]) {
        let k = i;
        while (k + 1 < low.length && /[a-z0-9]/.test(low[k]) && /[a-z0-9]/.test(low[k + 1]) && low.charCodeAt(k + 1) - low.charCodeAt(k) === d) k++;
        if (k - i + 1 >= n) { for (let x = i; x <= k; x++) covered.add(x); j = Math.max(j, k); }
      }
      i = Math.max(i + 1, j);
    }
    return covered.size;
  }
  function keyboardWalk(pw, n = 4) {
    const low = pw.toLowerCase();
    for (const row of KEY_ROWS) for (const r of [row, row.split("").reverse().join("")])
      for (let i = 0; i + n <= r.length; i++) if (low.includes(r.slice(i, i + n))) return r.slice(i, i + n);
    return null;
  }
  function repeats(pw) {
    let m = pw.match(/(.)\1{2,}/);
    if (m) return m[0];
    m = pw.match(/(.{2,4})\1+/);
    return m ? m[0] : null;
  }
  function commonHit(pw) {
    const low = pw.toLowerCase(), norm = normalise(pw), stripped = norm.replace(/[^a-z]/g, "");
    for (const c of [low, norm, low.replace(/\d+$/, ""), norm.replace(/\d+$/, ""), stripped]) if (COMMON.has(c)) return c;
    for (const w of [...COMMON].sort((a, b) => b.length - a.length || (a < b ? -1 : a > b ? 1 : 0))) if (w.length >= 5 && (low.includes(w) || norm.includes(w))) return w;
    return null;
  }
  function leetWord(pw) {
    const low = pw.toLowerCase(), un = leetify(low);
    if (un === low) return null;
    const letters = un.replace(/[^a-z]/g, "");
    let best = null;
    for (const w of [...WORDS].sort()) if (w.length >= 5 && letters.includes(w) && (best === null || w.length > best.length)) best = w;
    if (best && best.length >= 0.5 * pw.replace(/[^A-Za-z0-9@$!]/g, "").length) return best;
    return null;
  }
  function predictableSplit(pw) {
    const m = pw.match(/^([A-Za-z]{3,})([^A-Za-z]{1,6})$/);
    return m ? [m[1], m[2]] : null;
  }
  function formatTime(sec) {
    if (sec === Infinity) return "millennia+";
    if (sec < 1) return "instantly";
    const units = [["seconds", 60], ["minutes", 60], ["hours", 24], ["days", 365], ["years", 100], ["centuries", 10]];
    let val = sec;
    for (const [name, div] of units) {
      if (val < div) { const n = Math.floor(val); return n !== 1 ? Math.max(n, 1) + " " + name : "1 " + name.slice(0, -1); }
      val /= div;
    }
    return "millennia+";
  }

  function check(pw) {
    if (typeof pw !== "string") throw new TypeError("password must be a string");
    if (pw === "") return { score: 0, label: "Empty", entropy_bits: 0, crack_time: "instantly", issues: ["No password entered"], tips: ["Enter a password to check"], length: 0 };
    const issues = [], tips = [];
    const fullLen = [...pw].length;
    if (pw.length > 256) pw = pw.slice(0, 256);
    const pool = poolSize(pw);
    const naive = pool ? pw.length * log2(pool) : 0;
    let effective = naive;
    const hit = commonHit(pw);
    if (hit) { issues.push("Based on a very common password ('" + hit + "')"); effective = Math.min(effective, 12); }
    const seq = hasSequence(pw), seqChars = sequenceChars(pw);
    if (seq || seqChars) { issues.push("Contains a sequence ('" + (seq || "run of consecutive characters") + "')"); effective -= seqChars * log2(Math.max(pool, 2)) * 0.85; }
    const walk = keyboardWalk(pw);
    if (walk) { issues.push("Contains a keyboard pattern ('" + walk + "')"); effective -= walk.length * log2(Math.max(pool, 2)) * 0.85; }
    const rep = repeats(pw);
    if (rep) { issues.push("Contains repeated characters ('" + rep + "')"); effective -= (rep.length - 1) * log2(Math.max(pool, 2)) * 0.9; }
    if (YEAR_RE.test(pw)) { issues.push("Contains a year, which attackers try first"); effective -= 4 * log2(10) - 6.0; }
    const split = predictableSplit(pw);
    if (split && !hit) {
      issues.push("Looks like a word ('" + split[0] + "') plus a predictable ending ('" + split[1] + "')");
      const tailBits = split[1].split("").reduce((a, c) => a + (/\d/.test(c) ? 3.3 : 5.0), 0);
      effective = Math.min(effective, 16.0 + tailBits + 4.0);
    }
    const lw = leetWord(pw);
    if (lw && !hit) {
      issues.push("Looks like the word '" + lw + "' with common letter substitutions");
      const low = pw.toLowerCase(), un = leetify(low);
      let subs = 0; for (let i = 0; i < low.length; i++) if (low[i] !== un[i]) subs++;
      const tail = pw.replace(/[A-Za-z0-9@$!]/g, "") + ((pw.match(/\d+$/) || [""])[0]);
      effective = Math.min(effective, 17.0 + subs * 1.5 + tail.length * 4.0);
    }
    const lettersOnly = normalise(pw).replace(/[^a-z]/g, "");
    const embedded = WORDS.filter((w) => w.length >= 4 && lettersOnly.includes(w)).sort((a, b) => b.length - a.length || (a < b ? -1 : a > b ? 1 : 0));
    if (embedded.length && !hit && !lw) {
      issues.push("Contains a dictionary word ('" + embedded[0] + "')");
      effective -= 12.0;
      if (pw.length < 16) effective = Math.min(effective, 60.0);
    }
    if (new Set(pw).size <= Math.max(2, Math.floor(pw.length / 3))) { issues.push("Very few unique characters"); effective -= 10; }
    effective = Math.max(effective, 0);
    if (pw.length < 8) { issues.push("Too short (" + pw.length + " characters)"); effective = Math.min(effective, 20); }
    else if (pw.length < 10) effective = Math.min(effective, 45);
    else if (pw.length < 12) effective = Math.min(effective, 58);
    let score = Math.round(Math.min(effective / 80, 1) * 100);
    if (hit) score = Math.min(score, 15);
    if (pw.length < 8) score = Math.min(score, 19);
    const label = score < 20 ? "Very weak" : score < 40 ? "Weak" : score < 60 ? "Fair" : score < 80 ? "Strong" : "Very strong";
    if (pw.length < 14) tips.push("Use 14+ characters; length matters more than symbols");
    if (!/[A-Z]/.test(pw) || !/[a-z]/.test(pw)) tips.push("Mix upper and lower case");
    if (!/\d/.test(pw)) tips.push("Add numbers");
    if (!/[^A-Za-z0-9]/.test(pw)) tips.push("Add a symbol");
    if (hit || seq || walk || split) tips.push("Avoid words, names, sequences and keyboard patterns");
    tips.push("Best: a passphrase of 4+ random words, unique per site, in a password manager");
    const seconds = effective > 200 ? Infinity : Math.pow(2, effective) / GUESSES_PER_SEC / 2;
    return { score, label, entropy_bits: Math.round(effective * 10) / 10, crack_time: formatTime(seconds), issues, tips, length: fullLen };
  }
  root.PwCheck = { check };
})(typeof window !== "undefined" ? window : globalThis);
