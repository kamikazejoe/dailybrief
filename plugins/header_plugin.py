import datetime as dt


def run(config):
    today = dt.date.today()
    weekday   = today.strftime('%A')
    full_date = today.strftime('%B %d, %Y')
    week_num  = today.strftime('%U')
    day_num   = today.strftime('%j')
    year      = today.strftime('%Y')

    return (
        f"Daily Briefing for {today} — {weekday}, {full_date} | "
        f"Week {week_num}, Day {day_num} of {year}\n"
    )
