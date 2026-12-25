"""Duration parsing and formatting for the benchmark runners."""
from datetime import datetime


def format_time(seconds):
    """hh:mm:ss.mmm; hours go past 24 instead of wrapping."""
    millis = int(seconds * 1000)
    hours, rest = divmod(millis // 1000, 3600)
    return f"{hours:02d}:{rest // 60:02d}:{rest % 60:02d}.{millis % 1000:03d}"


def parse_duration(s):
    """Parse a duration string into total seconds (float).

    Supported formats:  hh:mm:ss  |  mm:ss  |  Xs / Xm / Xh  |  plain number
    Returns None when s is None.
    """
    if s is None:
        return None
    s = s.strip()

    # hh:mm:ss or mm:ss via strptime
    for fmt, multipliers in [
        ("%H:%M:%S", (3600, 60, 1)),
        ("%M:%S",    (60, 1)),
    ]:
        try:
            t = datetime.strptime(s, fmt)
            parts = (t.hour, t.minute, t.second) if len(multipliers) == 3 \
                    else (t.minute, t.second)
            return sum(p * m for p, m in zip(parts, multipliers))
        except ValueError:
            pass

    # Xs / Xm / Xh shorthand
    suffixes = {'s': 1, 'm': 60, 'h': 3600}
    if s and s[-1].lower() in suffixes:
        try:
            return float(s[:-1]) * suffixes[s[-1].lower()]
        except ValueError:
            pass

    # plain number (seconds)
    try:
        return float(s)
    except ValueError:
        pass

    raise ValueError(
        f"Cannot parse duration: {s!r}. "
        "Use hh:mm:ss, mm:ss, 10m, 90s, 2h, or a plain number of seconds."
    )
