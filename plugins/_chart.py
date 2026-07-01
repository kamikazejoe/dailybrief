"""Shared ASCII sparkline helper for stock_ticker_plugin and crypto_prices_plugin."""

_BLOCKS = '▁▂▃▄▅▆▇█'


def _downsample(values, target):
    """Reduce values to at most `target` points by averaging equal-sized chunks."""
    if len(values) <= target:
        return values
    chunk = len(values) / target
    buckets = []
    for i in range(target):
        start = int(i * chunk)
        end = max(int((i + 1) * chunk), start + 1)
        bucket = values[start:end]
        buckets.append(sum(bucket) / len(bucket))
    return buckets


def sparkline(values, max_points=30):
    """Render a list of numeric values as a one-line block-character sparkline."""
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return None
    values = _downsample(values, max_points)
    lo, hi = min(values), max(values)
    span = hi - lo
    if span == 0:
        return _BLOCKS[0] * len(values)
    return ''.join(_BLOCKS[int((v - lo) / span * (len(_BLOCKS) - 1))] for v in values)
