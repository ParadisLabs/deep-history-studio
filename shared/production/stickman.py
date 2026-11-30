"""Native stick-figure illustration engine for Deep History.

Adapted in-house from the general Code Engine principles of
kaomei/stickman-video-director (MIT): story-specific compositions, stable
character design, purposeful poses, native-ratio layouts and semantic captions.
No upstream source code or bundled assets are copied.
"""
from __future__ import annotations

import os
import re
from PIL import Image, ImageDraw, ImageFont

PAPER = (250, 247, 239)
INK = (35, 43, 50)
MUTED = (112, 119, 120)
GRID = (233, 228, 216)
ACCENTS = ((204, 112, 71), (69, 125, 121), (204, 166, 91), (106, 113, 151))


def _font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _action(text: str) -> str:
    value = str(text or "").lower()
    groups = {
        "sailing": ("ship", "sail", "sea", "voyage", "harbor", "port", "boat"),
        "trading": ("trade", "merchant", "market", "caravan", "silk road", "bargain"),
        "building": ("build", "stone", "pyramid", "temple", "wall", "architect"),
        "court": ("king", "queen", "palace", "emperor", "throne", "court"),
        "conflict": ("war", "battle", "soldier", "army", "defend", "siege"),
        "writing": ("letter", "scroll", "record", "scribe", "write", "manuscript"),
    }
    for action, words in groups.items():
        if any(word in value for word in words):
            return action
    return "explaining"


def _draw_person(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float,
                 accent, action: str, flip: bool = False):
    """Draw one consistent, slim stick figure with a purposeful whole-body pose."""
    s = scale
    stroke = max(4, int(7 * s))
    direction = -1 if flip else 1
    head_r = int(27 * s)
    hx, hy = int(x), int(y - 155 * s)
    draw.ellipse((hx-head_r, hy-head_r, hx+head_r, hy+head_r),
                 outline=INK, width=stroke, fill=(255, 253, 248))
    eye_y = hy - int(3*s)
    eye_dx = int(9*s)
    draw.ellipse((hx-eye_dx-3*s, eye_y-3*s, hx-eye_dx+3*s, eye_y+3*s), fill=INK)
    draw.ellipse((hx+eye_dx-3*s, eye_y-3*s, hx+eye_dx+3*s, eye_y+3*s), fill=INK)
    draw.arc((hx-10*s, hy+2*s, hx+10*s, hy+17*s), 5, 175, fill=INK, width=max(2,int(3*s)))
    neck_y = hy + head_r
    shoulder_y = int(y - 105*s)
    hip_y = int(y - 35*s)
    draw.line((hx, neck_y, hx, hip_y), fill=INK, width=stroke)
    draw.line((hx, neck_y+7*s, hx+direction*9*s, shoulder_y), fill=INK, width=stroke)

    if action in ("trading", "writing"):
        left_hand = (hx - direction*54*s, shoulder_y + 16*s)
        right_hand = (hx + direction*62*s, shoulder_y + 12*s)
    elif action in ("building", "conflict"):
        left_hand = (hx - direction*48*s, shoulder_y - 32*s)
        right_hand = (hx + direction*62*s, shoulder_y - 55*s)
    elif action == "sailing":
        left_hand = (hx - direction*55*s, shoulder_y - 18*s)
        right_hand = (hx + direction*42*s, shoulder_y + 25*s)
    elif action == "court":
        left_hand = (hx - direction*46*s, shoulder_y + 22*s)
        right_hand = (hx + direction*50*s, shoulder_y + 22*s)
    else:
        left_hand = (hx - direction*48*s, shoulder_y + 20*s)
        right_hand = (hx + direction*60*s, shoulder_y - 34*s)
    draw.line((hx, shoulder_y, *left_hand), fill=INK, width=stroke)
    draw.line((hx, shoulder_y, *right_hand), fill=INK, width=stroke)
    for hand in (left_hand, right_hand):
        r = max(3, int(5*s))
        draw.ellipse((hand[0]-r, hand[1]-r, hand[0]+r, hand[1]+r), fill=accent)

    if action == "court":
        draw.line((hx, hip_y, hx-25*s, y+12*s), fill=INK, width=stroke)
        draw.line((hx, hip_y, hx+25*s, y+12*s), fill=INK, width=stroke)
    else:
        draw.line((hx, hip_y, hx-25*s, y+65*s), fill=INK, width=stroke)
        draw.line((hx, hip_y, hx+28*s, y+65*s), fill=INK, width=stroke)
        draw.line((hx-25*s, y+65*s, hx-44*s, y+65*s), fill=INK, width=stroke)
        draw.line((hx+28*s, y+65*s, hx+47*s, y+65*s), fill=INK, width=stroke)
    draw.ellipse((hx-11*s, y-112*s, hx+11*s, y-90*s), fill=accent)


def _draw_prop(draw: ImageDraw.ImageDraw, cx: int, cy: int, action: str,
               accent, w: int, h: int):
    line = max(3, min(w, h)//180)
    if action == "sailing":
        draw.polygon([(cx-150,cy+75),(cx+155,cy+75),(cx+105,cy+120),(cx-95,cy+120)],
                     fill=(224, 202, 160), outline=INK)
        draw.line((cx,cy-210,cx,cy+75),fill=INK,width=line*2)
        draw.polygon([(cx-4,cy-198),(cx-4,cy-15),(cx-118,cy-15)],
                     fill=(231,221,195),outline=INK)
        draw.polygon([(cx+8,cy-180),(cx+8,cy-28),(cx+112,cy-28)],
                     fill=(243,235,216),outline=INK)
        draw.line((cx-180,cy+145,cx+180,cy+145),fill=accent,width=line*2)
    elif action == "trading":
        draw.rounded_rectangle((cx-125,cy-12,cx+125,cy+75),radius=12,
                               fill=(232,216,185),outline=INK,width=line*2)
        for dx in (-70,0,70):
            draw.ellipse((cx+dx-22,cy-42,cx+dx+22,cy+4),fill=accent,outline=INK,width=line)
        draw.line((cx-145,cy+82,cx+145,cy+82),fill=INK,width=line*2)
    elif action == "building":
        draw.rectangle((cx-120,cy-150,cx+120,cy+100),fill=(231,220,196),outline=INK,width=line*2)
        for dx in (-75,0,75):
            draw.rectangle((cx+dx-18,cy-112,cx+dx+18,cy+100),fill=(248,244,234),outline=INK,width=line)
        draw.polygon([(cx-145,cy-150),(cx,cy-225),(cx+145,cy-150)],fill=accent,outline=INK)
    elif action == "court":
        draw.rectangle((cx-135,cy-10,cx+135,cy+88),fill=(225,209,174),outline=INK,width=line*2)
        draw.rectangle((cx-92,cy-65,cx+92,cy-10),fill=(245,239,222),outline=INK,width=line)
        draw.arc((cx-40,cy-160,cx+40,cy-50),180,360,fill=accent,width=line*3)
        draw.line((cx,cy-50,cx,cy-10),fill=INK,width=line*2)
    elif action == "conflict":
        draw.ellipse((cx-92,cy-100,cx+92,cy+85),fill=(225,215,191),outline=INK,width=line*2)
        draw.line((cx-65,cy-15,cx+65,cy-15),fill=accent,width=line*4)
        draw.line((cx+5,cy-150,cx+125,cy-245),fill=INK,width=line*3)
        draw.polygon([(cx+125,cy-245),(cx+103,cy-220),(cx+145,cy-224)],fill=accent)
    else:
        draw.rounded_rectangle((cx-115,cy-95,cx+115,cy+95),radius=28,
                               fill=(236,227,207),outline=INK,width=line*2)
        draw.line((cx-65,cy-45,cx+70,cy-45),fill=accent,width=line*3)
        draw.line((cx-65,cy,cx+55,cy),fill=INK,width=line*2)
        draw.line((cx-65,cy+45,cx+20,cy+45),fill=INK,width=line*2)


def render_stickman_scene(path: str, width: int, height: int, *,
                          caption: str, visual: str, index: int = 1) -> str:
    """Create a native-ratio, story-specific hand-drawn stick-figure scene."""
    landscape = width >= height
    cw, ch = (1280, 720) if landscape else (720, 1280)
    image = Image.new("RGB", (cw, ch), PAPER)
    draw = ImageDraw.Draw(image)
    accent = ACCENTS[(max(1, int(index))-1) % len(ACCENTS)]

    for gx in range(0, cw, 48):
        draw.line((gx, 0, gx, ch), fill=GRID, width=1)
    for gy in range(0, ch, 48):
        draw.line((0, gy, cw, gy), fill=GRID, width=1)

    draw.rounded_rectangle((36, 30, cw-36, 86), radius=16,
                           fill=(255,253,248), outline=(218,211,197), width=2)
    draw.text((58, 47), "DEEP HISTORY  /  ILLUSTRATIVE RECONSTRUCTION",
              fill=INK, font=_font(22, True))
    draw.ellipse((cw-93, 48, cw-69, 72), fill=accent)

    action = _action((visual or "") + " " + (caption or ""))
    if landscape:
        horizon = int(ch*0.73)
        draw.rectangle((0,horizon,cw,ch),fill=(239,232,216))
        draw.arc((cw-260,120,cw-80,300),190,350,fill=(213,179,118),width=8)
        draw.ellipse((cw-230,145,cw-170,205),fill=(232,194,126))
        prop_x = int(cw*0.72)
        _draw_prop(draw,prop_x,int(ch*0.53),action,accent,cw,ch)
        _draw_person(draw,int(cw*0.35),int(ch*0.69),1.25,accent,action)
        if index % 2 == 0:
            _draw_person(draw,int(cw*0.48),int(ch*0.69),0.86,ACCENTS[(index)%len(ACCENTS)],"explaining",True)
        draw.line((70,horizon,cw-70,horizon),fill=(196,184,160),width=3)
        title_y = int(ch*0.13)
    else:
        horizon = int(ch*0.76)
        draw.rectangle((0,horizon,cw,ch),fill=(239,232,216))
        draw.ellipse((cw-150,150,cw-70,230),fill=(232,194,126))
        prop_x = int(cw*0.72)
        _draw_prop(draw,prop_x,int(ch*0.52),action,accent,cw,ch)
        _draw_person(draw,int(cw*0.33),int(ch*0.68),1.15,accent,action)
        if index % 2 == 0:
            _draw_person(draw,int(cw*0.48),int(ch*0.68),0.78,ACCENTS[(index)%len(ACCENTS)],"explaining",True)
        draw.line((45,horizon,cw-45,horizon),fill=(196,184,160),width=3)
        title_y = int(ch*0.12)

    label = re.sub(r"\\s+", " ", str(caption or visual or "Historical scene")).strip()
    if len(label) > 58:
        label = label[:55].rstrip() + "…"
    box_y = ch-142 if not landscape else ch-112
    draw.rounded_rectangle((42,box_y,cw-42,ch-34),radius=16,
                           fill=(255,253,248),outline=(218,211,197),width=2)
    draw.text((66,box_y+18),label,fill=INK,font=_font(26 if landscape else 23,True))
    draw.text((58,title_y),"A DRAWN HISTORY",fill=accent,font=_font(19,True))
    draw.text((cw-115,ch-67),f"{index:02d}",fill=MUTED,font=_font(19,True))

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    image.resize((width,height),Image.Resampling.LANCZOS).save(path,format="PNG",optimize=True)
    return path
