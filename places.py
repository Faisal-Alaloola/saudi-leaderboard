"""Which GitHub locations are in Saudi Arabia, and the words to search for. Checked against what GitHub returned in December 2026."""
import re

# GitHub matches whole words, so every spelling is listed.
WORDS = '''
Saudi KSA Riyadh Jeddah Dammam Khobar Dhahran Makkah
Saudia SaudiArabia Suadi Soudi Sadui Sudia Saudis Saudie Saudi_Arabia 🇸🇦 KSA🇸🇦
Alriyadh Riyad Ryadh Riadh Jedda Jiddah Jidda Jaddah Makka Mecca Mekkah Alkhobar Khubar Alkhubar Aldammam Damman Dahran
Madinah Almadinah Medinah Madina Almadina Munawwarah Munawarah Taif Altaif Tabuk Tabouk Hail Yanbu Yanbo Rabigh
Buraydah Buraidah Buridah Unaizah Unayzah Onaizah Qassim Alqassim Qaseem Rass Bukayriyah Majmaah Almajmaah Zulfi
Abha Asir Aseer Khamis Mushait Jazan Jizan Gizan Najran Albaha Baha Bahah Bisha Sabya Muhayil Sharurah Qunfudhah
Jubail Aljubail Hofuf Alhofuf Hufuf Ahsa Alahsa Hasa Alhasa Qatif Alqatif Saihat Sayhat Tarout Khafji Abqaiq Tanura
Kharj Alkharj Hafr Hafar Arar Sakaka Sakakah Jouf Aljouf Jawf Qurayyat Rafha Turaif Shaqra Dawadmi Dawasir Aflaj
Thuwal KAUST NEOM Diriyah AlUla Umluj Wajh Afif Najd
السعودية السعوديه سعودية الرياض رياض جدة جده الدمام الخبر مكة مكه
المنورة المنوره المدينة المدينه الظهران الطائف تبوك حائل ينبع رابغ العلا نجد
بريدة بريده عنيزة عنيزه القصيم الرس المجمعة الزلفي الدوادمي شقراء عفيف الخرج الدواسر الأفلاج
أبها ابها عسير خميس مشيط جازان جيزان نجران الباحة الباحه بيشة بيشه صبيا شرورة القنفذة محايل
الجبيل الهفوف الأحساء الاحساء القطيف سيهات صفوى تاروت الخفجي بقيق الباطن
عرعر سكاكا الجوف القريات رفحاء طريف الوجه ضباء نيوم ثول الدرعية
'''.split()
TERMS = [WORDS[i:i + 8] for i in range(0, len(WORDS), 8)]  # each group is one search; repeated location: qualifiers mean OR

# The country, or a city whose name is enough on its own.
SURE = re.compile(r'saudi|suadi|soudi|sadui|sudia arabia|\bksa\b|\bk\.s\.a\b|🇸🇦|r[iy]+yadh|\bryadh|jeddah|dammam|khobar|khubar|dhahran|makkah|'
                  r'\bkaust\b|\bthuwal\b|سعودي|الرياض|جدة|الدمام|الخبر|مكة', re.I)
# Other cities, unless the location also names somewhere else.
CITY = re.compile(r'''\b(?:
 jedda|jiddah?|jaddah|damman|dahran|mekkah\ al.mu\w+|(?:al|el)?.?madinah|(?:al|el).madinah?\ (?:al|el).?mu?n\w+|medinah?\ (?:al|el).?mu?n\w+|
 (?:al.?)?taif|ta'if|tab(?:ou?|u)k|yanb[uo]|rabigh|bur(?:ai|ay|i)dah|[uo]na[iy]+zah|(?:al.?)?(?:qassim|qaseem)|al.?qasim|al.?bukay?riy?ah|(?:al.?)?majmaah|zulfi|
 abha|asir|aseer|khami?s?\ mush\w+|j[ai]i?zan|gizan|najran|al.?bahah?|sabya|muha?[iy]+[ae]?l|sharurah|(?:al.?)?qunfudh?ah|
 (?:al.?)?jubail|(?:al.?)?h[ou]fuf|(?:al.?)?ahsa|al.?hasa|(?:al.?)?qatif|sa[iy]hat|tarout|khafji|abqaiq|ras\ tanura|
 (?:al.?)?kharj|haf[ae]?r.al.?bat\w+|haf[ae]?r.alba\w+|sakakah?|al.?jouf|al.?jawf|(?:al.?)?qurayyat|rafha|turaif|shaqra|dawadmi|wadi.al.?dawasir|al.?aflaj|
 neom|diriyah|al.?ula|umluj|al.?wajh
)\b|\b[بو]?(?:
 جده|مكه|(?:ال)?مدين[ةه]\ المنور[ةه]?|الظهران|الطائف|تبوك|حائل|ينبع|رابغ|العلا|بريد[ةه]|عنيز[ةه]|القصيم|المجمعة|الزلفي|الدوادمي|شقراء|عفيف|الخرج|وادي\ الدواسر|الأفلاج|
 [أا]بها|عسير|خميس\ مشيط|جازان|جيزان|نجران|الباح[ةه]|بيش[ةه]|صبيا|شرورة|القنفذة|الجبيل|الهفوف|ال[أاإ]حساء|القطيف|سيهات|صفوى|تاروت|الخفجي|بقيق|حفر\ الباطن|
 عرعر|سكاكا|الجوف|القريات|رفحاء|طريف|الوجه|ضباء|نيوم|ثول|الدرعية|المنطقة\ الشرقية
)\b''', re.I | re.X)
# Names shared with other places or words: only when the location says nothing else. Medina alone is mostly Ohio, so it is left out.
ALONE = re.compile(r'''\W*(?:sa\W+)?(?:(?:al|ar)\W?)?(?:mecca|makka|mekkah|madina|riyad|riadh|tabuk|ha'?il|arar|bisha|rass|jouf|hasa|afif|najd|safwa|
 نجد|رياض|الرس|المدين[ةه])(?:\ (?:city|region))?(?:\W+sa)?\W*''', re.I | re.X)
ELSEWHERE = re.compile(r'''\b(?:egypt|cairo|giza|jordan|amman|uae|u\.a\.e|emirates|dubai|ajman|sharjah|qatar|doha|kuwait|bahrain|oman|muscat|yemen|sana.?a|iraq|baghdad|syria|lebanon|
 palestine|gaza|sudan|khartoum|libya|tunisi?ae?|algeria|algerie|morocco|maroc|mauritania|nouakchott|turkey|iran|india|hyderabad|pakistan|punjab|lahore|karachi|bangladesh|dhaka|
 sri\ lanka|indonesia|lampung|malaysia|uitm|philippines|kalinga|luzon|china|yangon|myanmar|nigeria|ghana|ethiopia|somalia|kenya|brazil|brasil|venezuela|spain|france|germany|italy|
 uk|england|london|birmingham|canada|usa|u\.s\.a|united\ (?:states|kingdom)|ohio|oh|texas|california|washington)\b|
 مصر|القاهرة|الأردن|الاردن|الإمارات|الامارات|قطر|الكويت|البحرين|عمان|اليمن|تعز|صنعاء|العراق|بغداد|سوريا|لبنان|فلسطين|غزة|السودان|ليبيا|تونس|الجزائر|المغرب|موريتانيا''', re.I | re.X)


def in_saudi(location):
    text = (location or '').strip()
    return bool(SURE.search(text) or ALONE.fullmatch(text) or CITY.search(text) and not ELSEWHERE.search(text))


def for_browsers(pattern):
    """The same pattern as JavaScript, for flags "iu". Its \\b and \\w know only English letters, and it has no verbose mode."""
    out, inside, letters = '', False, r'\p{L}\p{N}_'
    for part in re.findall(r'\\.|.', pattern.pattern, re.S):
        if part.isspace() and pattern.flags & re.X and not inside:
            continue
        inside = {'[': True, ']': False}.get(part, inside)
        out += {r'\w': letters if inside else f'[{letters}]', r'\W': f'[^{letters}]', r'\b': f'(?:(?<=[{letters}])(?![{letters}])|(?<![{letters}])(?=[{letters}]))', '\\ ': ' '}.get(part, part)
    return out


# Cities people name, as a pattern for each. The Arabic name is what the page shows in Arabic.
CITIES, PATTERNS = {}, []
for name, arabic, pattern in (
    ('Riyadh', 'الرياض', r"r[iy]+yadh?|ryadh|riadh|رياض"), ('Jeddah', 'جدة', r'jedd?ah?|jiddah?|jaddah|جد[ةه]'), ('Makkah', 'مكة المكرمة', r'makk?ah?|mecca|mekkah|مك[ةه]'),
    ('Madinah', 'المدينة المنورة', r'med[ie]nah?|madinah?|مدين[ةه]\W+المنور[ةه]?|(?<=ال)مدين[ةه](?!\W+ال(?!سعود|مملك))'), ('Dammam', 'الدمام', r'damm?am|damman|دمام'), ('Khobar', 'الخبر', r'kh[ou]bar|الخبر'),
    ('Dhahran', 'الظهران', r'dh?ahran|ظهران'), ('Taif', 'الطائف', r"ta'?if|طائف"), ('Tabuk', 'تبوك', r'tab(?:ou?|u)k|تبوك'), ('Hail', 'حائل', r"ha'?il|حائل"),
    ('Yanbu', 'ينبع', r'yanb[uo]|ينبع'), ('Buraydah', 'بريدة', r'bur(?:ai|ay|i)dah|بريد[ةه]'), ('Unaizah', 'عنيزة', r'[uo]na[iy]+zah|عنيز[ةه]'), ('Abha', 'أبها', r'abha|[أا]بها'),
    ('Khamis Mushait', 'خميس مشيط', r'khami?s?\W+mush\w+|خميس'), ('Jazan', 'جازان', r'j[ai]i?zan|gizan|ج[اي]زان'), ('Najran', 'نجران', r'najran|نجران'), ('Al Bahah', 'الباحة', r'ba[ah]+|باح[ةه]'),
    ('Jubail', 'الجبيل', r'jubail|جبيل'), ('Al Ahsa', 'الأحساء', r'ahsa|hasa|h[ou]fuf|[أاإ]حساء|هفوف'), ('Qatif', 'القطيف', r'qatif|sa[iy]hat|قطيف|سيهات'), ('Al Kharj', 'الخرج', r'kharj|خرج'),
    ('Hafar Al Batin', 'حفر الباطن', r'haf[ae]?r|حفر'), ('Arar', 'عرعر', r'arar|عرعر'), ('Sakaka', 'سكاكا', r'sakakah?|سكاكا'), ('Thuwal', 'ثول', r'thuwal|kaust|ثول'), ('NEOM', 'نيوم', r'neom|نيوم')):
    CITIES[name] = arabic
    PATTERNS.append((name, re.compile(rf'(?<!\w)(?:al|el|ar|ad|at|a[zs]h?)?[\W_]?(?:[بو]?ال)?(?:{pattern})(?!\w)', re.I)))


def city(location):
    """The city a Saudi location names: the first one when there are several, or None."""
    if not in_saudi(location):
        return None
    found = [(m.start(), name) for name, p in PATTERNS if (m := p.search(location))]
    return min(found)[1] if found else None


CLAIM = re.compile(r'(?<![\w.-])@([A-Za-z0-9-]+)(?![\w-]|\.\w)')  # "@org" in a company field, but not me@org.com
