from datetime import datetime, timezone, timedelta, tzinfo


class AmericaHalifaxTZ(tzinfo):
    ZERO = timedelta(0)
    HOUR = timedelta(hours=1)
    AST_OFFSET = timedelta(hours=-4)
    ADT_OFFSET = timedelta(hours=-3)

    def tzname(self, dt):
        if self.dst(dt):
            return "ADT"
        else:
            return "AST"

    def utcoffset(self, dt):
        return self.AST_OFFSET + self.dst(dt)

    def dst(self, dt):
        if dt is None or dt.tzinfo is None:
            return self.ZERO

        year = dt.year

        march_first = datetime(year, 3, 1)
        days_to_sunday = (6 - march_first.weekday()) % 7
        first_sunday = 1 + days_to_sunday
        second_sunday = first_sunday + 7
        dst_start = datetime(year, 3, second_sunday, 2)

        nov_first = datetime(year, 11, 1)
        days_to_sunday = (6 - nov_first.weekday()) % 7
        first_sunday = 1 + days_to_sunday
        dst_end = datetime(year, 11, first_sunday, 2)

        dt_naive = dt.replace(tzinfo=None)

        if dst_start <= dt_naive < dst_end:
            return self.HOUR
        else:
            return self.ZERO

    def fromutc(self, dt):
        assert dt.tzinfo is self
        dtoff = dt.utcoffset()
        dtdst = dt.dst()
        delta = dtoff - dtdst
        if delta:
            dt += delta
            dtdst = dt.dst()
        if dtdst:
            return dt + dtdst
        else:
            return dt

    def __repr__(self):
        return "AmericaHalifaxTZ()"


tz = AmericaHalifaxTZ()


def get_local_time():
    utc_time = datetime.now(timezone.utc)
    local_time = utc_time.astimezone(tz)
    return local_time


def get_date_string():
    local_time = get_local_time()
    date_str = f"{local_time.year:04}-{local_time.month:02}-{local_time.day:02}"
    return date_str
