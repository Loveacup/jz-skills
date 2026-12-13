#!/usr/bin/env python3
"""
八字命理完整排盘计算器
用法: python3 bazi_calc.py <公历年> <月> <日> <时辰索引> <性别m/f>
示例: python3 bazi_calc.py 1993 9 30 9 f
时辰索引: 0=子(23-01) 1=丑(01-03) 2=寅(03-05) 3=卯(05-07) 4=辰(07-09) 5=巳(09-11) 6=午(11-13) 7=未(13-15) 8=申(15-17) 9=酉(17-19) 10=戌(19-21) 11=亥(21-23)
依赖: pip install sxtwl --break-system-packages
"""
import sys, json
try:
    import sxtwl
except ImportError:
    print("ERROR: 请先安装 sxtwl: pip install sxtwl --break-system-packages")
    sys.exit(1)

HS = ['甲','乙','丙','丁','戊','己','庚','辛','壬','癸']
EB = ['子','丑','寅','卯','辰','巳','午','未','申','酉','戌','亥']
WX = {'甲':'阳木','乙':'阴木','丙':'阳火','丁':'阴火','戊':'阳土','己':'阴土',
      '庚':'阳金','辛':'阴金','壬':'阳水','癸':'阴水'}
BRANCH_WX = {'子':'水','丑':'土','寅':'木','卯':'木','辰':'土','巳':'火',
             '午':'火','未':'土','申':'金','酉':'金','戌':'土','亥':'水'}
HIDDEN = {'子':[('癸',1.0)],'丑':[('己',0.6),('癸',0.3),('辛',0.1)],
          '寅':[('甲',0.6),('丙',0.3),('戊',0.1)],'卯':[('乙',1.0)],
          '辰':[('戊',0.6),('乙',0.3),('癸',0.1)],'巳':[('丙',0.6),('庚',0.3),('戊',0.1)],
          '午':[('丁',0.7),('己',0.3)],'未':[('己',0.6),('丁',0.3),('乙',0.1)],
          '申':[('庚',0.6),('壬',0.3),('戊',0.1)],'酉':[('辛',1.0)],
          '戌':[('戊',0.6),('辛',0.3),('丁',0.1)],'亥':[('壬',0.7),('甲',0.3)]}
NAYIN = {'甲子':'海中金','乙丑':'海中金','丙寅':'炉中火','丁卯':'炉中火','戊辰':'大林木','己巳':'大林木',
         '庚午':'路旁土','辛未':'路旁土','壬申':'剑锋金','癸酉':'剑锋金','甲戌':'山头火','乙亥':'山头火',
         '丙子':'涧下水','丁丑':'涧下水','戊寅':'城头土','己卯':'城头土','庚辰':'白蜡金','辛巳':'白蜡金',
         '壬午':'杨柳木','癸未':'杨柳木','甲申':'泉中水','乙酉':'泉中水','丙戌':'屋上土','丁亥':'屋上土',
         '戊子':'霹雳火','己丑':'霹雳火','庚寅':'松柏木','辛卯':'松柏木','壬辰':'长流水','癸巳':'长流水',
         '甲午':'砂石金','乙未':'砂石金','丙申':'山下火','丁酉':'山下火','戊戌':'平地木','己亥':'平地木',
         '庚子':'壁上土','辛丑':'壁上土','壬寅':'金箔金','癸卯':'金箔金','甲辰':'覆灯火','乙巳':'覆灯火',
         '丙午':'天河水','丁未':'天河水','戊申':'大驿土','己酉':'大驿土','庚戌':'钗钏金','辛亥':'钗钏金',
         '壬子':'桑柘木','癸丑':'桑柘木','甲寅':'大溪水','乙卯':'大溪水','丙辰':'砂中土','丁巳':'砂中土',
         '戊午':'天上火','己未':'天上火','庚申':'石榴木','辛酉':'石榴木','壬戌':'大海水','癸亥':'大海水'}
DM_IMAGE = {'甲':'参天大树','乙':'花草藤蔓','丙':'太阳','丁':'灯烛','戊':'高山大地',
            '己':'田园湿土','庚':'刀剑铁器','辛':'珠玉首饰','壬':'江河大海','癸':'雨露清泉'}
ELEMENTS = ['木','火','土','金','水']

def element(stem):
    return WX[stem].replace('阳','').replace('阴','')

def polarity(stem):
    return '阳' if '阳' in WX[stem] else '阴'

def ten_god(dm, other):
    dm_e, dm_p = ELEMENTS.index(element(dm)), polarity(dm)
    o_e, o_p = ELEMENTS.index(element(other)), polarity(other)
    diff = (o_e - dm_e) % 5
    same = (dm_p == o_p)
    gods = {(0,True):'比肩',(0,False):'劫财',(1,True):'食神',(1,False):'伤官',
            (2,True):'偏财',(2,False):'正财',(3,True):'七杀',(3,False):'正官',
            (4,True):'偏印',(4,False):'正印'}
    return gods[(diff, same)]

def calc_bazi(year, month, day, hour_idx, gender):
    d = sxtwl.fromSolar(year, month, day)
    yGZ, mGZ, dGZ = d.getYearGZ(), d.getMonthGZ(), d.getDayGZ()
    
    # 时柱
    hour_start = {0:0,1:2,2:4,3:6,4:8,5:0,6:2,7:4,8:6,9:8}
    h_stem = (hour_start[dGZ.tg] + hour_idx) % 10
    
    pillars = [
        {'name':'年柱','stem':HS[yGZ.tg],'branch':EB[yGZ.dz]},
        {'name':'月柱','stem':HS[mGZ.tg],'branch':EB[mGZ.dz]},
        {'name':'日柱','stem':HS[dGZ.tg],'branch':EB[dGZ.dz]},
        {'name':'时柱','stem':HS[h_stem],'branch':EB[hour_idx]}
    ]
    
    dm = HS[dGZ.tg]
    result = {
        'lunar': {'year':d.getLunarYear(),'month':d.getLunarMonth(),'day':d.getLunarDay(),
                  'is_leap':d.isLunarLeap()},
        'pillars': [],
        'day_master': {'stem':dm,'wuxing':WX[dm],'image':DM_IMAGE[dm]},
        'wuxing_count': {},
        'shishen_count': {},
        'shishen_detail': [],
    }
    
    # 四柱详情
    for p in pillars:
        gz = p['stem'] + p['branch']
        hidden = [(h, w, ten_god(dm, h) if p['name']!='日柱' or h!=dm else '日主') 
                  for h, w in HIDDEN[p['branch']]]
        tg = ten_god(dm, p['stem']) if p['name']!='日柱' else '日主'
        result['pillars'].append({
            'name': p['name'], 'stem': p['stem'], 'branch': p['branch'],
            'gz': gz, 'nayin': NAYIN.get(gz,''),
            'stem_wuxing': WX[p['stem']], 'branch_wuxing': BRANCH_WX[p['branch']],
            'stem_shishen': tg,
            'hidden_stems': [{'stem':h,'weight':w,'shishen':s} for h,w,s in hidden]
        })
    
    # 五行统计
    from collections import Counter
    wx_count = Counter()
    for p in pillars:
        wx_count[element(p['stem'])] += 1.0
        for h, w in HIDDEN[p['branch']]:
            wx_count[element(h)] += w
    result['wuxing_count'] = {e: round(wx_count.get(e,0), 1) for e in ELEMENTS}
    total = sum(wx_count.values())
    result['wuxing_pct'] = {e: round(wx_count.get(e,0)/total*100, 1) for e in ELEMENTS}
    
    # 十神统计
    sg_count = Counter()
    for p in pillars:
        if p['name'] != '日柱':
            sg_count[ten_god(dm, p['stem'])] += 1.0
        for h, w in HIDDEN[p['branch']]:
            if not (p['name']=='日柱' and h==dm):
                sg_count[ten_god(dm, h)] += w
    result['shishen_count'] = {k: round(v, 1) for k, v in sorted(sg_count.items(), key=lambda x:-x[1])}
    
    # 大运
    year_stem_idx = yGZ.tg
    is_yang_year = (year_stem_idx % 2 == 0)
    is_male = (gender == 'm')
    forward = (is_yang_year and is_male) or (not is_yang_year and not is_male)
    
    dayun_list = []
    # 起运岁数计算
    # sxtwl节气索引: 0=冬至,1=小寒,2=大寒,3=立春,...,23=大雪
    # 十二节(用于排大运): 小寒(1),立春(3),惊蛰(5),清明(7),立夏(9),芒种(11),
    #                     小暑(13),立秋(15),白露(17),寒露(19),立冬(21),大雪(23)
    jie_indices = {1,3,5,7,9,11,13,15,17,19,21,23}
    
    # 搜索前后最近的"节"，范围覆盖前后各2个月（跨年安全）
    target_jdn = _jdn(year, month, day)
    closest_days = 999
    for y2 in [year - 1, year, year + 1]:
        for m2 in range(1, 13):
            for d2 in range(1, 32):
                try:
                    dc = sxtwl.fromSolar(y2, m2, d2)
                    jq = dc.getJieQi()
                    if jq >= 0 and jq in jie_indices:
                        jdn2 = _jdn(y2, m2, d2)
                        diff = jdn2 - target_jdn if forward else target_jdn - jdn2
                        if 0 < diff < closest_days:
                            closest_days = diff
                except:
                    pass
    
    start_age = max(1, round(closest_days / 3)) if closest_days < 999 else 7
    
    for i in range(1, 9):
        if forward:
            ds = HS[(mGZ.tg + i) % 10]
            db = EB[(mGZ.dz + i) % 12]
        else:
            ds = HS[(mGZ.tg - i) % 10]
            db = EB[(mGZ.dz - i) % 12]
        age_s = start_age + (i-1)*10
        age_e = age_s + 9
        gz = ds + db
        dayun_list.append({
            'gz': gz, 'stem': ds, 'branch': db,
            'nayin': NAYIN.get(gz,''),
            'shishen': ten_god(dm, ds),
            'age_start': age_s, 'age_end': age_e,
            'year_start': year + age_s, 'year_end': year + age_e,
        })
    result['dayun'] = {'direction': '顺排' if forward else '逆排',
                       'start_age': start_age, 'steps': dayun_list}
    
    # 调候用神提示
    month_branch = EB[mGZ.dz]
    dh = _diaohou(dm, month_branch)
    result['diaohou'] = dh
    
    return result

def _jdn(y, m, d):
    a = (14 - m) // 12
    y2 = y + 4800 - a
    m2 = m + 12*a - 3
    return d + (153*m2+2)//5 + 365*y2 + y2//4 - y2//100 + y2//400 - 32045

def _diaohou(dm, month_branch):
    """穷通宝鉴调候用神速查(简化版)"""
    winter = month_branch in ['亥','子','丑']
    summer = month_branch in ['巳','午','未']
    dm_elem = element(dm)
    
    if dm_elem in ['木','金'] and winter:
        return {'needed':'火','reason':f'{dm_elem}生冬月，天寒地冻，需丙丁火暖之','urgent':True}
    elif dm_elem in ['木','火'] and summer:
        return {'needed':'水','reason':f'{dm_elem}生夏月，燥热过盛，需壬癸水润之','urgent':True}
    elif dm_elem == '土' and winter:
        return {'needed':'火','reason':'三冬土不暖不生，需丙火照暖','urgent':True}
    elif dm_elem == '水' and summer:
        return {'needed':'金','reason':'夏水需金发源，辛金为佐','urgent':False}
    elif dm_elem == '金' and summer:
        return {'needed':'水','reason':'夏金需壬水洗淘','urgent':True}
    elif dm_elem == '水' and winter:
        return {'needed':'火','reason':'冬水需丙火调候','urgent':True}
    else:
        return {'needed':'无特殊','reason':'春秋生人寒暖适中，调候非急','urgent':False}

def main():
    if len(sys.argv) < 6:
        print(__doc__)
        sys.exit(1)
    
    year, month, day = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    hour_idx = int(sys.argv[4])
    gender = sys.argv[5].lower()
    
    result = calc_bazi(year, month, day, hour_idx, gender)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
