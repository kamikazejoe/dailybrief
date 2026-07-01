LINE_WIDTH = 60


def run(config):
    cfg = config.get('extra_lines', {})
    n = cfg.get('count', 0) if isinstance(cfg, dict) else cfg
    if not n:
        return None

    blank = ('- [ ] ' + '_' * (LINE_WIDTH - 4) + '\n') * n
    return f'\nNotes\n-----\n\n{blank}'
