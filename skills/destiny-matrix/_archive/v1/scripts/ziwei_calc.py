#!/usr/bin/env python3
"""
紫微斗数完整排盘计算器
用法: python3 ziwei_calc.py <农历年> <农历月> <农历日> <时辰索引> <性别m/f> <年干索引> <年支索引>
示例: python3 ziwei_calc.py 1993 8 15 9 f 9 9
      (癸=9, 酉=9, 农历八月十五, 酉时, 女)
或直接在Python中: from ziwei_calc import calc_ziwei

⚠️ 重要：紫微排盘涉及复杂安星规则，不同流派安星法有差异。
   本脚本基于标准安星诀编写，但强烈建议用在线排盘工具交叉验证主星位置。
   八字排盘请使用 bazi_calc.py（基于sxtwl库，精确度有保证）。
"""
import sys, json

HS = ['甲','乙','丙','丁','戊','己','庚','辛','壬','癸']
EB = ['子','丑','寅','卯','辰','巳','午','未','申','酉','戌','亥']

PALACES = ['命宫','兄弟','夫妻','子女','财帛','疾厄','迁移','交友','官禄','田宅','福德','父母']

# 四化表 [化禄, 化权, 化科, 化忌]
SIHUA_TABLE = {
    0: ['廉贞','破军','武曲','太阳'],  # 甲
    1: ['天机','天梁','紫微','太阴'],  # 乙
    2: ['天同','天机','文昌','廉贞'],  # 丙
    3: ['太阴','天同','天机','巨门'],  # 丁
    4: ['贪狼','太阴','右弼','天机'],  # 戊
    5: ['武曲','贪狼','天梁','文曲'],  # 己
    6: ['太阳','武曲','太阴','天同'],  # 庚
    7: ['巨门','太阳','文曲','文昌'],  # 辛
    8: ['天梁','紫微','左辅','武曲'],  # 壬
    9: ['破军','巨门','太阴','贪狼'],  # 癸
}

# 五行局表 [命宫地支对(子丑/寅卯/...), 年干对(甲己/乙庚/...)]
WUXING_JU = {
    (0, 0): 4, (0, 1): 2, (0, 2): 6, (0, 3): 5, (0, 4): 3,  # 子丑
    (1, 0): 2, (1, 1): 6, (1, 2): 5, (1, 3): 3, (1, 4): 4,  # 寅卯
    (2, 0): 6, (2, 1): 5, (2, 2): 3, (2, 3): 4, (2, 4): 2,  # 辰巳
    (3, 0): 5, (3, 1): 3, (3, 2): 4, (3, 3): 2, (3, 4): 6,  # 午未
    (4, 0): 3, (4, 1): 4, (4, 2): 2, (4, 3): 6, (4, 4): 5,  # 申酉
    (5, 0): 4, (5, 1): 2, (5, 2): 6, (5, 3): 5, (5, 4): 3,  # 戌亥
}
JU_NAMES = {2:'水二局',3:'木三局',4:'金四局',5:'土五局',6:'火六局'}

def calc_ziwei(lunar_month, lunar_day, hour_idx, gender, year_stem_idx, year_branch_idx, birth_year=None):
    """
    lunar_month: 1-12, lunar_day: 1-30, hour_idx: 0-11
    gender: 'm'/'f', year_stem_idx: 0-9, year_branch_idx: 0-11
    birth_year: 公历出生年份（用于计算大限年份）
    """
    result = {}
    
    # 1. 命宫
    month_pos = (2 + lunar_month - 1) % 12
    ming_idx = (month_pos - hour_idx) % 12
    shen_idx = (month_pos + hour_idx) % 12
    result['ming_gong'] = EB[ming_idx]
    result['shen_gong'] = EB[shen_idx]
    
    # 2. 五行局
    ming_pair = ming_idx // 2  # 子丑=0, 寅卯=1, ...
    stem_pair = year_stem_idx % 5  # 甲己=0, 乙庚=1, ...
    ju = WUXING_JU[(ming_pair, stem_pair)]
    result['wuxing_ju'] = {'number': ju, 'name': JU_NAMES[ju]}
    
    # 3. 紫微星定位
    n = -(-lunar_day // ju)  # 向上取整
    ziwei_idx = (2 + n - 1) % 12
    result['ziwei_pos'] = EB[ziwei_idx]
    
    # 4. 十四主星
    # 紫微系: 紫微→天机(逆1)→空→太阳(逆3)→武曲(逆4)→天同(逆5)→空→空→廉贞(逆8)
    ziwei_series = {
        '紫微': 0, '天机': -1, '太阳': -3, '武曲': -4, '天同': -5, '廉贞': -8
    }
    main_stars = {}
    for star, offset in ziwei_series.items():
        pos = (ziwei_idx + offset) % 12
        main_stars[star] = EB[pos]
    
    # 天府位置：与紫微关于寅宫对称（从寅起正数n步=紫微，逆数n步=天府）
    # 标准公式: 天府 = (4 - ziwei_idx) % 12
    tianfu_idx = (4 - ziwei_idx) % 12
    
    # 天府系: 天府→太阴(+1)→贪狼(+2)→巨门(+3)→天相(+4)→天梁(+5)→七杀(+6)→...→破军(+10)
    tianfu_series = {
        '天府': 0, '太阴': 1, '贪狼': 2, '巨门': 3, '天相': 4, '天梁': 5, '七杀': 6, '破军': 10
    }
    for star, offset in tianfu_series.items():
        pos = (tianfu_idx + offset) % 12
        main_stars[star] = EB[pos]
    
    result['main_stars'] = main_stars
    
    # 5. 四化
    hua_names = ['化禄','化权','化科','化忌']
    sihua_stars = SIHUA_TABLE[year_stem_idx]
    sihua = {}
    for i, hua in enumerate(hua_names):
        star = sihua_stars[i]
        pos = main_stars.get(star, _find_aux_pos(star, result))
        sihua[hua] = {'star': star, 'position': pos if pos else '待定'}
    result['sihua'] = sihua
    
    # 6. 辅星
    aux_stars = {}
    
    # 禄存
    lusun_map = [2,3,5,6,5,6,8,9,11,0]  # 甲寅乙卯丙巳...
    lusun_idx = lusun_map[year_stem_idx]
    aux_stars['禄存'] = EB[lusun_idx]
    aux_stars['擎羊'] = EB[(lusun_idx + 1) % 12]
    aux_stars['陀罗'] = EB[(lusun_idx - 1) % 12]
    
    # 天魁天钺
    tiankui_map = [1,0,11,9,1,0,1,6,3,3]
    tianyue_map = [7,8,9,11,7,8,7,2,5,5]
    aux_stars['天魁'] = EB[tiankui_map[year_stem_idx]]
    aux_stars['天钺'] = EB[tianyue_map[year_stem_idx]]
    
    # 文昌文曲
    aux_stars['文昌'] = EB[(10 - hour_idx) % 12]
    aux_stars['文曲'] = EB[(4 + hour_idx) % 12]
    
    # 左辅右弼
    aux_stars['左辅'] = EB[(4 + lunar_month - 1) % 12]
    aux_stars['右弼'] = EB[(10 - lunar_month + 1) % 12]
    
    # 火星铃星
    fire_start = {'寅':1,'午':1,'戌':1,'申':2,'子':2,'辰':2,
                  '巳':3,'酉':3,'丑':3,'亥':9,'卯':9,'未':9}
    bell_start = {'寅':3,'午':3,'戌':3,'申':10,'子':10,'辰':10,
                  '巳':10,'酉':10,'丑':10,'亥':10,'卯':10,'未':10}
    yb = EB[year_branch_idx]
    fs = fire_start.get(yb, 2)
    aux_stars['火星'] = EB[(fs + hour_idx) % 12]
    bs = bell_start.get(yb, 10)
    aux_stars['铃星'] = EB[(bs + hour_idx) % 12]
    
    # 地空地劫
    aux_stars['地空'] = EB[(11 + hour_idx) % 12]
    aux_stars['地劫'] = EB[(11 - hour_idx) % 12]
    
    # 天马
    tianma_map = {'寅':8,'午':8,'戌':8,'申':2,'子':2,'辰':2,
                  '巳':11,'酉':11,'丑':11,'亥':5,'卯':5,'未':5}
    aux_stars['天马'] = EB[tianma_map.get(yb, 2)]
    
    result['aux_stars'] = aux_stars
    
    # 文昌文曲位置更新到四化（丙辛年文昌文曲参与四化）
    for hua in ['化禄','化权','化科','化忌']:
        star = sihua[hua]['star']
        if star == '文昌':
            sihua[hua]['position'] = aux_stars['文昌']
        elif star == '文曲':
            sihua[hua]['position'] = aux_stars['文曲']
        elif star == '左辅':
            sihua[hua]['position'] = aux_stars['左辅']
        elif star == '右弼':
            sihua[hua]['position'] = aux_stars['右弼']
    
    # 7. 十二宫布局
    palace_layout = {}
    for i, palace in enumerate(PALACES):
        pos = EB[(ming_idx + i) % 12]
        stars_here = [s for s, p in main_stars.items() if p == pos]
        aux_here = [s for s, p in aux_stars.items() if p == pos]
        hua_here = [f"{v['star']}{k}" for k, v in sihua.items() if v['position'] == pos]
        palace_layout[palace] = {
            'position': pos,
            'main_stars': stars_here,
            'aux_stars': aux_here,
            'sihua': hua_here,
            'is_shen_gong': (pos == EB[shen_idx])
        }
    result['palace_layout'] = palace_layout
    
    # 8. 大限
    is_yang_year = (year_stem_idx % 2 == 0)
    is_male = (gender == 'm')
    forward = (is_yang_year and is_male) or (not is_yang_year and not is_male)
    
    by = birth_year if birth_year else 1993  # fallback for backward compat
    dalian_list = []
    for i in range(8):
        if forward:
            pos_idx = (ming_idx + i) % 12
        else:
            pos_idx = (ming_idx - i) % 12
        pos = EB[pos_idx]
        age_s = ju + i * 10
        age_e = age_s + 9
        stars = [s for s, p in main_stars.items() if p == pos]
        aux = [s for s, p in aux_stars.items() if p == pos]
        palace = PALACES[i] if forward else PALACES[(-i) % 12]
        dalian_list.append({
            'position': pos, 'palace_name': palace,
            'age_start': age_s, 'age_end': age_e,
            'year_start': by + age_s, 'year_end': by + age_e,
            'main_stars': stars, 'aux_stars': aux
        })
    result['dalian'] = {'direction': '顺行' if forward else '逆行', 'steps': dalian_list}
    
    # 9. 特殊格局检测
    patterns = []
    # 府相朝垣
    ming_stars = [s for s, p in main_stars.items() if p == EB[ming_idx]]
    sanfang = [EB[(ming_idx+4)%12], EB[(ming_idx+8)%12]]  # 财帛宫、官禄宫
    all_sanfang_stars = ming_stars.copy()
    for pos in sanfang:
        all_sanfang_stars += [s for s, p in main_stars.items() if p == pos]
    
    if '天府' in all_sanfang_stars and '天相' in all_sanfang_stars:
        patterns.append('府相朝垣')
    if set(['七杀','破军','贪狼']).issubset(set(all_sanfang_stars)):
        patterns.append('杀破狼')
    if set(['天机','太阴','天同','天梁']).intersection(set(all_sanfang_stars)):
        count = len(set(['天机','太阴','天同','天梁']).intersection(set(all_sanfang_stars)))
        if count >= 3:
            patterns.append('机月同梁')
    
    # 禄马交驰
    lusun_pos = aux_stars['禄存']
    tianma_pos = aux_stars['天马']
    li, ti = EB.index(lusun_pos), EB.index(tianma_pos)
    if abs(li - ti) <= 1 or abs(li - ti) == 11:
        patterns.append('禄马交驰')
    
    # 火贪/铃贪
    if aux_stars['火星'] == main_stars.get('贪狼',''):
        patterns.append('火贪格')
    if aux_stars['铃星'] == main_stars.get('贪狼',''):
        patterns.append('铃贪格')
    
    result['special_patterns'] = patterns
    
    return result

def _find_aux_pos(star_name, result):
    """查找辅星位置"""
    aux = result.get('aux_stars', {})
    return aux.get(star_name, None)

def main():
    if len(sys.argv) < 8:
        print(__doc__)
        print("\n也可直接用Python调用:")
        print("  from ziwei_calc import calc_ziwei")
        print("  result = calc_ziwei(lunar_month=8, lunar_day=15, hour_idx=9,")
        print("                      gender='f', year_stem_idx=9, year_branch_idx=9)")
        sys.exit(1)
    
    lunar_year = int(sys.argv[1])  # not used in calc, for reference
    lunar_month = int(sys.argv[2])
    lunar_day = int(sys.argv[3])
    hour_idx = int(sys.argv[4])
    gender = sys.argv[5].lower()
    year_stem_idx = int(sys.argv[6])
    year_branch_idx = int(sys.argv[7])
    
    result = calc_ziwei(lunar_month, lunar_day, hour_idx, gender, year_stem_idx, year_branch_idx, birth_year=lunar_year)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
