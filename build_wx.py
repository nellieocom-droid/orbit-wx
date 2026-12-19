"""Orbit Live – bygger wx.bin: temperatur (2 m) och nederbörd (PRATE) från NOAA GFS 0,5 grader.
Körs av GitHub Actions varje timme. Hämtar bara de två fälten ur GRIB-filen (via .idx och HTTP Range) från NOAA:s öppna AWS-data.
Filformat (little endian):
  0..3   'OWX1'
  4..7   uint32  modellkörningens tid (unix, sekunder)
  8..9   uint16  prognostimme
  10..11 uint16  reserverad
  12..   uint8[361*720]  temperatur: byte/2 - 80 = grader C   (rad 0 = 90 S, kolumn 0 = 0 grader Ö)
  ...    uint8[361*720]  nederbörd:  (byte/255)^2 * 40 = mm/h
"""
import datetime as dt, math, os, struct, sys, tempfile, urllib.request
import numpy as np
import pygrib

BASE = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com'
UA = 'OrbitLive-wx/1.0 (support@nellieo.com)'


def get(url, start=None, end=None):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    if start is not None:
        req.add_header('Range', 'bytes=%d-%s' % (start, '' if end is None else end))
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def field_ranges(run, f):
    """Byteintervall för TMP 2 m och PRATE surface i GRIB-filen, enligt .idx."""
    d, h = run.strftime('%Y%m%d'), run.strftime('%H')
    url = f'{BASE}/gfs.{d}/{h}/atmos/gfs.t{h}z.pgrb2.0p50.f{f:03d}'
    rows = [l.split(':') for l in get(url + '.idx').decode().strip().split('\n')]
    out = {}
    for i, r in enumerate(rows):
        start = int(r[1])
        end = int(rows[i + 1][1]) - 1 if i + 1 < len(rows) else None
        if r[3] == 'TMP' and r[4] == '2 m above ground' and 't' not in out:
            out['t'] = (start, end)
        if r[3] == 'PRATE' and r[4] == 'surface' and 'p' not in out:
            out['p'] = (start, end)
    if 't' not in out or 'p' not in out:
        raise RuntimeError('fälten saknas i ' + url)
    return url, out


def read_grib(url, rng):
    data = get(url, *rng)
    with tempfile.NamedTemporaryFile(suffix='.grib2', delete=False) as t:
        t.write(data)
        path = t.name
    try:
        g = pygrib.open(path)
        m = g[1]
        vals = np.array(m.values, dtype=np.float64)
        lats, _ = m.latlons()
        if lats[0, 0] > lats[-1, 0]:      # norr först -> vänd så att rad 0 = 90 S
            vals = vals[::-1]
        return vals
    finally:
        os.unlink(path)


def main():
    now = dt.datetime.now(dt.timezone.utc)
    first = (now - dt.timedelta(hours=4)).replace(minute=0, second=0, microsecond=0)
    first = first.replace(hour=first.hour - first.hour % 6)
    last_err = None
    for k in range(4):                       # senaste körningen som finns, annars en tidigare
        run = first - dt.timedelta(hours=6 * k)
        f = max(3, int(math.ceil((now - run).total_seconds() / 3 / 3600)) * 3)
        try:
            url, rg = field_ranges(run, f)
            tk = read_grib(url, rg['t'])
            pr = read_grib(url, rg['p'])
            break
        except Exception as e:                # noqa
            last_err = e
            print('hoppar över', run, f, e, file=sys.stderr)
    else:
        raise SystemExit('ingen körning gick att läsa: %s' % last_err)

    if tk.shape != (361, 720) or pr.shape != (361, 720):
        raise SystemExit('oväntat rutnät %s %s' % (tk.shape, pr.shape))
    tb = np.clip(np.round((tk - 273.15 + 80) * 2), 0, 255).astype(np.uint8)
    pb = np.round(np.sqrt(np.clip(np.nan_to_num(pr) * 3600 / 40, 0, 1)) * 255).astype(np.uint8)
    os.makedirs('out', exist_ok=True)
    with open('out/wx.bin', 'wb') as fh:
        fh.write(b'OWX1' + struct.pack('<IHH', int(run.timestamp()), f, 0) + tb.tobytes() + pb.tobytes())
    print('klart: körning', run.isoformat(), '+%dh' % f, os.path.getsize('out/wx.bin'), 'byte')


if __name__ == '__main__':
    main()
