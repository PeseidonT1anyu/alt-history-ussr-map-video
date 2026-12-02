"""Storyboard for 《假如苏联没有解体》 (Hearts of Iron style alternate-history map video).

Every shot is `t=(start, end)` in absolute seconds, and every event inside a shot is also
given in absolute seconds, so cuts, stamps, event cards and monologues land on the same
beats as the reference video's soundtrack. `normalize()` converts them to shot fractions.
Coordinates are (lon, lat).
"""

TITLE_SMALL = "假 如 苏 联"
TITLE_BIG = "没有解体"
TITLE_SUB = "一纸新联盟条约，让红色帝国多活了三十五年"
TITLE_FOOT = "1991  —  2026     ·     架空推演     ·     人物虚构"
DURATION = 226.8

# fill, glow
FACTIONS = {
    "SU": ((140, 27, 34), (255, 92, 92)),
    "ALLY": ((122, 46, 60), (240, 120, 135)),
    "NATO": ((28, 60, 132), (96, 156, 255)),
    "WEST": ((74, 66, 112), (168, 150, 235)),
    "CHINA": ((166, 82, 34), (255, 160, 84)),
    "UNREST": ((196, 116, 30), (255, 206, 90)),
    "NEUTRAL": ((38, 42, 50), None),
}

HUD_TAG = "U N I O N   Y E A R"
FLAGS = {"NATO": "us", "UNREST": "ua", "SU": "su"}


def date_note(cur):
    year = int(cur[:4]) if cur[:4].isdigit() else 1991
    return f"联盟第 {year - 1990} 年"


TERRITORY = [("SU", "苏维埃主权共和国联盟"), ("NATO", "北大西洋公约组织"),
             ("CHINA", "中华人民共和国"), ("ALLY", "联盟友好国家")]

USSR = ["RUS", "UKR", "BLR", "KAZ", "UZB", "TKM", "KGZ", "TJK",
        "GEO", "ARM", "AZE", "MDA", "LTU", "LVA", "EST"]
WARSAW = ["POL", "CZE", "SVK", "HUN", "ROU", "BGR"]
NATO_1991 = ["USA", "CAN", "GBR", "FRA", "DEU", "ITA", "ESP", "PRT", "NLD",
             "BEL", "LUX", "DNK", "NOR", "ISL", "TUR", "GRC", "GRL"]

INITIAL = {**{c: "SU" for c in USSR},
           **{c: "ALLY" for c in WARSAW + ["CUB", "VNM", "PRK", "LAO", "MNG"]},
           **{c: "NATO" for c in NATO_1991}, "CHN": "CHINA"}

MOSCOW = (37.62, 55.75)
KYIV = (30.52, 50.45)
MINSK = (27.56, 53.9)
BERLIN = (13.4, 52.52)
WARSAW_C = (21.0, 52.23)
KALININGRAD = (20.5, 54.71)
KABUL = (69.2, 34.53)
BEIJING = (116.4, 39.9)
WASHINGTON = (-77.04, 38.9)
LONDON = (-0.13, 51.5)

CHARACTERS = {
    "sokolov": ("维克多·索科洛夫", "联盟总统 · 改革派", "SU"),
    "belov": ("格里戈里·别洛夫", "国防部长 · 强硬派", "SU"),
    "hale": ("托马斯·黑尔", "美国国务卿", "NATO"),
    "kovalenko": ("奥莉加·科瓦连科", "乌克兰共和国总理", "UNREST"),
    "rakhimov": ("阿利舍尔·拉希莫夫", "边防第67支队指挥官", "SU"),
}

SHOTS = [
    dict(kind="title", t=(0, 9), cam=(20, 28, 360)),

    dict(t=(9, 23), chapter=("序章 三条道路", "1991.06  ·  THREE ROADS"), date=[(9, "1991.06")],
         cam=(62, 55, 130),
         panel=dict(at=9.6, header="1991 · 联盟面前的三条道路", items=[
             ("全面解体", "十五个共和国各奔东西"),
             ("新联盟条约", "主权共和国联盟"),
             ("强硬派复辟", "坦克与戒严令")], pick=1, pick_at=17.6),
         subs=[(9.4, "1991年夏天，苏联站在三条道路的交汇口"),
               (17.4, "真实的历史选了第一条。这一次，它选了第二条")],
         monologue=dict(who="sokolov", at=12.2, text="“如果联盟只能靠坦克维持，\n那它早就已经死了。”")),

    dict(t=(23, 26.5), chapter=("第一章 八月", "1991.08.19  ·  THE COUP"), date=[(23, "1991.08")],
         cam=(44, 55, 60), flash=(23.2, USSR),
         stamp=dict(at=23.15, text="八月政变", en="THE AUGUST COUP"),
         subs=[(23.3, "8月19日凌晨，紧急状态委员会宣布接管政权")]),

    dict(t=(26.5, 30), chapter=("第一章 八月", "1991.08.19  ·  THE COUP"), date=[(26.5, "1991.08")],
         cam=(-10, 45, 175),
         arcs=[(WASHINGTON, MOSCOW, "plane", 26.7), (LONDON, MOSCOW, "plane", 27.1)],
         labels=[("华盛顿", *WASHINGTON, "city"), ("伦敦", *LONDON, "city"), ("莫斯科", *MOSCOW, "city")],
         subs=[(26.6, "华盛顿和伦敦彻夜未眠，全世界都在盯着莫斯科")]),

    dict(t=(30, 36), chapter=("第一章 八月", "1991.08.19  ·  THE COUP"), date=[(30, "1991.08")],
         cam=(37.45, 55.78, 2.6), tactical=("莫斯科 · 环城公路", "1991.08.19 06:00 · 坦克纵队入城"),
         arrows=[((36.3, 56.15), (37.35, 55.83), "UNREST", 30.6), ((36.4, 55.3), (37.4, 55.7), "UNREST", 31.2)],
         units=[("SU", "A1", "坦克第4师", (36.75, 56.05), "armor", 30.5),
                ("SU", "A2", "塔曼近卫摩步师", (36.8, 55.42), "inf", 31.0)],
         labels=[("莫斯科", *MOSCOW, "city")],
         subs=[(30.2, "两个精锐师从西面开进莫斯科"), (33.2, "装甲纵队沿着环城公路包围了市中心")]),

    dict(t=(36, 44), chapter=("第一章 八月", "1991.08.19  ·  THE COUP"), date=[(36, "1991.08")],
         cam=(37.3, 55.6, 12),
         units=[("SU", "A1", "坦克第4师", (37.25, 55.98), "armor", 36.3),
                ("SU", "A2", "塔曼近卫摩步师", (37.2, 55.45), "inf", 36.5),
                ("SU", "P1", "空降兵第106师", (37.6, 54.4), "inf", 36.8),
                ("WEST", "D1", "白宫守卫者（市民）", (37.8, 55.72), "inf", 37.4)],
         labels=[("莫斯科", *MOSCOW, "city")],
         subs=[(36.2, "可是，他们的对手不是军队"), (39.8, "而是数万名涌上街头的普通市民")],
         monologue=dict(who="belov", at=39.4, text="“坦克已经开到了河边。\n可是没有人下令开火。”")),

    dict(t=(44, 50), chapter=("第一章 八月", "1991.08.21  ·  THE WHITE HOUSE"), date=[(44, "1991.08")],
         cam=(37.57, 55.75, 1.1), tactical=("白宫 · 克拉斯诺普列斯尼亚", "1991.08.21 · 第三天"),
         units=[("WEST", "D1", "白宫守卫者", (37.575, 55.755), "inf", 44.3),
                ("SU", "A1", "坦克第4师", (37.45, 55.8), "armor", 44.6),
                ("SU", "A2", "塔曼近卫摩步师", (37.52, 55.69), "inf", 44.9)],
         pulses=[((37.575, 55.755), 45.0), ((37.6, 55.745), 45.8), ((37.55, 55.76), 46.6)],
         subs=[(44.2, "市民筑起路障，坦克在白宫前停了下来"), (47.4, "8月21日，政变宣告失败")]),

    dict(t=(50, 55), chapter=("第一章 八月", "1991.08.20  ·  THE TREATY"), date=[(50, "1991.08")],
         cam=(52, 53, 80), flash=(51.5, USSR),
         labels=[("莫斯科", *MOSCOW, "city")],
         event=dict(at=50.3, title="新联盟条约", en="THE NEW UNION TREATY", art="hall",
                    body="九个加盟共和国在新奥加廖沃签署条约。苏联没有消失——"
                         "它改名为“苏维埃主权共和国联盟”。",
                    button="签字。", press_at=54.0),
         subs=[(50.2, "失败的政变，反而推了条约一把")]),

    dict(t=(55, 61), chapter=("第二章 退潮", "1993.05  ·  THE EBB"), date=[(55, "1993.05")],
         cam=(25.25, 54.72, 1.8), tactical=("维尔纽斯 · 议会大厦", "1993.05.12 · 独立公投日"),
         units=[("WEST", "L1", "议会守卫者", (25.25, 54.69), "inf", 55.4),
                ("SU", "M7", "第107摩步师", (25.45, 54.8), "armor", 55.8)],
         arrows=[((25.4, 54.78), (26.05, 54.86), "SU", 57.4)],
         pulses=[((25.27, 54.69), 56.0)],
         subs=[(55.2, "1993年，波罗的海三国相继举行独立公投"), (58.2, "联盟军队没有开火，而是撤出了维尔纽斯")]),

    dict(t=(61, 67), chapter=("第二章 退潮", "1990–1993  ·  THE EBB"), date=[(61, "1992.01")],
         cam=(21, 50, 38),
         changes=[(61.5, {c: "WEST" for c in WARSAW})],
         arrows=[((9.5, 51.5), (19.0, 52.0), "WEST", 61.8), ((13.0, 46.0), (22.5, 46.5), "WEST", 62.4)],
         labels=[("波兰", 19.4, 52.1), ("匈牙利", 19.4, 47.1), ("罗马尼亚", 25.0, 45.9), ("捷克", 15.4, 49.8)],
         subs=[(61.3, "华约解散，东欧各国在两年内全部转向西方")]),

    dict(t=(67, 76), chapter=("第二章 退潮", "1993  ·  THE BALTIC EXIT"), date=[(67, "1993.05")],
         cam=(25, 56.5, 22),
         changes=[(67.5, {"EST": "WEST", "LVA": "WEST", "LTU": "WEST"})],
         labels=[("爱沙尼亚", 25.6, 58.7), ("拉脱维亚", 25.6, 56.9), ("立陶宛", 23.9, 55.3)],
         stamp=dict(at=70.85, text="波罗的海三国独立", en="THE BALTIC EXIT"),
         subs=[(67.3, "三个共和国和平离开，联盟没有出兵")],
         monologue=dict(who="sokolov", at=72.0, text="“让他们走吧。\n留下来的，才是真正的联盟。”")),

    dict(t=(76, 82), chapter=("第三章 慢车道", "1995–1998  ·  THE SLOW LANE"), date=[(76, "1995.03")],
         cam=(75, 52, 125),
         panel=dict(at=76.4, header="国策 · NATIONAL FOCUS", items=[
             ("价格双轨制", "计划内外两套价格"),
             ("沿海经济特区", "敖德萨 · 列宁格勒 · 符拉迪沃斯托克"),
             ("能源换外汇", "石油与天然气出口")], pick=1, pick_at=78.6),
         pulses=[((30.7, 46.5), 79.0), ((30.3, 59.9), 79.5), ((131.9, 43.1), 80.0)],
         subs=[(76.3, "联盟拒绝了休克疗法，选择了一条更慢的路"), (79.2, "港口城市率先开放")]),

    dict(t=(82, 86), chapter=("第三章 慢车道", "1998.08  ·  THE RUBLE CRISIS"), date=[(82, "1998.08")],
         cam=(70, 52, 120),
         event=dict(at=82.2, title="卢布保卫战", en="THE RUBLE CRISIS", art="bank",
                    body="1998年金融风暴席卷新兴市场。联盟动用黄金储备、实行外汇管制，守住了卢布。",
                    button="撑住。", press_at=85.2),
         subs=[(82.2, "代价是又一轮紧缩")]),

    dict(t=(86, 95), chapter=("第四章 新冷战", "1999–2004  ·  THE NEW COLD WAR"), date=[(86, "1999.03")],
         cam=(20.6, 54.75, 4.2), tactical=("加里宁格勒 · 波罗的斯克", "1999.03 · 导弹旅进驻"),
         units=[("SU", "K1", "第11近卫集团军", (20.55, 54.95), "armor", 86.4),
                ("SU", "M1", "伊斯坎德尔导弹旅", (21.4, 54.6), "missile", 87.0),
                ("NATO", "P1", "波兰第16机步师", (19.6, 54.05), "inf", 88.0)],
         arcs=[((21.4, 54.6), (18.7, 54.2), "missile", 90.2), ((21.4, 54.6), (19.3, 53.6), "missile", 91.2)],
         subs=[(86.3, "北约第一次越过奥得河"), (90.0, "联盟的回答，是加里宁格勒的新型导弹")],
         monologue=dict(who="hale", at=88.3, text="“它没有倒下。\n所以我们只能把墙修得更高。”")),

    dict(t=(95, 104), chapter=("第四章 新冷战", "1999–2004  ·  THE NEW COLD WAR"),
         date=[(95, "1999.03"), (98.3, "2004.03")], cam=(22, 53, 34),
         changes=[(95.5, {"POL": "NATO", "HUN": "NATO", "CZE": "NATO"}),
                  (98.3, {c: "NATO" for c in ["EST", "LVA", "LTU", "SVK", "ROU", "BGR"]})],
         arcs=[(MINSK, WARSAW_C, "missile", 96.4), (KALININGRAD, BERLIN, "missile", 97.0)],
         stamp=dict(at=99.85, text="新冷战", en="THE NEW COLD WAR"),
         subs=[(95.3, "1999年，波兰、匈牙利、捷克加入北约"), (98.2, "2004年，北约的边界推到了联盟门口")]),

    dict(t=(104, 116), chapter=("第五章 阿姆河", "2001.10  ·  THE RIVER"), date=[(104, "2001.10")],
         cam=(66, 39, 62),
         changes=[(105.6, {"AFG": "NATO"})],
         arrows=[((62.5, 25.5), (66.5, 32.0), "NATO", 104.8), ((72.5, 30.5), (69.4, 34.2), "NATO", 105.4)],
         units=[("NATO", "U1", "美第10山地师", (69.9, 35.1), "inf", 108.0),
                ("NATO", "U2", "第101空降师", (65.0, 31.6), "inf", 108.6),
                ("SU", "T1", "第201摩步师", (68.8, 38.6), "armor", 109.4),
                ("SU", "T2", "边防第67支队", (64.6, 38.9), "inf", 110.0)],
         pulses=[(KABUL, 107.0)],
         labels=[("喀布尔", *KABUL, "city")],
         subs=[(104.3, "2001年秋天，美军进入阿富汗"), (109.2, "联盟的边防部队，就驻扎在阿姆河的另一边")]),

    dict(t=(116, 126), chapter=("第五章 阿姆河", "2001.12  ·  TERMEZ"), date=[(116, "2001.12")],
         cam=(67.25, 37.2, 1.9), tactical=("阿姆河 · 铁尔梅兹", "2001.12 · 友谊大桥两端"),
         units=[("SU", "T2", "边防第67支队", (67.3, 37.32), "inf", 116.4),
                ("SU", "T1", "第201摩步师", (67.05, 37.4), "armor", 116.9),
                ("NATO", "U1", "美第10山地师", (67.2, 36.95), "inf", 117.5)],
         labels=[("阿姆河", 67.6, 37.1, "warn")],
         monologue=dict(who="rakhimov", at=116.6, text="“河对岸的美国人每天早上都升旗。\n我们也是。”"),
         event=dict(at=122.0, title="友谊大桥", en="THE FRIENDSHIP BRIDGE", art="pipe",
                    body="铁尔梅兹的友谊大桥，是阿富汗与联盟之间唯一的陆路通道。整个冬天，桥两端各站着一个营。",
                    button="守住。", press_at=125.2),
         subs=[(116.3, "这条河成了地球上最安静、也最紧张的边界")]),

    dict(t=(126, 140), chapter=("第六章 管道", "2006.01  ·  PIPELINES"), date=[(126, "2006.01")],
         cam=(78, 50, 150),
         arcs=[((75, 63), BERLIN, "pipe", 126.6), ((100, 57), BEIJING, "pipe", 128.6)],
         labels=[("西伯利亚", 88, 62, "city")],
         event=dict(at=131.0, title="能源外交", en="ENERGY DIPLOMACY", art="pipe",
                    body="2006年1月，联盟以“检修”为由暂停对西欧供气三天。柏林与巴黎第一次意识到：冬天也可以被谈判。",
                    button="知道了。", press_at=137.0),
         subs=[(126.3, "油价一路飙升，西伯利亚的天然气成了联盟最锋利的武器"),
               (134.5, "一条管道通向欧洲，一条通向中国")]),

    dict(t=(140, 145), chapter=("第七章 基辅之冬", "2014.02  ·  KIEV WINTER"), date=[(140, "2014.02")],
         cam=(31.5, 49.0, 20),
         changes=[(140.4, {"UKR": "UNREST"})],
         pulses=[(KYIV, 140.8), ((24.03, 49.84), 141.6)],
         labels=[("基辅", *KYIV, "city"), ("利沃夫", 24.03, 49.84, "city")],
         subs=[(140.2, "2014年冬天，基辅独立广场聚集了数十万人")]),

    dict(t=(145, 156), chapter=("第七章 基辅之冬", "2014.02  ·  MAIDAN"), date=[(145, "2014.02")],
         cam=(30.53, 50.45, 0.9), tactical=("基辅 · 独立广场", "2014.02.18 · 第九十天"),
         units=[("UNREST", "M1", "独立广场自卫队", (30.523, 50.45), "inf", 145.4),
                ("SU", "V1", "内卫部队第1师", (30.6, 50.5), "inf", 145.9),
                ("SU", "V2", "特警“金雕”", (30.47, 50.42), "inf", 146.4)],
         arrows=[((30.68, 50.53), (30.55, 50.46), "SU", 150.2), ((30.4, 50.39), (30.51, 50.443), "SU", 150.8)],
         pulses=[((30.523, 50.45), 145.6), ((30.53, 50.452), 147.2), ((30.52, 50.448), 148.8)],
         subs=[(145.3, "他们要求更多自治，有人喊出了“退出联盟”"), (151.6, "莫斯科没有下令清场")],
         monologue=dict(who="kovalenko", at=149.4, text="“我们要的不是离开。\n是被听见。”")),

    dict(t=(156, 164), chapter=("第七章 基辅之冬", "2014.03  ·  THE KIEV ACCORD"), date=[(156, "2014.03")],
         cam=(31.5, 49.0, 22),
         changes=[(159.8, {"UKR": "SU"})],
         event=dict(at=156.4, title="基辅协定", en="THE KIEV ACCORD", art="hall",
                    body="联盟同意乌克兰自行任命内阁、保留独立预算，并在十年内撤出全部内卫部队。",
                    button="签字。", press_at=159.6),
         stamp=dict(at=160.85, text="乌克兰留在联盟", en="UKRAINE STAYS"),
         subs=[(156.3, "最终，莫斯科签下《基辅协定》"), (161.2, "乌克兰留了下来")]),

    dict(t=(164, 174), chapter=("第八章 红色航线", "2018  ·  RED ROUTES"), date=[(164, "2018.05")],
         cam=(5, 28, 290),
         changes=[(164.6, {"SYR": "ALLY"}), (167.0, {"VEN": "ALLY", "NIC": "ALLY"})],
         arcs=[(MOSCOW, (-82.4, 23.1), "plane", 164.4), (MOSCOW, (-66.9, 10.5), "plane", 165.4),
               (MOSCOW, (36.3, 33.5), "plane", 166.4)],
         labels=[("古巴", -79.5, 25.5), ("委内瑞拉", -66, 6.5), ("叙利亚", 38.5, 31.0)],
         subs=[(164.3, "联盟的远程轰炸机重新飞越大西洋")],
         monologue=dict(who="hale", at=166.8, text="“他们的轰炸机又回来了。\n就像1962年一样。”")),

    dict(t=(174, 181), chapter=("第八章 红色航线", "2018  ·  RED ROUTES"), date=[(174, "2019.09")],
         cam=(70, 35, 170),
         arcs=[(MOSCOW, (105.8, 21.0), "plane", 174.4), (MOSCOW, (125.75, 39.03), "plane", 175.3),
               (MOSCOW, (106.9, 47.9), "plane", 176.2)],
         labels=[("越南", 106.5, 15.5), ("朝鲜", 127.5, 41.5), ("蒙古", 103, 46.5)],
         subs=[(174.3, "从哈瓦那到平壤，红色航线连成了一张网")]),

    dict(t=(181, 190), chapter=("第九章 三极世界", "2026  ·  THE TRIPOLAR WORLD"), date=[(181, "2026.12")],
         cam=(15, 30, 330), music="adagio", no_territory=True,
         event=dict(at=182.3, title="三方热线", en="THE TRIPLE HOTLINE", art="hall",
                    body="华盛顿、莫斯科、北京之间架设了第一条三方热线。三个首都互相提防，也互相需要。",
                    button="接通。", press_at=188.0),
         monologue=dict(who="sokolov", at=183.0, side="left", text="“没有人赢。\n所以，每个人都得坐下来谈。”"),
         subs=[(181.3, "到2026年，世界没有走向单极")]),

    dict(t=(190, 196), chapter=("第九章 三极世界", "2026  ·  THE TRIPOLAR WORLD"), date=[(190, "2026.12")],
         cam=(15, 30, 330), no_territory=True,
         center=dict(at=190.2, text="2026 · 12 · 26", en="THE THIRTY-FIFTH YEAR")),

    dict(t=(196, 206), chapter=("第九章 三极世界", "2026  ·  THE TRIPOLAR WORLD"), date=[(196, "2026.12")],
         cam=(15, 32, 300), no_territory=True,
         center=dict(at=196.2, text="三极世界", en="THE TRIPOLAR WORLD")),

    dict(kind="fates", t=(206, 219), cam=(15, 30, 330),
         chapter=("终章 三十五年", "EPILOGUE"), date=[(206, "2026.12")],
         question="联盟存续三十五年（1991—2026）。他们后来怎么样了？",
         fates=[("sokolov", "主持签署新联盟条约，执政至2001年。退休后在克里米亚写回忆录，书名叫《慢车道》。"),
                ("belov", "政变失败后被判入狱八年。1999年获特赦，此后再未公开露面。"),
                ("kovalenko", "《基辅协定》的签署人。2020年当选联盟副总统，是第一位来自乌克兰的女性。"),
                ("hale", "“新冷战”一词的提出者。卸任后在乔治城大学任教，至今认为联盟“只是还没倒下”。")]),

    dict(kind="end", t=(219, DURATION), cam=(15, 30, 330),
         lines=["2026年12月26日，苏维埃主权共和国联盟迎来成立三十五周年。",
                "而在真实的历史中，苏联于1991年12月26日解体。"],
         foot="本片为架空推演：人物均为虚构，部分时间线参考真实历史。地图数据：Natural Earth。"),
]


def normalize(shots):
    """Absolute seconds -> (dur, fractions of the shot) as the renderer expects."""
    out = []
    for sh in shots:
        s, e = sh["t"]
        d = e - s

        def f(x, s=s, d=d):
            return (x - s) / d

        n = dict(sh, dur=d)
        for key in ("date", "subs", "changes", "hatch"):
            if key in sh:
                n[key] = [(f(a), v) for a, v in sh[key]]
        if "flash" in sh:
            n["flash"] = (f(sh["flash"][0]), sh["flash"][1])
        for key in ("arrows", "arcs"):
            if key in sh:
                n[key] = [(a, b, c, f(x)) for a, b, c, x in sh[key]]
        for key in ("pulses", "nukes"):
            if key in sh:
                n[key] = [(p, f(x)) for p, x in sh[key]]
        if "units" in sh:
            n["units"] = [(*u[:5], f(u[5]), u[6] if len(u) > 6 else {}) for u in sh["units"]]
        for key in ("stamp", "monologue", "center"):
            if key in sh:
                n[key] = dict(sh[key], at=f(sh[key]["at"]))
        if "panel" in sh:
            n["panel"] = dict(sh["panel"], at=f(sh["panel"]["at"]), pick_at=f(sh["panel"]["pick_at"]))
        if "event" in sh:
            ev = sh["event"]
            n["event"] = dict(ev, at=f(ev["at"]), press=ev.get("press_at", ev["at"] + 6.0) - ev["at"])
        out.append(n)
    return out
