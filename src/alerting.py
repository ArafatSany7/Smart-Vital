RECOVERY_READINGS = 3


def alert_intervals(statuses, confirm=1, recover=RECOVERY_READINGS, missing=()):
    missing = set(missing)
    intervals = []
    start = None
    critical_run = normal_run = 0
    for i, status in enumerate(statuses):
        critical_run = critical_run + 1 if status == "Critical" else 0
        if start is None:
            if critical_run >= confirm:
                start, normal_run = i, 0
            continue
        if status == "Critical" or status == "Warning":
            normal_run = 0
        elif status == "Normal" and i not in missing:
            normal_run += 1
        if normal_run >= recover:
            intervals.append((start, i))
            start, normal_run = None, 0
    if start is not None:
        intervals.append((start, len(statuses) - 1))
    return intervals


def runs(flags, merge_gap=2):
    found = []
    start = last = None
    for i, flag in enumerate(flags):
        if not flag:
            continue
        if start is not None and i - last <= merge_gap + 1:
            last = i
            continue
        if start is not None:
            found.append((start, last))
        start = last = i
    if start is not None:
        found.append((start, last))
    return found
