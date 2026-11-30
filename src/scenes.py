"""Storyboard for 《假如苏联没有解体》 (Hearts of Iron style alternate-history map video).

Times inside a shot are fractions of that shot's duration. Coordinates are (lon, lat).
"""

TITLE_KICKER = "HEARTS OF IRON IV  ·  国策路线推演"
TITLE_SMALL = "假 如 苏 联"
TITLE_BIG = "没有解体"
TITLE_SUB = "一纸新联盟条约，让红色帝国多活了三十五年"
TITLE_FOOT = "1991  —  2026     ·     架空推演     ·     人物虚构"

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

TERRITORY = [("SU", "苏维埃主权共和国联盟"), ("NATO", "北大西洋公约组织"),
             ("CHINA", "中华人民共和国"), ("ALLY", "联盟友好国家")]

USSR = ["RUS", "UKR", "BLR", "KAZ", "UZB", "TKM", "KGZ", "TJK",
        "GEO", "ARM", "AZE", "MDA", "LTU", "LVA", "EST"]
WARSAW = ["POL", "CZE", "SVK", "HUN", "ROU", "BGR"]
NATO_1991 = ["USA", "CAN", "GBR", "FRA", "DEU", "ITA", "ESP", "PRT", "NLD",
             "BEL", "LUX", "DNK", "NOR", "ISL", "TUR", "GRC"]

INITIAL = {**{c: "SU" for c in USSR},
           **{c: "ALLY" for c in WARSAW + ["CUB", "VNM", "PRK", "LAO", "MNG"]},
           **{c: "NATO" for c in NATO_1991}, "CHN": "CHINA"}

MOSCOW = (37.62, 55.75)
KYIV = (30.52, 50.45)
MINSK = (27.56, 53.9)
BERLIN = (13.4, 52.52)
WARSAW_C = (21.0, 52.23)
KALININGRAD = (20.5, 54.7)
KABUL = (69.2, 34.53)
BEIJING = (116.4, 39.9)

CHARACTERS = {
    "sokolov": ("维克多·索科洛夫", "联盟总统 · 改革派", "SU"),
    "belov": ("格里戈里·别洛夫", "国防部长 · 强硬派", "SU"),
    "hale": ("托马斯·黑尔", "美国国务卿", "NATO"),
    "kovalenko": ("奥莉加·科瓦连科", "乌克兰共和国总理", "UNREST"),
}

SHOTS = [
    dict(kind="title", dur=10, cam=(20, 28, 360)),

    dict(dur=14, chapter=("序章 三条道路", "1991.06  ·  THREE ROADS"), date=[(0, "1991.06")],
         cam=(62, 55, 130),
         panel=dict(at=0.06, header="1991 · 联盟面前的三条道路", items=[
             ("全面解体", "十五个共和国各奔东西"),
             ("新联盟条约", "主权共和国联盟"),
             ("强硬派复辟", "坦克与戒严令")], pick=1, pick_at=0.62),
         subs=[(0.04, "1991年夏天，苏联站在三条道路的交汇口"),
               (0.55, "真实的历史选了第一条。这一次，它选了第二条")],
         monologue=dict(who="sokolov", at=0.2, text="“如果联盟只能靠坦克维持，\n那它早就已经死了。”")),

    dict(dur=16, chapter=("第一章 八月", "1991.08.19  ·  THE COUP"), date=[(0, "1991.08")],
         cam=(37.4, 55.8, 7), tactical=("莫斯科 · 白宫", "1991.08.19 06:00 · 紧急状态委员会接管"),
         units=[("SU", "A1", "坦克第4师", (36.6, 56.25), "armor", 0.08),
                ("SU", "A2", "塔曼近卫摩步师", (36.5, 55.3), "inf", 0.14),
                ("WEST", "D1", "白宫守卫者（市民）", (37.75, 55.62), "inf", 0.36)],
         arrows=[((34.6, 57.0), (37.1, 55.95), "SU", 0.06), ((34.5, 54.6), (37.0, 55.6), "SU", 0.12)],
         pulses=[(MOSCOW, 0.32), ((37.5, 55.85), 0.4)],
         labels=[("莫斯科", *MOSCOW, "city")],
         stamp=dict(at=0.7, text="政变失败", en="THE COUP COLLAPSES"),
         subs=[(0.0, "8月19日，强硬派宣布紧急状态，坦克开进莫斯科"),
               (0.38, "数万市民涌上街头，坦克在白宫前停了下来"),
               (0.7, "三天后，政变宣告失败")],
         monologue=dict(who="belov", at=0.36, text="“坦克已经开到了河边。\n可是没有人下令开火。”")),

    dict(dur=13, chapter=("第一章 八月", "1991.08.20  ·  THE TREATY"), date=[(0, "1991.08")],
         cam=(52, 52, 75), flash=(0.55, USSR),
         labels=[("莫斯科", *MOSCOW, "city")],
         event=dict(at=0.12, title="新联盟条约", en="THE NEW UNION TREATY", art="hall",
                    body="1991年8月20日，九个加盟共和国在新奥加廖沃签署条约。"
                         "苏联没有消失——它改名为“苏维埃主权共和国联盟”。",
                    button="签字。"),
         subs=[(0.04, "失败的政变，反而推了条约一把"),
               (0.5, "国防、外交与货币统一，其余权力交还各共和国")]),

    dict(dur=16, chapter=("第二章 退潮", "1990–1993  ·  THE EBB"), date=[(0, "1991.12"), (0.45, "1993.05")],
         cam=(23, 52, 38),
         changes=[(0.1, {c: "WEST" for c in WARSAW}), (0.5, {"EST": "WEST", "LVA": "WEST", "LTU": "WEST"})],
         arrows=[((10.5, 51.5), (19.5, 52.0), "WEST", 0.12), ((13.5, 46.0), (22.5, 46.5), "WEST", 0.18)],
         labels=[("波兰", 19.4, 52.1), ("匈牙利", 19.4, 47.1), ("罗马尼亚", 25.0, 45.9),
                 ("爱沙尼亚", 25.6, 58.7), ("拉脱维亚", 25.6, 56.9), ("立陶宛", 23.9, 55.3)],
         stamp=dict(at=0.55, text="波罗的海三国独立", en="THE BALTIC EXIT"),
         subs=[(0.0, "华约解散，东欧各国在两年内全部转向西方"),
               (0.5, "1993年，波罗的海三国公投独立，联盟没有出兵")],
         monologue=dict(who="sokolov", at=0.7, text="“让他们走吧。\n留下来的，才是真正的联盟。”")),

    dict(dur=17, chapter=("第三章 慢车道", "1995–1998  ·  THE SLOW LANE"), date=[(0, "1995.03"), (0.62, "1998.08")],
         cam=(72, 52, 115),
         panel=dict(at=0.04, header="国策 · NATIONAL FOCUS", items=[
             ("价格双轨制", "计划内外两套价格"),
             ("沿海经济特区", "敖德萨 · 列宁格勒 · 符拉迪沃斯托克"),
             ("能源换外汇", "石油与天然气出口")], pick=1, pick_at=0.25),
         pulses=[((30.7, 46.5), 0.28), ((30.3, 59.9), 0.34), ((131.9, 43.1), 0.4)],
         labels=[("敖德萨", 30.7, 46.5, "city"), ("列宁格勒", 30.3, 59.9, "city"),
                 ("符拉迪沃斯托克", 131.9, 43.1, "city")],
         event=dict(at=0.64, title="卢布保卫战", en="THE RUBLE CRISIS", art="bank",
                    body="1998年金融风暴席卷新兴市场。联盟动用黄金储备、实行外汇管制，"
                         "守住了卢布，代价是又一轮紧缩。",
                    button="撑住。"),
         subs=[(0.0, "联盟拒绝了休克疗法，选择了一条更慢的路"),
               (0.3, "计划与市场并存，港口城市率先开放")]),

    dict(dur=18, chapter=("第四章 新冷战", "1999–2004  ·  THE NEW COLD WAR"), date=[(0, "1999.03"), (0.48, "2004.03")],
         cam=(22, 53, 34),
         changes=[(0.08, {"POL": "NATO", "HUN": "NATO", "CZE": "NATO"}),
                  (0.48, {c: "NATO" for c in ["EST", "LVA", "LTU", "SVK", "ROU", "BGR"]})],
         units=[("SU", "K1", "第11近卫集团军", (21.6, 55.15), "armor", 0.2),
                ("SU", "M1", "伊斯坎德尔导弹旅", (28.2, 53.0), "missile", 0.24),
                ("NATO", "P1", "美第2装甲骑兵团", (17.6, 51.4), "armor", 0.55)],
         arcs=[(KALININGRAD, BERLIN, "missile", 0.3), (MINSK, WARSAW_C, "missile", 0.36)],
         stamp=dict(at=0.68, text="新冷战", en="THE NEW COLD WAR"),
         subs=[(0.0, "1999年，北约第一次越过奥得河"),
               (0.22, "联盟在加里宁格勒与白俄罗斯部署了新型导弹"),
               (0.5, "2004年，北约的边界推到了联盟门口")],
         monologue=dict(who="hale", at=0.78, text="“它没有倒下。\n所以我们只能把墙修得更高。”")),

    dict(dur=15, chapter=("第五章 阿姆河", "2001.10  ·  THE RIVER"), date=[(0, "2001.10")],
         cam=(67.5, 36.2, 24), tactical=("阿姆河 · 铁尔梅兹", "2001.10.07 · 持久自由行动"),
         changes=[(0.16, {"AFG": "NATO"})],
         arrows=[((62.5, 26.5), (66.5, 32.0), "NATO", 0.1), ((73.5, 31.0), (69.6, 34.3), "NATO", 0.16)],
         units=[("NATO", "U1", "美第10山地师", (69.9, 35.2), "inf", 0.3),
                ("NATO", "U2", "第101空降师", (65.4, 31.9), "inf", 0.34),
                ("SU", "T1", "第201摩步师", (69.0, 38.7), "armor", 0.42),
                ("SU", "T2", "边防第67支队", (65.0, 38.6), "inf", 0.46)],
         pulses=[(KABUL, 0.28)],
         labels=[("阿姆河", 66.4, 37.25, "warn"), ("喀布尔", *KABUL, "city")],
         stamp=dict(at=0.62, text="阿姆河对峙", en="STANDOFF AT THE AMU DARYA"),
         subs=[(0.0, "2001年秋天，美军进入阿富汗"),
               (0.36, "联盟的边防部队，就驻扎在阿姆河的另一边"),
               (0.72, "这条河成了地球上最安静、也最紧张的边界")]),

    dict(dur=15, chapter=("第六章 管道", "2006.01  ·  PIPELINES"), date=[(0, "2006.01")],
         cam=(78, 50, 150),
         arcs=[((75, 63), BERLIN, "pipe", 0.08), ((100, 57), BEIJING, "pipe", 0.22)],
         labels=[("西伯利亚", 88, 62, "city")],
         event=dict(at=0.5, title="能源外交", en="ENERGY DIPLOMACY", art="pipe",
                    body="2006年1月，联盟以“检修”为由暂停对西欧供气三天。"
                         "柏林与巴黎第一次意识到：冬天也可以被谈判。",
                    button="知道了。"),
         subs=[(0.0, "油价一路飙升，西伯利亚的天然气成了联盟最锋利的武器"),
               (0.45, "一条管道通向欧洲，一条通向中国")]),

    dict(dur=18, chapter=("第七章 基辅之冬", "2014.02  ·  KIEV WINTER"), date=[(0, "2014.02")],
         cam=(31.5, 49.0, 20),
         changes=[(0.1, {"UKR": "UNREST"}), (0.72, {"UKR": "SU"})],
         units=[("SU", "V1", "内卫部队第1师", (33.6, 51.4), "inf", 0.2),
                ("UNREST", "M1", "独立广场自卫队", (29.0, 49.7), "inf", 0.26)],
         pulses=[(KYIV, 0.14), (KYIV, 0.3), ((24.0, 49.84), 0.4)],
         labels=[("基辅", *KYIV, "city"), ("利沃夫", 24.03, 49.84, "city")],
         stamp=dict(at=0.74, text="基辅协定", en="THE KIEV ACCORD"),
         subs=[(0.0, "2014年冬天，基辅独立广场聚集了数十万人"),
               (0.34, "他们要求更多自治，有人喊出了“退出联盟”"),
               (0.7, "最终，莫斯科签下《基辅协定》，乌克兰留了下来")],
         monologue=dict(who="kovalenko", at=0.36, text="“我们要的不是离开。\n是被听见。”")),

    dict(dur=15, chapter=("第八章 红色航线", "2018  ·  RED ROUTES"), date=[(0, "2018.05")],
         cam=(5, 28, 290),
         changes=[(0.12, {"SYR": "ALLY"}), (0.36, {"VEN": "ALLY", "NIC": "ALLY"})],
         arcs=[(MOSCOW, (-82.4, 23.1), "plane", 0.08), (MOSCOW, (-66.9, 10.5), "plane", 0.22),
               (MOSCOW, (36.3, 33.5), "plane", 0.32), (MOSCOW, (105.8, 21.0), "plane", 0.42)],
         labels=[("古巴", -79.5, 25.5), ("委内瑞拉", -66, 6.5), ("叙利亚", 38.5, 31.0),
                 ("越南", 106.5, 15.5), ("朝鲜", 127.5, 41.5)],
         subs=[(0.0, "联盟的远程轰炸机重新飞越大西洋"),
               (0.45, "古巴、越南、朝鲜、叙利亚、委内瑞拉——红色航线连成了一张网")]),

    dict(dur=16, chapter=("第九章 三极世界", "2026  ·  THE TRIPOLAR WORLD"), date=[(0, "2026.12")],
         cam=(15, 30, 330), music="adagio",
         center=dict(at=0.2, text="三极世界", en="THE TRIPOLAR WORLD"),
         subs=[(0.0, "到2026年，世界没有走向单极"),
               (0.5, "华盛顿、莫斯科、北京，三座首都互相提防，也互相需要")]),

    dict(kind="fates", dur=17, cam=(15, 30, 330),
         chapter=("终章 三十五年", "EPILOGUE"), date=[(0, "2026.12")],
         question="联盟存续三十五年（1991—2026）。他们后来怎么样了？",
         fates=[("sokolov", "主持签署新联盟条约，执政至2001年。退休后在克里米亚写回忆录，书名叫《慢车道》。"),
                ("belov", "政变失败后被判入狱八年。1999年获特赦，此后再未公开露面。"),
                ("kovalenko", "《基辅协定》的签署人。2020年当选联盟副总统，是第一位来自乌克兰的女性。"),
                ("hale", "“新冷战”一词的提出者。卸任后在乔治城大学任教，至今认为联盟“只是还没倒下”。")]),

    dict(kind="end", dur=11, cam=(15, 30, 330),
         lines=["2026年12月26日，苏维埃主权共和国联盟迎来成立三十五周年。",
                "而在真实的历史中，苏联于1991年12月26日解体。"],
         foot="本片为架空推演：人物均为虚构，部分时间线参考真实历史。地图数据：Natural Earth。"),
]
