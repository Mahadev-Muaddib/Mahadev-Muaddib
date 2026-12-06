"""Render the public GitHub calendar as an Arrakis field instrument."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
import math

import re

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parents[1] / "assets"
USER = "Mahadev-Muaddib"
WIDTH, HEIGHT = 1060, 282
COLORS = ["#292c39", "#a66042", "#df8853", "#ffb86d", "#ffe0a0"]
GOLD = "#ffc781"
CREAM = "#fff1d8"


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "td" and "data-date" in values and "data-level" in values:
            self.days[date.fromisoformat(values["data-date"])] = int(values["data-level"])


def read_calendar():
    request = Request(f"https://github.com/users/{USER}/contributions",
                      headers={"User-Agent": "Mahadev-Muaddib-profile", "Accept": "text/html"})
    with urlopen(request, timeout=35) as response:
        page = response.read().decode()
    parser = CalendarParser()
    parser.feed(page)
    match = re.search(r'([\d,]+)\s+contributions?\s+in the last year', page, re.I)
    if len(parser.days) < 360 or not match or not all(0 <= v <= 4 for v in parser.days.values()):
        raise ValueError("Incomplete calendar response; keeping the previous artwork.")
    return parser.days, int(match[1].replace(",", ""))


def face(size, style="mono"):
    candidates = {
        "mono": ["DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf"],
        "title": ["DejaVuSerif.ttf", "C:/Windows/Fonts/georgia.ttf"]
    }
    for path in candidates[style]:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def plate(days, total):
    image = Image.new("RGB", (WIDTH, HEIGHT), "#13151f")
    d = ImageDraw.Draw(image)
    # Cross-section engraving: scale-like rings and three spirals of baleen.
    center = (97, 157)
    for ring in range(75, 18, -3):
        color = ("#935f46", "#cb8c61", "#5c4242")[(ring // 3) % 3]
        points = []
        for step in range(181):
            a = 2 * math.pi * step / 180
            radius = ring * (1 + .065*math.cos(3*a) + .025*math.sin(8*a + ring/32))
            points.append((center[0]+radius*math.cos(a), center[1]+radius*.84*math.sin(a)))
        d.line(points, fill=color, width=1)
    for tooth in range(112):
        a = 2*math.pi*tooth/112
        r = 42*(1+.12*math.cos(3*a))
        end = 15 + 5*math.sin(a*3)
        d.line((97+r*math.cos(a),157+.84*r*math.sin(a),
                97+end*math.cos(a+.38),157+.84*end*math.sin(a+.38)),fill="#e8b881")
    d.text((30,23),"ARRAKIS  /  01",font=face(16),fill=GOLD)
    d.text((30,239),"FIG. 01    SHAI-HULUD",font=face(13),fill="#c4b2a8")
    d.line((198,94,198,225),fill="#44404a")
    d.text((223,47),"Wormsign",font=face(48,"title"),fill=CREAM,anchor="lm")
    d.text((1023,48),f"{total:,} CONTRIBUTIONS",font=face(18),fill=GOLD,anchor="rm")
    d.line((224,84,1022,84),fill="#44404a")
    first = min(days)
    sunday = first - timedelta(days=(first.weekday()+1)%7)
    points = {}
    for day,level in sorted(days.items()):
        week,row=divmod((day-sunday).days,7)
        px,py=233+week*15,111+row*15
        d.rounded_rectangle((px-5,py-5,px+5,py+5),radius=2,fill=COLORS[level])
        if level:
            points[day]=(px,py)
    d.text((224,239),min(days).strftime("%d %b %Y").upper(),font=face(14),fill="#c4b2a8")
    d.text((1023,239),max(days).strftime("%d %b %Y").upper(),font=face(14),fill="#c4b2a8",anchor="ra")
    return image,points


def render(days,total):
    poster,targets = plate(days,total)
    poster.save(ASSETS/"wormsign.png",optimize=True)
    stops = [(216,164), *targets.values(), (1039,164)]
    lengths = [math.dist(a,b) for a,b in zip(stops,stops[1:])]
    cumulative=[0]
    for length in lengths:
        cumulative.append(cumulative[-1]+length)

    def position(distance):
        if distance<0:
            return stops[0][0]+distance,stops[0][1]
        for index,length in enumerate(lengths):
            if distance<=cumulative[index+1]:
                t=(distance-cumulative[index])/length
                a,b=stops[index:index+2]
                return (a[0]+(b[0]-a[0])*t,
                        a[1]+(b[1]-a[1])*t+3*math.sin(math.pi*t)*math.sin(distance/18))
        return stops[-1][0]+distance-cumulative[-1],stops[-1][1]

    frames=[]
    # Motion time scales with route length so denser calendars also remain playable.
    count=min(360,max(96,math.ceil(cumulative[-1]/7)))
    for i in range(count+12):
        frame=poster.copy()
        d=ImageDraw.Draw(frame)
        progress=max(0,min(1,(i-3)/count))
        distance=progress*(cumulative[-1]+65)
        for index,(px,py) in enumerate(targets.values(),1):
            if distance>=cumulative[index]:
                d.rounded_rectangle((px-5,py-5,px+5,py+5),radius=2,fill=COLORS[0])
        for segment in reversed(range(9)):
            px,py=position(distance-segment*5.5)
            if not 214<=px<=1041: continue
            r=6.1-segment*.46
            color=("#f1b777","#c3835c")[segment%2]
            d.ellipse((px-r,py-r,px+r,py+r),fill=color,outline="#784d43")
            if segment==0:
                d.ellipse((px-3,py-3,px+3,py+3),fill="#38252d",outline="#ffda9c")
        frames.append(frame)
    frames[0].save(ASSETS/"wormsign.gif",save_all=True,append_images=frames[1:],
                   duration=75,loop=0,optimize=True,disposal=1)


if __name__ == "__main__":
    render(*read_calendar())
