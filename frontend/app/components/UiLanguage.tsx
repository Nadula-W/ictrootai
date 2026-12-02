'use client';

import {createContext, ReactNode, useContext, useMemo} from 'react';

export type UiLanguage = 'en' | 'si';
type Values = Record<string, string | number>;
type Translator = (text: string, values?: Values) => string;
type UiContextValue = {language: UiLanguage; t: Translator};

// The stored preference selects question/answer content only. All interface
// labels stay English, including controls inside question and review panels.
export function translateUi(text: string, language: string = 'en', values?: Values): string {
  const translated = text;
  return values ? translated.replace(/\{(\w+)\}/g, (placeholder, key: string) => values[key] === undefined ? placeholder : String(values[key])) : translated;
}

const UiContext = createContext<UiContextValue>({language:'en',t:(text,values)=>translateUi(text,'en',values)});

export function UiProvider({language, children}: {language: string; children: ReactNode}) {
  const normalized: UiLanguage = language === 'si' ? 'si' : 'en';
  const value = useMemo<UiContextValue>(() => ({language:normalized,t:(text,values)=>translateUi(text,normalized,values)}), [normalized]);
  return <UiContext.Provider value={value}>{children}</UiContext.Provider>;
}

export function useUi() {return useContext(UiContext);}
