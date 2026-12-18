import React, { createContext, useContext, useEffect, useState } from 'react'

// Two-language UI. Strings are written inline as t('中文', 'English') so each sentence stays next to its use.
// Data (meme titles, usage descriptions) stays in Chinese; concept names switch to name_en when available.

const Ctx = createContext({ lang: 'zh', setLang: () => {} })

export function LangProvider({ children }) {
  // ?lang=en|zh in the URL wins (deep links for slides and video), then the saved choice
  const [lang, setLang] = useState(() => {
    const u = new URLSearchParams(window.location.search).get('lang')
    return u === 'en' || u === 'zh' ? u : localStorage.getItem('mg-lang') || 'zh'
  })
  useEffect(() => {
    localStorage.setItem('mg-lang', lang)
    document.documentElement.lang = lang === 'en' ? 'en' : 'zh-Hant'
  }, [lang])
  return <Ctx.Provider value={{ lang, setLang }}>{children}</Ctx.Provider>
}

export function useLang() {
  const { lang, setLang } = useContext(Ctx)
  const t = (zh, en) => (lang === 'en' ? en : zh)
  // concept object {name, name_en} -> label in the current language
  const cname = (c) => (lang === 'en' && c?.name_en ? c.name_en : c?.name ?? '')
  // parallel arrays (names / names_en) -> label for index i
  const pname = (names, namesEn, i) => (lang === 'en' && namesEn?.[i] ? namesEn[i] : names?.[i] ?? '')
  return { lang, setLang, t, cname, pname }
}

export const FACETS = ['situation', 'intent', 'emotion']
export const facetLabel = (f, t) => ({ situation: t('情境', 'Situation'), intent: t('意圖', 'Intent'),
  emotion: t('情緒', 'Emotion') }[f])
// targets arrive as self/other/event (parsed query) or 自己/他人/事件 (usage data)
export const targetLabel = (v, t) => ({ self: t('自己', 'self'), other: t('他人', 'others'), event: t('事件', 'an event'),
  自己: t('自己', 'self'), 他人: t('他人', 'others'), 事件: t('事件', 'an event') }[v] || v)
