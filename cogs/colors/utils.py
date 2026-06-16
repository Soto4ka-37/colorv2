def formatSeconds(value: int) -> str:
    parts = []
    intervals = (('д', 86400), ('ч', 3600), ('м', 60), ('с', 1))
    for suffix, length in intervals:
        amount = value // length
        if amount > 0:
            parts.append(f"{amount}{suffix}")
            value -= amount * length
    return ' '.join(parts) if parts else '0с'

def formatBytes(size: int) -> str:
    power = 2**10
    n = 0
    power_labels = {0: 'B', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB'}
    while size >= power and n < 4:
        size /= power
        n += 1
    return f"{size:.2f} {power_labels[n]}"