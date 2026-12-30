"""Reference-range helpers shared by the web pages and the PDF report."""
import re


def _num(s):
    if s is None:
        return None
    s = str(s).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def age_in_years(age, unit):
    if age is None:
        return None
    return age if (unit or "Years").lower().startswith("y") else 0


def is_child(param, age_years):
    """Adult-only ranges (hormones with age tables) are not applied to patients under 18."""
    keys = param.keys() if hasattr(param, "keys") else param
    return bool("adult_only" in keys and param["adult_only"] and age_years is not None and age_years < 18)


def limits_for(param, gender, age_years=None):
    """Return (low, high) for this patient, using female overrides when present."""
    if is_child(param, age_years):
        return None, None
    low, high = param["ref_low"], param["ref_high"]
    if (gender or "").lower().startswith("f"):
        if param["ref_low_f"] is not None or param["ref_high_f"] is not None:
            low, high = param["ref_low_f"], param["ref_high_f"]
    return low, high


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def compute_flag(value, low, high, normal_value):
    """'' = within range, 'L' = low, 'H' = high, 'A' = abnormal qualitative result."""
    if value is None or str(value).strip() == "":
        return ""
    v = _num(value)
    if v is not None and (low is not None or high is not None):
        if low is not None and v < low:
            return "L"
        if high is not None and v > high:
            return "H"
        return ""
    if normal_value and _norm(value) != _norm(normal_value):
        return "A"
    return ""


def fmt_num(x):
    if x is None:
        return ""
    return f"{x:g}"


def _indian(n):
    """150000 -> 1,50,000 (Indian digit grouping) for whole numbers of 5+ digits."""
    s = str(int(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(([head] if head else []) + groups) + "," + tail


def fmt_limit(x, decimals=None, group=None):
    if x is None:
        return ""
    if group is None:
        group = abs(x) >= 10000
    if group and float(x).is_integer():
        return _indian(x)
    if decimals:
        return f"{x:.{decimals}f}"
    return f"{x:g}"


def _decimals(x):
    t = f"{x:g}"
    return len(t.split(".")[1]) if "." in t else 0


def range_text(low, high, ref_text="", normal_value=""):
    if low is not None and high is not None:
        # print both limits with the same precision when one has a single decimal: 0.2 - 1.0
        d = max(_decimals(low), _decimals(high))
        d = d if d == 1 else None
        big = max(abs(low), abs(high)) >= 10000
        txt = f"{fmt_limit(low, d, big)} - {fmt_limit(high, d, big)}"
    elif high is not None:
        txt = f"Upto {fmt_limit(high)}"
    elif low is not None:
        txt = f"> {fmt_limit(low)}"
    else:
        txt = normal_value or ""
    if ref_text:
        txt = f"{txt}\n{ref_text}" if txt else ref_text
    return txt


FLAG_LABEL = {"": "Normal", "L": "Low", "H": "High", "A": "Abnormal"}
