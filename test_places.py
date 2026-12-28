import itertools, json, shutil, subprocess, unittest
from places import ALONE, CITIES, CITY, ELSEWHERE, SURE, TERMS, city, for_browsers, in_saudi
from scan import CLAIM


class Places(unittest.TestCase):
    def test_saudi(self):
        for t in ('Riyadh', 'Tabuk Province', 'Suadi Arabia', 'KSA', '🇸🇦', 'Mecca, SA', 'Al-Madinah Al-Munawwarah', 'Taif', 'Khamis Mushait', 'Hail', 'Tabuk',
                  'Jubail Industrial City', 'Hafar Al-Batin', 'KAUST', 'السعوديه', 'جده حي الزهور', 'المدينه المنوره', 'بالمدينة المنورة',
                  'القصيم، بريدة', 'أبها', 'حفر الباطن', 'Cairo / Riyadh'):
            self.assertTrue(in_saudi(t), t)

    def test_elsewhere(self):
        for t in (None, '', 'Medina, OH', 'Medina', 'Tabuk City, Kalinga', 'Mecca Street, Amman, Jordan', 'the hail mary', 'Jiddah St, Ajman, United Arab Emirates',
                  'Eastern Province, Sri Lanka', 'المملكة المتحدة', 'مصر محافظة الشرقية', 'Hyderabad | Yanbu', 'San Francisco'):
            self.assertFalse(in_saudi(t), t)

    def test_city(self):
        for name, texts in {'Riyadh': ('Riyadh, Saudi Arabia', 'alriyadh', 'الرياض', 'riyadh🇸🇦', 'Cairo / Riyadh'), 'Jeddah': ('Jeddah / Riyadh', 'المملكة العربية السعودية - جدة'),
                            'Madinah': ('Al-Madinah Al-Munawwarah', 'بالمدينة المنورة', 'المدينة، السعودية'), 'Khamis Mushait': ('Khamis Mushait',), 'Al Ahsa': ('Hofuf', 'الأحساء'),
                            'Hafar Al Batin': ('Hafar Al-Batin',), 'Thuwal': ('KAUST',), 'Al Bahah': ('Al Baha',), None: (None, '', 'Saudi Arabia', 'KSA', 'Cairo', 'Tabuk City, Kalinga')}.items():
            for t in texts:
                self.assertEqual(city(t), name, t)
        self.assertTrue(all(city(arabic) == name for name, arabic in CITIES.items()))

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_a_browser_gives_the_same_answers(self):
        words = ['Riyadh', 'riyadh🇸🇦', 'KSA', 'SA', 'sa', 'Saudi', 'Medina', 'OH', 'Mecca', 'Tabuk', 'Hail', 'the hail', 'Taif', 'Eastern Province', 'Cairo', 'Egypt', 'Jordan', 'India', 'مصر', 'محافظة', 'الشرقية',
                 'المدينة', 'بالمدينة', 'المنورة', 'السعوديه', 'المملكة', 'المتحدة', 'العربية', 'الرياض', 'جده', 'ksa_2030', 'München', 'éKSA', 'Khamis  Mushait', '1', *CITIES, *CITIES.values(), *(w.strip('"') for g in TERMS for w in g)]
        texts = ['', *words, *(sep.join(pair) for pair in itertools.product(words, words) for sep in (', ', ' ', '/'))]
        claims = ['@a-b', 'me@org.com', '@org.com', 'x @one, @two!', '@one@two', 'é@org', '@orgé', 'شركة @org', '@org_x', '(@org)', '.@org', '@org.', '@']
        code = 'const [r,t,c]=JSON.parse(require("fs").readFileSync(0));const [s,a,y,e]=r.map((p,i)=>new RegExp(i===1?"^(?:"+p+")$":p,"iu"));' \
               'console.log(JSON.stringify([t.map(x=>s.test(x)||a.test(x)||y.test(x)&&!e.test(x)),c.map(x=>[...x.matchAll(new RegExp(r[4],"giu"))].map(m=>m[1]))]))'
        rules = [for_browsers(p) for p in (SURE, ALONE, CITY, ELSEWHERE, CLAIM)]
        places, names = json.loads(subprocess.run(['node', '-e', code], input=json.dumps([rules, texts, claims]), capture_output=True, text=True, check=True, timeout=60).stdout)
        self.assertEqual([t for t, ok in zip(texts, places) if ok != in_saudi(t)], [])
        self.assertEqual(names, [CLAIM.findall(c) for c in claims])

    def test_searches_fit_githubs_limit(self):
        for g in TERMS:
            self.assertLessEqual(len('type:user ' + ' '.join('location:' + t for t in g) + ' created:2007-10-01T00:00:00Z..2026-12-24T16:00:00Z'), 256, g)


if __name__ == '__main__':
    unittest.main()
