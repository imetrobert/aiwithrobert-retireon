#!/usr/bin/env python3
"""The footer names the TAX YEAR the rules are for, and follows the rules by itself (2026-12-30).
Run: python3 scripts/test_footer_year.py (needs playwright). CI runs it.

Robert, 30 December 2026: "anything the public or a customer sees must update its year automatically", and the label
must make clear it is the tax year the rules are for, not the year the taxes are filed in. This proves:
  1. the footer says "for the ... tax year", so nobody reads it as the filing year;
  2. the year it shows is the one the tax rules carry;
  3. if the rules carry another year, the sentence follows it (nothing is typed);
  4. the French sentence says the same thing, with the same rules year.
Synthetic figures only (public repo).
WHEN THIS GOES RED: grep "applyFooterTaxYear", "FOOTER_TAX" in index.html.
"""
import os, sys
from playwright.sync_api import sync_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
bad = []
def check(ok, msg):
    if not ok: bad.append(msg)

def footer(pg):
    return pg.evaluate("""() => {
        const ps = [...document.querySelectorAll('.app-footer p')];
        const p = ps.find(x => /tax rules|règles fiscales|tax year|année d’imposition/i.test(x.textContent || ''));
        if (!p) return null;
        const m = (p.textContent || '').match(/\\b(19|20)\\d\\d\\b/);
        return { year: m ? m[0] : null, text: p.textContent };
    }""")

with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/*.js', lambda r: r.abort())
    pg.goto('file://' + os.path.join(ROOT, 'index.html'))
    pg.wait_for_function("typeof getTaxRules === 'function' && typeof rulesTaxYear === 'function'")
    pg.evaluate("document.documentElement.classList.remove('awr-locked')")
    pg.wait_for_timeout(300)

    # 1. the wording
    got = footer(pg)
    check(got is not None, 'the footer still carries the tax-rules sentence')
    if got:
        check('tax year' in (got['text'] or ''),
              'the footer says "for the ... tax year", so it cannot be read as the year the taxes are filed: %s' % (got['text'] or '')[:90])

    # 2. the year is the one the rules carry
    want = pg.evaluate("() => String(rulesTaxYear(getTaxRules()))")
    if got:
        check(got['year'] == want, 'the footer names the year the rules carry (%s, wanted %s)' % (got['year'], want))

    # 3. a different rules year must show through: nothing is typed in the page
    moved = pg.evaluate("""() => {
        const orig = getTaxRules;
        window.getTaxRules = () => ({ taxYear: 2031 });
        try { applyFooterTaxYear(); } catch (e) { return { err: String(e) }; }
        const ps = [...document.querySelectorAll('.app-footer p')];
        const p = ps.find(x => /tax year/i.test(x.textContent || ''));
        const m = p ? (p.textContent || '').match(/\\b(19|20)\\d\\d\\b/) : null;
        window.getTaxRules = orig;
        return { year: m ? m[0] : null };
    }""")
    check(moved.get('year') == '2031', 'the sentence follows the rules when the rules change year: %s' % moved)
    pg.evaluate("() => { try { applyFooterTaxYear(); } catch (e) {} }")

    # 4. the French sentence says the same thing, with the same rules year
    fr = pg.evaluate("""() => {
        const keep = document.documentElement.lang;
        document.documentElement.lang = 'fr-CA';
        let out = { ok: false, year: null };
        try { applyFooterTaxYear(); } catch (e) { out.err = String(e); }
        const ps = [...document.querySelectorAll('.app-footer p')];
        const p = ps.find(x => /année d’imposition/i.test(x.textContent || ''));
        if (p) { const m = (p.textContent || '').match(/\\b(19|20)\\d\\d\\b/); out = { ok: true, year: m ? m[0] : null }; }
        document.documentElement.lang = keep;
        try { applyFooterTaxYear(); } catch (e) {}
        return out;
    }""")
    check(fr.get('ok'), 'the French footer says the tax year too: %s' % fr)
    if fr.get('ok'):
        want_fr = pg.evaluate("() => String(rulesTaxYear(getTaxRules()))")
        check(fr.get('year') == want_fr, 'the French sentence carries the rules year (%s, wanted %s)' % (fr.get('year'), want_fr))

    check(not errs, 'no page errors: ' + '; '.join(errs[:3]))
    br.close()

if bad:
    print('FAILED'); [print(' -', b) for b in bad]; sys.exit(1)
print('OK - the footer names the tax year the rules are for, in both languages, and follows the rules with nothing typed.')
